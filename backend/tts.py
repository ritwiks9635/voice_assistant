import os
import hashlib
import logging
import tempfile
import subprocess
from io import BytesIO
from typing import Optional
from gtts import gTTS

# ---- Configuration ----
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "cache", "tts")
os.makedirs(CACHE_DIR, exist_ok=True)

MAX_CHARS = 6000  # safety limit
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def _cache_filename_for(text: str, lang: str, slow: bool, fmt: str = "mp3") -> str:
    key = f"{lang}|{slow}|{text}"
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return os.path.join(CACHE_DIR, f"tts_{h}.{fmt}")

# -------------------------------------------------------------
# ✅ MP3 Generator
# -------------------------------------------------------------
def tts_generate_mp3(text: str, lang: str = "en", slow: bool = False, use_cache: bool = True) -> Optional[BytesIO]:
    """Generate MP3 bytes for text using gTTS (cached)."""
    if not text.strip():
        logger.warning("tts_generate_mp3 called with empty text.")
        return None

    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        logger.warning("Truncated text to %d chars for TTS", MAX_CHARS)

    cache_path = _cache_filename_for(text, lang, slow, "mp3")
    try:
        if use_cache and os.path.exists(cache_path):
            logger.info("TTS cache hit: %s", cache_path)
            with open(cache_path, "rb") as f:
                b = BytesIO(f.read())
                b.seek(0)
                return b

        tts = gTTS(text=text, lang=lang, slow=slow)
        audio_bytes = BytesIO()
        tts.write_to_fp(audio_bytes)
        audio_bytes.seek(0)

        with open(cache_path, "wb") as f:
            f.write(audio_bytes.getbuffer())
        logger.info("TTS cached to %s", cache_path)

        audio_bytes.seek(0)
        return audio_bytes

    except Exception as e:
        logger.error("TTS MP3 generation failed: %s", e, exc_info=True)
        return None

# -------------------------------------------------------------
# ✅ WAV Generator (uses ffmpeg directly)
# -------------------------------------------------------------
def tts_generate_wav(text: str, lang: str = "en", slow: bool = False, use_cache: bool = True) -> Optional[BytesIO]:
    """Generate WAV bytes from MP3 using ffmpeg subprocess (no audioop/pydub)."""
    if not text.strip():
        logger.warning("tts_generate_wav called with empty text.")
        return None

    cache_path = _cache_filename_for(text, lang, slow, "wav")
    if use_cache and os.path.exists(cache_path):
        logger.info("TTS WAV cache hit: %s", cache_path)
        with open(cache_path, "rb") as f:
            b = BytesIO(f.read())
            b.seek(0)
            return b

    mp3_bytes = tts_generate_mp3(text, lang=lang, slow=slow, use_cache=use_cache)
    if not mp3_bytes:
        return None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as t_in:
            t_in.write(mp3_bytes.getbuffer())
            t_in.flush()
            tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            tmp_wav.close()

        # ffmpeg conversion: mp3 → wav
        subprocess.run(
            ["ffmpeg", "-y", "-i", t_in.name, tmp_wav.name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True
        )

        with open(tmp_wav.name, "rb") as f:
            wav_bytes = BytesIO(f.read())

        # Cache
        with open(cache_path, "wb") as f:
            f.write(wav_bytes.getbuffer())

        os.unlink(t_in.name)
        os.unlink(tmp_wav.name)
        wav_bytes.seek(0)
        return wav_bytes

    except Exception as e:
        logger.error("TTS WAV generation error: %s", e, exc_info=True)
        return None

# -------------------------------------------------------------
# ✅ CLI test
# -------------------------------------------------------------
if __name__ == "__main__":
    sample = "Hello Ritwik, this is your voice assistant test."
    mp3 = tts_generate_mp3(sample)
    if mp3:
        with open("sample_tts.mp3", "wb") as f:
            f.write(mp3.getbuffer())
        print("✅ Wrote sample_tts.mp3")

    wav = tts_generate_wav(sample)
    if wav:
        with open("sample_tts.wav", "wb") as f:
            f.write(wav.getbuffer())
        print("✅ Wrote sample_tts.wav")
