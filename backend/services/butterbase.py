"""Butterbase — backend platform: Auth + Database + Storage + Realtime + RAG.

Verified from docs.butterbase.ai:
  REST base : https://api.butterbase.ai            (BUTTERBASE_URL)
  Data API  : /v1/{app_id}/{table}  (GET/POST/PATCH/DELETE); Bearer bb_sk_... = service role
              filters PostgREST-style: ?col=eq.value , ?order=created_at.desc , ?limit=&offset=
  Auth API  : POST /auth/{app_id}/signup | /login -> {access_token, refresh_token, user}
  Gateway   : https://api.butterbase.ai/v1  (OpenAI-compatible — see services/llm.py)

Storage / Realtime / RAG exact shapes are best-effort (adjust once tested live). Everything
degrades to an in-memory store when BUTTERBASE_APP_ID / BUTTERBASE_KEY are unset, so the app
always boots and demos locally.
"""
from __future__ import annotations
import os
import time
import json
import base64
import httpx

BASE = os.getenv("BUTTERBASE_URL", "https://api.butterbase.ai")
KEY = os.getenv("BUTTERBASE_KEY", "")
APP_ID = os.getenv("BUTTERBASE_APP_ID", "")

_runs: dict[str, dict] = {}
_events: dict[str, list] = {}
_realtime: dict[str, list] = {}


def _enabled() -> bool:
    return bool(KEY and APP_ID)


def _headers() -> dict:
    return {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}


def _table(table: str) -> str:
    return f"{BASE}/v1/{APP_ID}/{table}"


# ── Auth ──────────────────────────────────────────────────────────────────────
def verify_token(jwt: str) -> dict:
    """Identify the user from a Butterbase access token. For the hackathon we decode the
    JWT payload (full JWKS signature verification omitted)."""
    if not jwt:
        return {"user_id": "anonymous", "email": None}
    try:
        payload = jwt.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        return {"user_id": data.get("sub") or data.get("user_id") or "user",
                "email": data.get("email")}
    except Exception:
        return {"user_id": "anonymous", "email": None}


# ── Database ──────────────────────────────────────────────────────────────────
def save_run(run_id, user_id, repo_url, input_type, slack_channel_id=None, slack_message_ts=None):
    row = {"id": run_id, "user_id": user_id, "repo_url": repo_url, "input_type": input_type,
           "status": "running", "slack_channel_id": slack_channel_id,
           "slack_message_ts": slack_message_ts, "created_at": time.time()}
    _runs[run_id] = row
    if _enabled():
        try:
            httpx.post(_table("runs"), headers=_headers(), json=row, timeout=10)
        except Exception:
            pass


def update_run_status(run_id, status, findings=None, report_url=None):
    patch = {"status": status}
    if findings is not None:
        patch["findings"] = findings
    if report_url is not None:
        patch["report_url"] = report_url
    _runs.setdefault(run_id, {}).update(patch)
    if _enabled():
        try:
            httpx.patch(f"{_table('runs')}/{run_id}", headers=_headers(), json=patch, timeout=10)
        except Exception:
            pass


def save_run_event(run_id, node_id, output):
    ev = {"run_id": run_id, "node_id": node_id, "output": output, "ts": time.time()}
    _events.setdefault(run_id, []).append(ev)
    if _enabled():
        try:
            httpx.post(_table("audit_events"), headers=_headers(), json=ev, timeout=10)
        except Exception:
            pass


def save_gate_approval(run_id, gate, user_id, human_context=None):
    ev = {"run_id": run_id, "gate": gate, "approved_by": user_id,
          "human_context": human_context, "ts": time.time()}
    _events.setdefault(run_id, []).append(ev)
    if _enabled():
        try:
            httpx.post(_table("audit_events"), headers=_headers(), json=ev, timeout=10)
        except Exception:
            pass


def get_run(run_id) -> dict:
    if _enabled():
        try:
            r = httpx.get(f"{_table('runs')}/{run_id}", headers=_headers(), timeout=10)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, list):
                    return data[0] if data else _runs.get(run_id, {})
                return data or _runs.get(run_id, {})
        except Exception:
            pass
    return _runs.get(run_id, {})


def get_user_history(user_id) -> list:
    if _enabled():
        try:
            r = httpx.get(f"{_table('runs')}?user_id=eq.{user_id}&order=created_at.desc",
                          headers=_headers(), timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
    return [r for r in _runs.values() if r.get("user_id") == user_id]


# ── Storage (best-effort + local fallback) ─────────────────────────────────────
def store_report(run_id, pdf_bytes) -> str:
    if _enabled():
        try:
            r = httpx.put(f"{BASE}/v1/{APP_ID}/storage/reports/{run_id}.pdf",
                          content=pdf_bytes,
                          headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/pdf"},
                          timeout=30)
            if r.status_code < 300:
                return r.json().get("url", "")
        except Exception:
            pass
    path = f"/tmp/snapfix_report_{run_id}.pdf"
    try:
        with open(path, "wb") as f:
            f.write(pdf_bytes)
    except Exception:
        pass
    return f"file://{path}"


def store_input_file(run_id, file_bytes, filename) -> str:
    if _enabled():
        try:
            r = httpx.put(f"{BASE}/v1/{APP_ID}/storage/inputs/{run_id}/{filename}",
                          content=file_bytes, headers={"Authorization": f"Bearer {KEY}"}, timeout=30)
            if r.status_code < 300:
                return r.json().get("url", "")
        except Exception:
            pass
    return ""


# ── Realtime (write-to-table also drives Butterbase's realtime change feed) ─────
def push_realtime(run_id, event_type, data):
    msg = {"type": event_type, "data": data, "ts": time.time()}
    _realtime.setdefault(run_id, []).append(msg)
    if _enabled():
        try:
            httpx.post(_table("realtime_events"), headers=_headers(),
                       json={"run_id": run_id, **msg}, timeout=10)
        except Exception:
            pass


def get_realtime(run_id) -> list:
    return _realtime.get(run_id, [])


# ── RAG (best-effort) ──────────────────────────────────────────────────────────
def index_readme(run_id, readme_text):
    if _enabled() and readme_text:
        try:
            httpx.post(f"{BASE}/v1/{APP_ID}/rag/ingest", headers=_headers(),
                       json={"content": readme_text, "metadata": {"run_id": run_id, "type": "readme"}},
                       timeout=15)
        except Exception:
            pass


def query_rag(query) -> str:
    if _enabled():
        try:
            r = httpx.post(f"{BASE}/v1/{APP_ID}/rag/query", headers=_headers(),
                           json={"query": query}, timeout=15)
            if r.status_code < 300:
                return r.json().get("answer", "")
        except Exception:
            pass
    return ""
