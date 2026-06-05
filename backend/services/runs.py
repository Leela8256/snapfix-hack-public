"""Run manager — decouples *triggering* a run (Slack or web) from *watching* it (web UI).

A run can be started from a Slack message or the /analyze endpoint; either way it executes
in a background thread and publishes every event to a per-run bus. The web UI subscribes via
GET /runs/{id}/stream (SSE) — that's the "spin up the live view" link the Slack bot posts.

When a run was triggered from Slack, key milestones are also posted back to the Slack thread
so the user gets assurance without leaving Slack.
"""
from __future__ import annotations
import asyncio
import threading
import uuid
from typing import Optional

_loop: Optional[asyncio.AbstractEventLoop] = None  # main server loop (set at app startup)

# Milestones echoed to the Slack thread (one line each, friendly wording).
_SLACK_MILESTONES = {
    "REPO_FETCHER": "🔍",
    "XTRACE_SEARCH": "🧠",
    "BANDIT": "🛡️",
    "COD_REVISER": "🧩",
    "FIX_GENERATOR": "🛠️",
    "DAYTONA": "🧪",
    "XTRACE_WRITE": "🧠",
    "REPORT": "📋",
    "DONE": "✅",
}


def set_loop(loop) -> None:
    global _loop
    _loop = loop


class Run:
    def __init__(self, run_id: str, slack: dict | None = None):
        self.run_id = run_id
        self.events: list[dict] = []
        self.subscribers: set[asyncio.Queue] = set()
        self.done = False
        self.result: dict | None = None
        self.slack = slack          # {"channel": .., "thread_ts": ..} or None
        self._posted: set[str] = set()

    def publish(self, event: dict) -> None:
        self.events.append(event)
        for q in list(self.subscribers):
            if _loop is not None:
                _loop.call_soon_threadsafe(q.put_nowait, event)

    def finish(self, result: dict) -> None:
        self.result = result
        self.done = True
        self.publish({"type": "done", "run_id": self.run_id, **(result or {})})


_runs: dict[str, Run] = {}


def get(run_id: str) -> Run | None:
    return _runs.get(run_id)


def start_run(inputs: dict, slack: dict | None = None) -> str:
    """Create a run, launch the orchestrator in a background thread, return the run_id."""
    run_id = str(uuid.uuid4())   # full UUID so Butterbase DB /runs/{id} GET+PATCH work
    run = Run(run_id, slack)
    _runs[run_id] = run

    from agents.orchestrator import run_snapfix
    from services import butterbase

    butterbase.save_run(run_id, inputs.get("user_id", "slack"),
                        inputs.get("repo_url") or "", inputs.get("input_type", "text"),
                        slack_channel_id=(slack or {}).get("channel"),
                        slack_message_ts=(slack or {}).get("thread_ts"))

    run.publish({"type": "log", "tag": "INIT", "text": "SnapFix starting",
                 "sub": f"run_id: {run_id}", "run_id": run_id})

    def emit(tag: str, text: str, sub: str = ""):
        run.publish({"type": "log", "tag": tag, "text": text, "sub": sub, "run_id": run_id})
        if tag == "GATE":
            run.publish({"type": "gate", "gate": sub, "text": text, "run_id": run_id})
        _maybe_post_slack(run, tag, text, sub)

    def done_fn(result: dict):
        run.finish(result)
        if run.slack:
            verdict = (result.get("meta", {}) or {}).get("error")
            _post_slack(run, "✅ Done — report ready." if not verdict else f"⚠️ Stopped: {verdict}")

    threading.Thread(target=run_snapfix, args=(run_id, inputs, emit, done_fn), daemon=True).start()
    return run_id


async def stream(run_id: str):
    """Async generator of a run's events: replay buffered, then live until done."""
    run = _runs.get(run_id)
    if not run:
        yield {"type": "error", "text": f"unknown run {run_id}"}
        return
    for e in list(run.events):
        yield e
    if run.done:
        return
    q: asyncio.Queue = asyncio.Queue()
    run.subscribers.add(q)
    try:
        while True:
            e = await q.get()
            yield e
            if e.get("type") == "done":
                break
    finally:
        run.subscribers.discard(q)


def _maybe_post_slack(run: Run, tag: str, text: str, sub: str) -> None:
    if not run.slack or tag not in _SLACK_MILESTONES or tag in run._posted:
        return
    run._posted.add(tag)
    icon = _SLACK_MILESTONES[tag]
    line = f"{icon} {text}" + (f" — {sub}" if sub else "")
    _post_slack(run, line)


def _post_slack(run: Run, text: str) -> None:
    try:
        from services import slack_bot
        slack_bot.post_thread(run.slack.get("channel"), run.slack.get("thread_ts"), text)
    except Exception:
        pass
