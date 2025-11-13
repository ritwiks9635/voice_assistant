import os
import re
import datetime
import pytz
import dateparser
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage
from calcom_api import get_event_types, list_available_slots, create_booking

# -------------------------------------------------------------
# ✅ Environment Setup
# -------------------------------------------------------------
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise EnvironmentError("⚠️ Missing GROQ_API_KEY in .env file.")

IST = pytz.timezone("Asia/Kolkata")

# -------------------------------------------------------------
# ✅ Initialize Groq Model
# -------------------------------------------------------------
llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.25)

agent = create_agent(
    model=llm,
    tools=[get_event_types, list_available_slots, create_booking],
    system_prompt=(
        "You are a professional English-speaking meeting assistant integrated with Cal.com APIs. "
        "Always interpret dates and times strictly in English and convert them to IST (Asia/Kolkata). "
        "If a user says 'today', use the current calendar date. "
        "If they say 'tomorrow', use the next date. "
        "If they say 'evening', use 18:00; 'night' use 20:00; 'morning' use 10:00. "
        "Never default to tomorrow unless the user explicitly says 'tomorrow' or a future day. "
        "When checking availability, always respect 'today' or 'tomorrow' correctly. "
        "When scheduling meetings, if a specific slot is unavailable, automatically pick the nearest available one."
    ),
)

chat_history = []


# -------------------------------------------------------------
# ✅ Utility: Safe Call
# -------------------------------------------------------------
def safe_call(tool_obj, *args, **kwargs):
    try:
        if hasattr(tool_obj, "func"):
            return tool_obj.func(*args, **kwargs)
        elif hasattr(tool_obj, "run"):
            return tool_obj.run(*args, **kwargs)
        else:
            return tool_obj(*args, **kwargs)
    except Exception as e:
        print(f"[safe_call] ❌ {tool_obj}: {e}")
        return {"error": str(e)}


# -------------------------------------------------------------
# ✅ Find Event Type
# -------------------------------------------------------------
def find_event_type_id(duration: int) -> int | None:
    events = safe_call(get_event_types)
    if not events or "event_types" not in events:
        return None
    for e in events["event_types"]:
        if not e.get("hidden") and e.get("length") == duration:
            return e["id"]
    for e in events["event_types"]:
        if not e.get("hidden"):
            return e["id"]
    return None


# -------------------------------------------------------------
# ✅ Smart Time Normalizer (IST)
# -------------------------------------------------------------
def normalize_time(prompt: str) -> tuple[str, str]:
    """Parse flexible human time phrases like 'today at 4', 'tomorrow morning', etc."""
    now = datetime.datetime.now(IST)
    text = prompt.lower().strip()
    text = re.sub(r"[^a-z0-9:\s]", " ", text)

    fuzzy_map = {"morning": 10, "noon": 12, "afternoon": 14, "evening": 18, "night": 20}
    hour, minute = now.hour + 1, 0

    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text)
    if match:
        h = int(match.group(1))
        m = int(match.group(2) or 0)
        suffix = match.group(3)
        if suffix:
            if suffix.lower().startswith("p") and h < 12:
                h += 12
        elif 0 <= h <= 7:
            h += 12
        hour, minute = h, m
    else:
        for k, v in fuzzy_map.items():
            if k in text:
                hour = v
                break

    if "today" in text:
        target_date = now.date()
    elif "tomorrow" in text:
        target_date = (now + datetime.timedelta(days=1)).date()
    else:
        parsed = dateparser.parse(text, languages=["en"], settings={"TIMEZONE": "Asia/Kolkata"})
        target_date = parsed.date() if parsed else now.date()

    final_dt = datetime.datetime.combine(target_date, datetime.time(hour, minute))
    final_dt = IST.localize(final_dt)

    if final_dt < now:
        final_dt = now + datetime.timedelta(hours=1)

    date_str = final_dt.strftime("%Y-%m-%d")
    time_str = final_dt.strftime("%H:%M")
    print(f"[LLM] 🕒 Parsed final IST time: {date_str} {time_str}")
    return date_str, time_str


