"""Slack Bolt bot — the human interface for the 3 gates.

- Passes Slack's url_verification (Events + Interactivity Request URL).
- post_gate_card(): posts an interactive Approve / Reject / Add-Context card per gate.
- Button actions resolve the gate (services.gates.resolve_gate) which unblocks the
  orchestrator thread, persist the approval (Butterbase), and push a realtime gate_update.

Reads SLACK_BOT_TOKEN + SLACK_SIGNING_SECRET + SLACK_DEFAULT_CHANNEL from .env.
"""
from __future__ import annotations
import os
import httpx
from slack_bolt import App
from slack_bolt.adapter.fastapi import SlackRequestHandler

from services import gates, butterbase, runs

WEB_URL = os.getenv("WEB_URL", "http://localhost:5173")
DEFAULT_CHANNEL = os.getenv("SLACK_DEFAULT_CHANNEL", "#bugs")

slack_app = App(
    token=os.getenv("SLACK_BOT_TOKEN"),
    signing_secret=os.getenv("SLACK_SIGNING_SECRET"),
    token_verification_enabled=False,
)
handler = SlackRequestHandler(slack_app)


def _client():
    from slack_sdk import WebClient
    return WebClient(token=os.getenv("SLACK_BOT_TOKEN"))


def post_thread(channel: str, thread_ts: str | None, text: str):
    """Post a progress line into a run's Slack thread (used by services/runs.py)."""
    if not channel:
        return
    try:
        _client().chat_postMessage(channel=channel, thread_ts=thread_ts, text=text)
    except Exception:
        pass


def _download_slack_file(url: str | None) -> bytes | None:
    if not url:
        return None
    try:
        r = httpx.get(url, headers={"Authorization": f"Bearer {os.getenv('SLACK_BOT_TOKEN')}"}, timeout=30)
        if r.status_code < 300:
            return r.content
    except Exception:
        pass
    return None


# ── Gate card (called by the orchestrator when it hits a gate) ─────────────────
def post_gate_card(run_id: str, gate: str, message: str, finding: dict | None = None):
    """Post an interactive gate-approval card to the default channel. Best-effort."""
    finding = finding or {}
    summary = ""
    if finding:
        summary = (f"*{finding.get('standard','')}* · `{finding.get('file','')}:"
                   f"{finding.get('line','')}`\n{finding.get('issue','')}")
    elements = [
        {"type": "button", "text": {"type": "plain_text", "text": "✅ Approve"},
         "style": "primary", "action_id": "gate_approve", "value": f"{run_id}:{gate}"},
        {"type": "button", "text": {"type": "plain_text", "text": "❌ Reject"},
         "style": "danger", "action_id": "gate_reject", "value": f"{run_id}:{gate}"},
    ]
    if gate == "gate1":
        elements.append({"type": "button", "text": {"type": "plain_text", "text": "📝 Add context"},
                         "action_id": "gate_add_context", "value": f"{run_id}:{gate}"})
    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*{gate.upper()}* — {message}"}},
    ]
    if summary:
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": summary}})
    blocks.append({"type": "context", "elements": [
        {"type": "mrkdwn", "text": f"👁️ Watch live → {WEB_URL}/runs/{run_id}"}]})
    blocks.append({"type": "actions", "elements": elements})
    run = runs.get(run_id)
    channel = (run.slack or {}).get("channel") if (run and run.slack) else DEFAULT_CHANNEL
    thread_ts = (run.slack or {}).get("thread_ts") if (run and run.slack) else None
    try:
        _client().chat_postMessage(channel=channel, thread_ts=thread_ts,
                                   text=f"{gate.upper()} — {message}", blocks=blocks)
    except Exception:
        pass


