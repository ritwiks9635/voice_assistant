```markdown
# 🎙️ Voice Assistant — Real-Time AI Speech Interface

A local end-to-end **voice assistant** powered by FastAPI, Groq Whisper (STT), Gemini/Groq LLM (text generation), and pyttsx3 (offline TTS).  
It captures live speech, converts it to text, generates an AI response, and speaks it back — all through simple HTTP/WebSocket communication.

---

## 📂 Project Structure

```

voice_assistant/
├── backend/
│   ├── app.py                 # FastAPI websocket + HTTP endpoints
│   ├── stt.py                 # Speech-to-Text (Groq Whisper)
│   ├── llm.py                 # LLM text generation (Gemini / Groq)
│   ├── tts.py                 # Text-to-Speech (pyttsx3 or gTTS)
│   ├── calcom_mock.py         # Simulated Cal.com meeting creation
│   └── requirements.txt       # Python dependencies
├── frontend/
│   ├── index.html             # Browser interface (record/play)
│   └── app.js                 # Handles audio, WebSocket, and UI logs
└── README.md

````

---

## 🧩 Architecture Overview

```mermaid
graph TD
A[🎤 User speaks] --> B[STT (Groq Whisper)]
B --> C[💬 LLM Response (Gemini/Groq)]
C --> D[🔊 TTS (pyttsx3)]
D --> E[🎧 Browser plays audio]
F[🗓️ Meeting intent] --> G[Cal.com Mock API]
````

* **STT** → Converts speech → text
* **LLM** → Processes user intent & generates reply
* **TTS** → Converts reply → voice
* **Cal.com mock** → Creates fake meeting links on trigger phrases

---

## ⚙️ Setup Guide

### 1️⃣ Create and activate a virtual environment

```bash
python -m venv venv
venv\Scripts\activate      
```

### 2️⃣ Install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3️⃣ Set your API key

Create a `.env` file in the `backend` folder:

```
GROQ_API_KEY=your_groq_api_key_here
```

### 4️⃣ Run the backend

```bash
python backend/app.py
```

Backend will start on:

```
http://127.0.0.1:8000
```

### 5️⃣ Run the frontend

In a separate terminal:

```bash
cd frontend
python -m http.server 5500
```

Frontend will be served at:

```
http://127.0.0.1:5500/index.html
```

---

## 🧠 How It Works

1. **Click “Start Recording”** → Browser captures microphone input.
2. **Audio sent via WebSocket** → FastAPI backend receives base64 audio.
3. **Backend pipeline:**

   * STT transcribes audio → text
   * LLM generates intelligent response
   * TTS converts response → voice
4. **Response played back** on the browser with displayed logs.

---

## 🗓️ Example Command

> “Schedule a meeting with the design team.”

→ Backend triggers **`calcom_mock.py`**, returns a fake meeting link,
and the assistant replies with the generated link in speech form.

---

## ✅ Endpoints Summary

| Endpoint | Method    | Description           |
| -------- | --------- | --------------------- |
| `/`      | GET       | Health check          |
| `/stt`   | POST      | Speech → Text         |
| `/chat`  | POST      | Text → AI Response    |
| `/tts`   | POST      | Text → Speech         |
| `/ws`    | WebSocket | Real-time interaction |

---

## 🧰 Requirements

* Python ≥ 3.9
* FastAPI
* Groq SDK
* pyttsx3 (or gTTS)
* dotenv
* ffmpeg *(optional if using gTTS)*

---

## 📊 Logs / Flow Visualization

Backend logs show each stage clearly:

```
[STT] ✅ Transcribed text: Hello, how are you?
[LLM] 💬 Generated response: I'm great, thank you!
[TTS] 🔊 Audio generated successfully.
```

---

## 📹 Demo Checklist (for submission)

* [x] Voice input recorded via UI
* [x] STT → LLM → TTS logs visible
* [x] Meeting link triggered on command
* [x] Local server running (no deployment)
* [x] Real-time speech playback confirmed

---

**Frontend:** `http://127.0.0.1:5500/index.html`
**Backend:** `http://127.0.0.1:8000`

---

💡 *Developed as a modular, global-ready AI voice assistant capable of full STT-LLM-TTS communication.*

```