# -------------------------------------------------------------
# ✅ Auto-Fallback Booking Logic
# -------------------------------------------------------------
def handle_booking_request(duration: int, date: str, time: str, name: str, email: str) -> str:
    try:
        event_id = find_event_type_id(duration)
        if not event_id:
            return "No valid meeting type found."

        available = safe_call(list_available_slots, event_type_id=event_id, date=date)
        if not available or "error" in available:
            return "Unable to retrieve available slots."

        slots = available.get("slots", {}).get(date, [])
        if not slots:
            return f"No available slots found for {date}."

        req_dt = IST.localize(datetime.datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M"))

        def slot_to_ist(slot):
            dt = dateparser.parse(slot["time"])
            if dt.tzinfo is None:
                dt = pytz.utc.localize(dt)
            return dt.astimezone(IST)

        sorted_slots = sorted(slots, key=lambda s: slot_to_ist(s))
        chosen_slot = None

        # Pick next available slot at or after requested time
        for s in sorted_slots:
            if slot_to_ist(s) >= req_dt:
                chosen_slot = s
                break
        if not chosen_slot:
            chosen_slot = sorted_slots[0]  # fallback earliest slot if none after requested time

        chosen_dt = slot_to_ist(chosen_slot)
        local_time = chosen_dt.strftime("%H:%M")

        result = safe_call(
            create_booking,
            event_type_id=event_id,
            name=name,
            email=email,
            local_date=date,
            local_time=local_time,
            duration_min=duration,
        )

        if not result or "error" in result:
            msg = result.get("error", "unknown")
            return f"Booking failed: {msg}"

        join_url = (
            result.get("videoCallUrl")
            or (result.get("references", [{}])[0].get("meetingUrl"))
            or "Meeting link unavailable"
        )

        return f"✅ Meeting confirmed on {date} at {local_time} IST ({duration} mins). Join: {join_url}"

    except Exception as e:
        print(f"[LLM] ❌ handle_booking_request error: {e}")
        return f"Error: {e}"


# -------------------------------------------------------------
# ✅ Response Logic (Fix 'today' availability)
# -------------------------------------------------------------
def generate_response(prompt: str) -> str:
    if not prompt.strip():
        return "Please provide a valid message."

    try:
        print(f"[LLM] 🧠 Prompt: {prompt}")
        lower = prompt.lower()

        booking_terms = ["book", "schedule", "meeting", "call", "appointment", "arrange"]
        check_terms = ["check", "slot", "available", "availability", "free time"]

        # Booking
        if any(t in lower for t in booking_terms):
            duration = 15
            if "30" in lower:
                duration = 30
            elif "hour" in lower:
                duration = 60
            date_str, time_str = normalize_time(prompt)
            return handle_booking_request(duration, date_str, time_str, "User", "user@example.com")

        # Check availability (fix for 'today')
        elif any(t in lower for t in check_terms):
            events = safe_call(get_event_types)
            if not events or "event_types" not in events:
                return "No meeting types available."
            event_id = next((e["id"] for e in events["event_types"] if not e.get("hidden")), None)
            if not event_id:
                return "No visible meeting type found."

            # detect if user said 'today'
            if "today" in lower:
                target_date = datetime.datetime.now(IST).strftime("%Y-%m-%d")
            else:
                target_date = (datetime.datetime.now(IST) + datetime.timedelta(days=1)).strftime("%Y-%m-%d")

            available = safe_call(list_available_slots, event_type_id=event_id, date=target_date)
            if not available or "error" in available:
                return "Unable to retrieve slot availability."

            slots = available.get("slots", {}).get(target_date, [])
            if not slots:
                return f"No available slots for {target_date}."

            human_times = [
                dateparser.parse(s["time"]).astimezone(IST).strftime("%I:%M %p") for s in slots[:6]
            ]
            return f"Available meeting slots on {target_date}: {', '.join(human_times)}."

        # Fallback
        else:
            result = agent.invoke({"messages": chat_history + [HumanMessage(content=prompt)]})
            ai_msg = (
                result["messages"][-1].content
                if isinstance(result, dict) and "messages" in result
                else str(result)
            )
            chat_history.extend([HumanMessage(content=prompt), AIMessage(content=ai_msg)])
            return ai_msg

    except Exception as e:
        print(f"[LLM] ❌ generate_response error: {e}")
        return f"Error: {e}"


# -------------------------------------------------------------
# ✅ CLI Debug
# -------------------------------------------------------------
if __name__ == "__main__":
    print("🤖 Real-Time Meeting Assistant (Auto-Fallback + Today Fix)")
    while True:
        user_input = input("🧠 You: ").strip()
        if user_input.lower() in ["exit", "quit"]:
            break
        print("🤖 AI:", generate_response(user_input))
