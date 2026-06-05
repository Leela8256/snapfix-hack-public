import os, tempfile
from services.llm import get_client


def transcribe(audio_bytes: bytes, filename: str = "audio.webm") -> str:
    client = get_client()
    ext = os.path.splitext(filename)[1] or ".webm"
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as f:
        f.write(audio_bytes)
        f.flush()
        transcript = client.audio.transcriptions.create(
            model="whisper-1", file=open(f.name, "rb")
        ).text
    return transcript
