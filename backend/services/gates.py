"""Thread-safe human-gate coordination.

The orchestrator runs in a worker thread; the /gate route and the Slack bot resolve gates
from the event loop. A threading.Event bridges the two. Set GATE_AUTO_APPROVE=0 to require
real approvals (Slack / web); default auto-approves after a brief pause for a hands-free demo.
"""
from __future__ import annotations
import os
import threading

_events: dict[str, threading.Event] = {}
_results: dict[str, dict] = {}
_lock = threading.Lock()


def _key(run_id: str, gate: str) -> str:
    return f"{run_id}:{gate}"


def reset_gate(run_id: str, gate: str) -> None:
    with _lock:
        _events[_key(run_id, gate)] = threading.Event()
        _results.pop(_key(run_id, gate), None)


def wait_for_gate(run_id: str, gate: str, timeout: float = 600.0) -> dict:
    key = _key(run_id, gate)
    with _lock:
        ev = _events.setdefault(key, threading.Event())
    ev.wait(timeout=timeout)
    with _lock:
        return _results.pop(key, {"approved": True, "human_context": None, "user_id": "timeout"})


def resolve_gate(run_id: str, gate: str, approved: bool = True,
                 human_context: str | None = None, user_id: str = "user") -> None:
    key = _key(run_id, gate)
    with _lock:
        _results[key] = {"approved": approved, "human_context": human_context, "user_id": user_id}
        _events.setdefault(key, threading.Event()).set()


def auto_approve() -> bool:
    """Whether to auto-approve gates (hands-free demo) vs. wait for a real Slack/web approval.

    Explicit GATE_AUTO_APPROVE wins. Otherwise: auto-approve ONLY when Slack isn't configured,
    so the end-goal flow (every approval through Slack) is the default once a bot token is set.
    """
    explicit = os.getenv("GATE_AUTO_APPROVE")
    if explicit is not None:
        return explicit not in ("0", "false", "False", "")
    return not bool(os.getenv("SLACK_BOT_TOKEN"))
