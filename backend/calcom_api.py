import os
import json
import requests
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from langchain_core.tools import tool

# -------------------------------------------------------------
# ✅ Load Environment Variables
# -------------------------------------------------------------
load_dotenv()
CALCOM_API_KEY = os.getenv("CALCOM_API_KEY")
BASE_URL = "https://api.cal.com/v1"

if not CALCOM_API_KEY:
    raise EnvironmentError("⚠️ Missing CALCOM_API_KEY in .env file. Please add it.")

HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json",
}

# -------------------------------------------------------------
# ✅ Safe Timezone Helper
# -------------------------------------------------------------
def get_india_tz():
    """Return valid timezone for India — never fails."""
    try:
        from zoneinfo import ZoneInfo
        try:
            return ZoneInfo("Asia/Kolkata")
        except Exception:
            return ZoneInfo("Asia/Calcutta")
    except Exception:
        import pytz
        try:
            return pytz.timezone("Asia/Kolkata")
        except Exception:
            return pytz.timezone("Asia/Calcutta")

# -------------------------------------------------------------
# ✅ Handle API responses
# -------------------------------------------------------------
def handle_response(response):
    try:
        if response.status_code in (200, 201):
            data = response.json()
            print(f"[Cal.com] ✅ Response: {json.dumps(data, indent=2)}")
            return data
        else:
            print(f"[Cal.com] ❌ Error {response.status_code}: {response.text}")
            return {"error": f"HTTP {response.status_code}", "details": response.text}
    except Exception as e:
        print(f"[Cal.com] ❌ Failed to parse response: {e}")
        return {"error": str(e)}

# -------------------------------------------------------------
# ✅ Get Event Types
# -------------------------------------------------------------
@tool
def get_event_types() -> dict:
    """List all event types from Cal.com."""
    try:
        url = f"{BASE_URL}/event-types?apiKey={CALCOM_API_KEY}"
        response = requests.get(url, headers=HEADERS)
        return handle_response(response)
    except Exception as e:
        print(f"[Cal.com] ❌ get_event_types error: {e}")
        return {"error": str(e)}

# -------------------------------------------------------------
# ✅ Get Availability (GET /slots)
# -------------------------------------------------------------
@tool
def list_available_slots(event_type_id: int, date: str) -> dict:
    """Check available slots for a given event type and date (YYYY-MM-DD)."""
    try:
        ist = get_india_tz()

        try:
            parsed_date = datetime.strptime(date, "%Y-%m-%d")
        except Exception:
            parsed_date = datetime.now(ist)
            print(f"[Cal.com] ⚠️ Invalid date; defaulting to today: {parsed_date.date()}")

        # ✅ Validate event_type_id before API call
        if event_type_id < 1000:
            events = get_event_types()
            for e in events.get("event_types", []):
                if not e.get("hidden") and ("15" in e["title"] or "30" in e["title"] or "Meeting" in e["title"]):
                    print(f"[Cal.com] 🔄 Auto-corrected event_type_id → {e['id']} ({e['title']})")
                    event_type_id = e["id"]
                    break

        # Convert IST → UTC
        start_ist = datetime(parsed_date.year, parsed_date.month, parsed_date.day, 0, 0, tzinfo=ist)
        end_ist = datetime(parsed_date.year, parsed_date.month, parsed_date.day, 23, 59, 59, tzinfo=ist)

        date_from = start_ist.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        date_to = end_ist.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        url = (
            f"{BASE_URL}/slots?"
            f"eventTypeId={int(event_type_id)}"
            f"&startTime={date_from}"
            f"&endTime={date_to}"
            f"&apiKey={CALCOM_API_KEY}"
        )

        print(f"[Cal.com] 📅 Checking availability via GET:\n{url}")
        response = requests.get(url, headers=HEADERS)
        return handle_response(response)

    except Exception as e:
        print(f"[Cal.com] ❌ list_available_slots error: {e}")
        return {"error": str(e)}

# -------------------------------------------------------------
# ✅ Create Booking (IST → UTC)
# -------------------------------------------------------------
@tool
def create_booking(event_type_id: int, name: str, email: str,
                   local_date: str = None, local_time: str = "10:00", duration_min: int = 30) -> dict:
    """Create a Cal.com booking safely with permanent timezone fix."""
    try:
        ist = get_india_tz()
        now_ist = datetime.now(ist)

        # ✅ Validate event_type_id before booking
        if event_type_id < 1000:
            events = get_event_types()
            if events.get("event_types"):
                event_type_id = events["event_types"][0]["id"]
                print(f"[Cal.com] 🔄 Auto-corrected booking event_type_id → {event_type_id}")

        # Parse booking date
        if local_date:
            try:
                booking_date = datetime.strptime(local_date, "%Y-%m-%d")
            except Exception:
                booking_date = now_ist
        else:
            booking_date = now_ist

        # Parse time
        try:
            hours, minutes = map(int, local_time.replace(" ", "").replace(".", ":").split(":"))
        except Exception:
            hours, minutes = 10, 0

        start_ist = datetime(
            booking_date.year, booking_date.month, booking_date.day, hours, minutes, tzinfo=ist
        )

        # If the selected time has already passed today, move to tomorrow
        if start_ist < now_ist:
            start_ist += timedelta(days=1)

        # Convert to UTC
        start_utc = start_ist.astimezone(timezone.utc)
        end_utc = start_utc + timedelta(minutes=duration_min)

        payload = {
            "eventTypeId": int(event_type_id),
            "start": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "responses": {
                "name": name or "User",
                "email": email,
                "notes": f"Auto-booked via AI Assistant on {now_ist.strftime('%Y-%m-%d')}"
            },
            "timeZone": "Asia/Calcutta",  # ✅ Cal.com uses this key officially
            "language": "en",
            "metadata": {}
        }

        print(f"[Cal.com] 📅 Creating booking: {json.dumps(payload, indent=2)}")

        url = f"{BASE_URL}/bookings?apiKey={CALCOM_API_KEY}"
        response = requests.post(url, headers=HEADERS, json=payload)
        return handle_response(response)

    except Exception as e:
        print(f"[Cal.com] ❌ create_booking error: {e}")
        return {"error": str(e)}

# -------------------------------------------------------------
# ✅ CLI Test
# -------------------------------------------------------------
if __name__ == "__main__":
    print("🔹 Testing Cal.com API integration...")

    events = get_event_types()
    if "event_types" in events and len(events["event_types"]) > 0:
        event_id = events["event_types"][1]["id"]
        print(f"➡️ Using Event Type ID: {event_id}")

        ist = get_india_tz()
        tomorrow = (datetime.now(ist) + timedelta(days=1)).strftime("%Y-%m-%d")

        slots = list_available_slots(event_id, tomorrow)
        print(json.dumps(slots, indent=2))

        create_booking(
            event_id,
            "Ritwik",
            "ritwiks9635.test@gmail.com",
            local_date=tomorrow,
            local_time="10:30",
            duration_min=15
        )
    else:
        print("⚠️ No event types found. Please check API key or permissions.")