# ── Inbound message (acknowledge + watch-live link) ────────────────────────────
@slack_app.event("message")
def handle_message(event, client):
    """A message in the channel triggers a SnapFix run (text / image / audio)."""
    if event.get("subtype") or event.get("bot_id"):
        return  # ignore bot messages, edits, joins, etc.
    channel = event["channel"]
    thread_ts = event.get("thread_ts") or event.get("ts")
    text = (event.get("text") or "").strip()

    input_type, file_bytes, filename = "text", None, None
    files = event.get("files") or []
    if files:
        f = files[0]
        mt = (f.get("mimetype") or "").lower()
        filename = f.get("name") or "upload"
        if mt.startswith("image/"):
            input_type = "screenshot"
        elif mt.startswith("audio/"):
            input_type = "audio"
        file_bytes = _download_slack_file(f.get("url_private_download") or f.get("url_private"))

    if not text and not file_bytes:
        return

    inputs = {"file_bytes": file_bytes, "filename": filename, "text": text or None,
              "input_type": input_type, "repo_url": None, "user_id": event.get("user", "slack")}
    run_id = runs.start_run(inputs, slack={"channel": channel, "thread_ts": thread_ts})
    try:
        client.chat_postMessage(
            channel=channel, thread_ts=thread_ts,
            text=f"⚙️ SnapFix on it — analyzing your {input_type}. 👁️ Watch live → {WEB_URL}/runs/{run_id}")
    except Exception:
        pass


# ── Gate actions ───────────────────────────────────────────────────────────────
def _parse(value: str):
    run_id, _, gate = value.partition(":")
    return run_id, (gate or "gate1")


@slack_app.action("gate_approve")
def handle_gate_approve(ack, body, client):
    ack()
    run_id, gate = _parse(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    gates.resolve_gate(run_id, gate, approved=True, user_id=user_id)
    butterbase.save_gate_approval(run_id, gate, user_id)
    butterbase.push_realtime(run_id, "gate_update",
                             {"gate": gate, "status": "approved", "approved_by": user_id})
    _respond(client, body, f"✅ {gate.upper()} approved by <@{user_id}>")


@slack_app.action("gate_reject")
def handle_gate_reject(ack, body, client):
    ack()
    run_id, gate = _parse(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    gates.resolve_gate(run_id, gate, approved=False, user_id=user_id)
    butterbase.save_gate_approval(run_id, gate, user_id)
    butterbase.push_realtime(run_id, "gate_update",
                             {"gate": gate, "status": "rejected", "approved_by": user_id})
    _respond(client, body, f"❌ {gate.upper()} rejected by <@{user_id}>")


@slack_app.action("gate_add_context")
def handle_add_context(ack, body, client):
    ack()
    value = body["actions"][0]["value"]
    client.views_open(trigger_id=body["trigger_id"], view={
        "type": "modal", "callback_id": "context_submitted", "private_metadata": value,
        "title": {"type": "plain_text", "text": "Add context"},
        "submit": {"type": "plain_text", "text": "Submit & Approve"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [{
            "type": "input", "block_id": "context_input", "optional": True,
            "label": {"type": "plain_text", "text": "Guide the fix agent (optional)"},
            "element": {"type": "plain_text_input", "action_id": "value", "multiline": True,
                        "placeholder": {"type": "plain_text",
                                        "text": "e.g. also check the password reset flow"}},
        }],
    })


@slack_app.view("context_submitted")
def handle_context_submitted(ack, body):
    ack()
    run_id, gate = _parse(body["view"]["private_metadata"])
    user_id = body["user"]["id"]
    ctx = (body["view"]["state"]["values"].get("context_input", {})
           .get("value", {}).get("value"))
    gates.resolve_gate(run_id, gate, approved=True, human_context=ctx, user_id=user_id)
    butterbase.save_gate_approval(run_id, gate, user_id, human_context=ctx)
    butterbase.push_realtime(run_id, "gate_update",
                             {"gate": gate, "status": "approved", "approved_by": user_id})


def _respond(client, body, text: str):
    try:
        ch = body.get("channel", {}).get("id")
        if ch:
            client.chat_postMessage(channel=ch, text=text)
    except Exception:
        pass
