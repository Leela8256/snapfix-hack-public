"""XTrace Memory — hosted agent memory (facts / episodes / artifacts).

Verified live contract (api.production.xtrace.ai):
  auth   = headers  x-api-key: <key>  +  X-Org-Id: <org>
  WRITE  = POST /v1/memories  body {messages:[{role,content}], user_id, conv_id, app_id, extract_artifacts}
                              -> 202 {object:"ingest_job", id, status}  (ASYNC extraction)
  JOB    = GET  /v1/memories/jobs/{id}  -> status + result.memories_created[]
  SEARCH = POST /v1/memories/search  body {query, app_id (or user_id/agent_id/group_ids), limit}
  LIST   = GET  /v1/memories  query: app_id, type, user_id, limit, ...

IMPORTANT extraction rules (learned empirically + from docs):
  • Extraction is LLM-based and async; memories appear once the ingest job completes.
  • It extracts from CONVERSATIONAL turns phrased as semantic claims. First-person, user-centric
    phrasing works ("In my repo X we found/fixed ..."); a third-person summary blob extracts NOTHING.
  • Facts/episodes are auto-extracted; ARTIFACTS (e.g. the code patch) require extract_artifacts=true.

Touch Point 1 (READ):  search_memory() before the Chain-of-Debate Finder.
Touch Point 2 (WRITE): write_session() after Daytona verification.

Degrades to an in-memory store when XTRACE_API_KEY / XTRACE_ORG_ID are unset.
"""
from __future__ import annotations
import os
import time
import httpx

XTRACE_BASE = os.getenv("XTRACE_BASE_URL", "https://api.production.xtrace.ai")
XTRACE_KEY = os.getenv("XTRACE_API_KEY", "")
XTRACE_ORG = os.getenv("XTRACE_ORG_ID", "")
APP_TAG = "snapfix"
AGENT_USER = "snapfix-agent"   # shared namespace so memory is team-wide (search by app_id)

_local: dict[str, list] = {}


def _enabled() -> bool:
    return bool(XTRACE_KEY and XTRACE_ORG)


def _headers() -> dict:
    return {"x-api-key": XTRACE_KEY, "X-Org-Id": XTRACE_ORG, "Content-Type": "application/json"}


def search_memory(repo_url: str, context=None) -> dict:
    """Search team memory for prior bugs in this repo. Returns {facts, artifacts, episodes}."""
    desc = getattr(context, "description", "") if context else ""
    query = f"bugs and vulnerabilities in {repo_url}: {desc}".strip()
    if not _enabled():
        return {"facts": _local.get(repo_url, []), "artifacts": [], "episodes": []}
    try:
        r = httpx.post(f"{XTRACE_BASE}/v1/memories/search", headers=_headers(),
                       json={"query": query, "app_id": APP_TAG, "limit": 10}, timeout=15)
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        items = data.get("data") or data.get("results") or data.get("memories") or []
        out: dict = {"facts": [], "artifacts": [], "episodes": []}
        for m in items:
            out.setdefault((m.get("type") or "fact") + "s", []).append(m)
        return out
    except Exception as e:
        return {"facts": [], "artifacts": [], "episodes": [], "_error": str(e)}


def write_session(run_id: str, repo_url: str, finding: dict, fix: dict, verification: dict,
                  reconciliation: dict | None = None, human_context: str | None = None) -> dict:
    """Ingest the confirmed finding + fix as a first-person conversation so XTrace extracts a
    fact (the vuln + fix) and an artifact (the patch). Returns {stored, status_code, job_id}."""
    reconciliation = reconciliation or {"status": "new"}
    std = finding.get("standard", "security issue")
    file = finding.get("file", "")
    line = finding.get("line", "")
    patch = fix.get("diff") or fix.get("fixed", "")

    user_msg = (
        f"In my repo {repo_url}, SnapFix found a {std} vulnerability: {finding.get('issue','')} "
        f"in {file}:{line} (severity {finding.get('confidence')}). "
        f"We fixed it — {fix.get('explanation','')} "
        f"Daytona verified the fix with {verification.get('tests_passed',0)}/"
        f"{verification.get('tests_total',0)} tests passing. This finding is "
        f"{reconciliation.get('status','new')}."
    )
    if patch:
        user_msg += f"\nHere is the patch we applied to {file}:\n{patch}"
    if human_context:
        user_msg += f"\nHuman context from review: {human_context}"
    assistant_msg = (f"Recorded the {std} vulnerability in {file} and its verified fix for your "
                     f"repo {repo_url} (reconciliation: {reconciliation.get('status','new')}).")

    if not _enabled():
        _local.setdefault(repo_url, []).append(
            {"type": "fact", "content": user_msg, "_ts": time.time()})
        return {"stored": "local", "status_code": None, "job_id": None}

    try:
        r = httpx.post(f"{XTRACE_BASE}/v1/memories", headers=_headers(), json={
            "messages": [{"role": "user", "content": user_msg},
                         {"role": "assistant", "content": assistant_msg}],
            "user_id": AGENT_USER,
            "conv_id": run_id,
            "app_id": APP_TAG,
            "extract_artifacts": True,
        }, timeout=25)
        body = {}
        try:
            body = r.json()
        except Exception:
            pass
        ok = r.status_code < 300
        return {"stored": "xtrace" if ok else f"http-{r.status_code}",
                "status_code": r.status_code, "job_id": body.get("id")}
    except Exception as e:
        _local.setdefault(repo_url, []).append(
            {"type": "fact", "content": user_msg, "_ts": time.time()})
        return {"stored": "local-fallback", "status_code": None, "job_id": None, "_error": str(e)}


def get_job(job_id: str) -> dict:
    """Poll an ingest job (pending / running / succeeded / failed) and its result."""
    if not _enabled() or not job_id:
        return {}
    try:
        r = httpx.get(f"{XTRACE_BASE}/v1/memories/jobs/{job_id}", headers=_headers(), timeout=15)
        return r.json()
    except Exception:
        return {}


def get_revisions(memory_id: str) -> list:
    if not _enabled():
        return []
    try:
        r = httpx.get(f"{XTRACE_BASE}/v1/memories/{memory_id}/revisions",
                      headers=_headers(), timeout=15)
        return r.json().get("data", [])
    except Exception:
        return []
