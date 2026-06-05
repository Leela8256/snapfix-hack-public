"""Drives the real RocketRide snapfix.pipe via RocketRideClient (async websocket/DAP).

The .pipe's llm_openai_api nodes reference ${ROCKETRIDE_BUTTERBASE_*}; we map those from the
Butterbase config so the pipeline's agents reason through the Butterbase gateway.

Returns a parsed finding dict, or None (missing creds / any error) so the orchestrator falls
back to the app-side Chain-of-Debate.
"""
from __future__ import annotations
import os
import json
import asyncio

PIPE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "pipelines", "snapfix.pipe")


def available() -> bool:
    uri = os.getenv("ROCKETRIDE_URI", "")
    key = os.getenv("ROCKETRIDE_APIKEY", "")
    # Require a real URL + a non-placeholder key (placeholders are short). This avoids a
    # per-run 401 round-trip to the engine when only a placeholder key is configured;
    # the orchestrator then runs the equivalent app-side Chain-of-Debate.
    return uri.startswith("http") and len(key) >= 20


def _ensure_pipe_env() -> None:
    os.environ.setdefault("ROCKETRIDE_BUTTERBASE_BASE_URL",
                          os.getenv("BUTTERBASE_GATEWAY_URL", "https://api.butterbase.ai/v1"))
    os.environ.setdefault("ROCKETRIDE_BUTTERBASE_KEY", os.getenv("BUTTERBASE_KEY", ""))
    os.environ.setdefault("ROCKETRIDE_BUTTERBASE_MODEL", os.getenv("TEXT_MODEL", "openai/gpt-4o"))


def run_diagnosis(question_text: str, timeout: float = 150.0) -> dict | None:
    """Run snapfix.pipe and return the confirmed-finding dict (or None to fall back)."""
    if not available():
        return None
    try:
        return asyncio.run(_run_async(question_text, timeout))
    except Exception:
        return None


async def _run_async(question_text: str, timeout: float) -> dict | None:
    _ensure_pipe_env()
    from rocketride import RocketRideClient  # imported lazily; SDK is async

    async with RocketRideClient() as client:           # reads ROCKETRIDE_URI/APIKEY from .env
        result = await client.use(filepath=PIPE_PATH, use_existing=True)
        token = result["token"]
        resp = await client.send(token, question_text, mimetype="text/plain")
        answers = (resp or {}).get("answers") or (resp or {}).get("text") or []
        if isinstance(answers, list):
            raw = answers[0] if answers else ""
        else:
            raw = answers
        return _loads(raw)


def _loads(raw):
    try:
        s = (raw or "").strip()
        if s.startswith("```"):
            s = s.strip("`")
            if s.lower().startswith("json"):
                s = s[4:]
        return json.loads(s)
    except Exception:
        return None
