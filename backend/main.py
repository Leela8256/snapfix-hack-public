"""FastAPI app — SnapFix v3 (Slack-first).

Runs are triggered from Slack (primary) or POST /analyze (web fallback) and executed by the
run manager (services/runs.py). The web UI watches a run live via GET /runs/{id}/stream — the
link the Slack bot posts. Gates are approved in Slack; the web UI reflects status read-only.
"""
from __future__ import annotations
import asyncio
import json
import os
import time
from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

load_dotenv()
from services import butterbase, gates, runs
from services.slack_bot import handler as slack_handler

app = FastAPI(title="SnapFix API v3")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

_SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


@app.on_event("startup")
async def _startup():
    runs.set_loop(asyncio.get_running_loop())


@app.get("/health")
def health():
    return {"status": "ok",
            "sponsors": ["rocketride", "butterbase", "xtrace"],
            "additional": ["daytona", "bandit", "slack"]}


def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj)}\n\n"


async def _sse_stream(run_id: str):
    async for e in runs.stream(run_id):
        yield _sse(e)


@app.post("/analyze")
async def analyze(request: Request,
                  file: UploadFile | None = File(default=None),
                  text: str | None = Form(default=None),
                  repo_url: str | None = Form(default=None),
                  input_type: str = Form(default="screenshot")):
    """Web fallback entry. Starts a run and streams it live. (Primary entry is Slack.)"""
    auth = request.headers.get("Authorization", "")
    user = butterbase.verify_token(auth.replace("Bearer ", "")) if auth else {"user_id": "web"}
    file_bytes = await file.read() if file else None
    filename = file.filename if file else None
    inputs = {"file_bytes": file_bytes, "filename": filename, "text": text,
              "input_type": input_type, "repo_url": repo_url, "user_id": user.get("user_id")}
    run_id = runs.start_run(inputs)
    return StreamingResponse(_sse_stream(run_id), media_type="text/event-stream", headers=_SSE_HEADERS)


@app.get("/runs/{run_id}/stream")
async def stream_run(run_id: str):
    """Live SSE for a run — the web UI opens this from the Slack-posted link."""
    return StreamingResponse(_sse_stream(run_id), media_type="text/event-stream", headers=_SSE_HEADERS)


@app.post("/gate/{run_id}/{gate}")
async def approve_gate(run_id: str, gate: str, approved: bool = True,
                       human_context: str | None = None, user_id: str = "web_user"):
    """Resolve a gate (used internally by the Slack bot; also callable from the web)."""
    gates.resolve_gate(run_id, gate, approved, human_context, user_id)
    butterbase.save_gate_approval(run_id, gate, user_id, human_context)
    butterbase.push_realtime(run_id, "gate_update",
                             {"gate": gate, "status": "approved" if approved else "rejected",
                              "approved_by": user_id})
    return {"run_id": run_id, "gate": gate, "approved": approved, "timestamp": time.time()}


@app.post("/webhook/slack")
async def slack_webhook(request: Request):
    """Slack Events + Interactivity (url_verification, message triggers, gate buttons)."""
    return await slack_handler.handle(request)


@app.post("/webhook/github")
async def github_webhook(payload: dict):
    cr = (payload or {}).get("check_run", {})
    return {"triggered": False, "reason": "CI entry deferred", "conclusion": cr.get("conclusion")}


@app.get("/runs/{run_id}/audit")
def get_audit(run_id: str):
    return {"run": butterbase.get_run(run_id), "realtime": butterbase.get_realtime(run_id)}


@app.get("/runs")
async def get_history(request: Request):
    auth = request.headers.get("Authorization", "")
    user = butterbase.verify_token(auth.replace("Bearer ", "")) if auth else {"user_id": "web"}
    return butterbase.get_user_history(user.get("user_id", "web"))
