import io
import os
import base64
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from stt import transcribe_audio
from llm import generate_response
from tts import tts_generate_mp3

# -------------------------------------------------------------
# ✅ App Configuration
# -------------------------------------------------------------
app = FastAPI(title="Voice Assistant Backend", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("voice_assistant")

# -------------------------------------------------------------
# ✅ Health Check
# -------------------------------------------------------------
@app.get("/")
async def root():
    return {"status": "ok", "message": "Voice Assistant backend is running."}

# -------------------------------------------------------------
# ✅ 1. Speech to Text Endpoint
# -------------------------------------------------------------
@app.post("/stt")
async def stt_endpoint(file: UploadFile = File(...)):
    """
    Convert uploaded WAV/MP3 audio to text.
    """
    try:
        audio_bytes = await file.read()
        text = transcribe_audio(audio_bytes)
        if not text:
            return JSONResponse({"error": "Failed to transcribe audio"}, status_code=400)
        return {"text": text}
    except Exception as e:
        logger.error(f"/stt error: {e}", exc_info=True)
        return JSONResponse({"error": str(e)}, status_code=500)

# -------------------------------------------------------------
# ✅ 2. AI Text Response Endpoint
# -------------------------------------------------------------
@app.post("/chat")
async def chat_endpoint(prompt: str = Form(...)):
    """
    Get a text reply from the AI assistant.
    """
    try:
        reply = generate_response(prompt)
        return {"reply": reply}
    except Exception as e:
        logger.error(f"/chat error: {e}", exc_info=True)
        return JSONResponse({"error": str(e)}, status_code=500)

# -------------------------------------------------------------
# ✅ 3. Text to Speech Endpoint
# -------------------------------------------------------------
@app.post("/tts")
async def tts_endpoint(text: str = Form(...)):
    """
    Convert text to speech (MP3 stream).
    """
    try:
        audio_data = tts_generate_mp3(text)
        if not audio_data:
            return JSONResponse({"error": "Failed to generate TTS"}, status_code=400)

        audio_data.seek(0)
        return StreamingResponse(audio_data, media_type="audio/mpeg")
    except Exception as e:
        logger.error(f"/tts error: {e}", exc_info=True)
        return JSONResponse({"error": str(e)}, status_code=500)

# -------------------------------------------------------------
# ✅ 4. WebSocket — Real-time Voice Interaction
# -------------------------------------------------------------
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Real-time voice assistant WebSocket.
    Client sends either:
        - base64 audio data  → backend transcribes, replies via LLM, and TTS
        - text message       → backend replies directly
    """
    await websocket.accept()
    logger.info("🔗 WebSocket connection established.")

    try:
        while True:
            message = await websocket.receive_text()

            # Determine if audio (base64) or plain text
            if message.startswith("data:audio/"):
                try:
                    header, b64data = message.split(",", 1)
                    audio_bytes = base64.b64decode(b64data)
                    text = transcribe_audio(audio_bytes)
                    if not text:
                        await websocket.send_text("STT failed, please try again.")
                        continue

                    reply = generate_response(text)
                    audio = tts_generate_mp3(reply)
                    if audio:
                        b64_audio = base64.b64encode(audio.getvalue()).decode("utf-8")
                        await websocket.send_json({"text": reply, "audio": b64_audio})
                    else:
                        await websocket.send_json({"text": reply, "audio": None})

                except Exception as e:
                    logger.error(f"[WebSocket] Audio message error: {e}", exc_info=True)
                    await websocket.send_text("Audio processing failed.")
            else:
                # Plain text input
                reply = generate_response(message)
                audio = tts_generate_mp3(reply)
                b64_audio = base64.b64encode(audio.getvalue()).decode("utf-8") if audio else None
                await websocket.send_json({"text": reply, "audio": b64_audio})

    except WebSocketDisconnect:
        logger.info("❌ WebSocket disconnected.")
    except Exception as e:
        logger.error(f"[WebSocket] Fatal error: {e}", exc_info=True)
        await websocket.close()

# -------------------------------------------------------------
# ✅ Run (for standalone testing)
# -------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
