"""Multimodal input -> StructuredContext. All model calls via the Butterbase gateway."""
from __future__ import annotations
import os
import json
import tempfile
from services.llm import get_client, vision, chat
from models.schemas import StructuredContext

EXTRACT_PROMPT = """You are a debugging expert reading an error input.
Extract as JSON with these fields:
  error_message (exact error text), file_references (list of filenames),
  line_numbers (list of ints), repo_hints (GitHub URLs / repo names),
  error_type (TypeError/SyntaxError/SecurityError/CIFailure/Other),
  description (plain-English summary).
If the input is handwriting, read it carefully. Return ONLY valid JSON, no markdown."""


def parse(file_bytes: bytes | None = None, text: str | None = None,
          input_type: str = "text", ci_log: str | None = None,
          filename: str | None = None) -> StructuredContext:
    if input_type in ("screenshot", "photo", "handwriting") and file_bytes:
        raw = vision(file_bytes, EXTRACT_PROMPT, mime_type=_mime(filename))
        return _to_context(raw, fallback=raw)
    if input_type == "audio" and file_bytes:
        return parse_text(_transcribe(file_bytes, filename or "audio.webm"))
    if input_type == "ci_webhook" and ci_log:
        ctx = parse_text(ci_log)
        ctx.ci_log = ci_log
        return ctx
    if text:
        return parse_text(text)
    return StructuredContext(description="No input provided", error_type="Other")


def parse_text(text: str) -> StructuredContext:
    raw = chat([{"role": "system", "content": EXTRACT_PROMPT},
                {"role": "user", "content": text}], max_tokens=800)
    return _to_context(raw, fallback=text)


def _to_context(raw: str, fallback: str) -> StructuredContext:
    data = _loads(raw) or {"description": fallback, "error_message": fallback,
                           "file_references": [], "line_numbers": [],
                           "repo_hints": [], "error_type": "Other"}
    return StructuredContext(**{k: v for k, v in data.items()
                                if k in StructuredContext.model_fields})


def _loads(raw: str):
    try:
        s = (raw or "").strip()
        if s.startswith("```"):
            s = s.strip("`")
            if s.lower().startswith("json"):
                s = s[4:]
        return json.loads(s)
    except Exception:
        return None


def _transcribe(audio_bytes: bytes, filename: str) -> str:
    try:
        client = get_client()
        suffix = os.path.splitext(filename)[1] or ".webm"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            f.write(audio_bytes)
            path = f.name
        return client.audio.transcriptions.create(
            model=os.getenv("WHISPER_MODEL", "openai/whisper-1"),
            file=open(path, "rb"),
        ).text
    except Exception as e:
        return f"[audio transcription unavailable: {e}]"


def _mime(filename: str | None) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    return {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".gif": "image/gif", ".webp": "image/webp"}.get(ext, "image/jpeg")
