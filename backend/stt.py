import os
import tempfile
import subprocess
from groq import Groq
from dotenv import load_dotenv
from typing import Optional

# -------------------------------------------------------------
# ✅ Load API Key
# -------------------------------------------------------------
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise EnvironmentError("⚠️ Missing GROQ_API_KEY in .env file.")

client = Groq(api_key=GROQ_API_KEY)

# -------------------------------------------------------------
# ✅ Transcription Function (English Only)
# -------------------------------------------------------------
def transcribe_audio(audio_bytes: bytes, filename: str = "input.webm") -> Optional[str]:
    """
    Transcribe audio bytes (WebM or WAV) using Groq Whisper API.
    Converts WebM → WAV automatically using ffmpeg.
    Always forces transcription in English (language='en').
    """
    tmp_path_in = None
    tmp_path_wav = None

    try:
        # Save raw WebM input
        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp_in:
            tmp_in.write(audio_bytes)
            tmp_in.flush()
            tmp_path_in = tmp_in.name

        # Convert WebM → WAV using ffmpeg
        tmp_path_wav = tmp_path_in.replace(".webm", ".wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_path_in, "-ar", "16000", "-ac", "1", tmp_path_wav],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True
        )

        # Transcribe via Groq Whisper (force English)
        with open(tmp_path_wav, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                model="whisper-large-v3",
                file=audio_file,
                language="en"  # 👈 ensures only English recognition
            )

        text = transcription.text.strip()
        print(f"[STT] ✅ Transcribed text (EN): {text}")
        return text

    except Exception as e:
        print(f"[STT] ❌ Transcription error: {e}")
        return None

    finally:
        for path in [tmp_path_in, tmp_path_wav]:
            if path and os.path.exists(path):
                os.remove(path)


# -------------------------------------------------------------
# ✅ CLI Test (Local Debug Mode)
# -------------------------------------------------------------
if __name__ == "__main__":
    print("🎤 Groq Whisper STT (English Only) Test")
    test_file = input("Enter WAV or WEBM file path: ").strip()

    if not os.path.exists(test_file):
        print("❌ File not found.")
    else:
        with open(test_file, "rb") as f:
            audio_bytes = f.read()
            text = transcribe_audio(audio_bytes)
            if text:
                print(f"\n🗣️ Transcription Result:\n{text}\n")
            else:
                print("❌ Failed to transcribe audio.")
