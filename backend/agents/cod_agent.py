"""Chain of Debate: Finder -> Challenger -> Reviser + XTrace reconciliation.

All LLM calls go through the Butterbase gateway (services.llm). This is the app-side
implementation, used directly as a robust fallback when the RocketRide pipe is unavailable,
and it always supplies the XTrace reconciliation (new / recurrence / regression) logic.
"""
from __future__ import annotations
import json
from models.schemas import Finding
from services.llm import chat
from services import bandit_scanner

FINDER_PROMPT = """You are a senior debugging engineer. Given an error context, relevant code,
prior team memory (XTrace), and an independent Bandit static scan, find the ROOT CAUSE — not the
symptom. If a prior memory matches, note it. Return ONLY JSON:
{"file","line","issue","standard"(OWASP/CWE),"confidence"(HIGH/MEDIUM/LOW),"xtrace_citation"(or null)}"""

CHALLENGER_PROMPT = """You are a skeptical senior engineer reviewing a bug finding. Is it the true
root cause or just a symptom? Could it be upstream, async, or config? Return ONLY JSON:
{"agree":bool,"challenge":"...","suggested_investigation":"..."}"""

REVISER_PROMPT = """You were challenged. Reconsider with the challenge + code context. Confirm or
revise, citing OWASP/CWE/docs. Return ONLY JSON:
{"file","line","issue","standard","confidence","revision_note"}"""

RECONCILE_PROMPT = """Reconcile a confirmed finding against the team's prior XTrace memory.
Return ONLY JSON: {"status":"new"|"recurrence"|"regression","supersedes_file":<file|null>,"rationale":"one sentence"}
- new: no prior fact covers this file/issue
- recurrence: a prior fact describes the same still-open issue
- regression: a prior fact for this file was marked FIXED/resolved, but the issue is present again"""


def _loads(raw, default=None):
    try:
        s = (raw or "").strip()
        if s.startswith("```"):
            s = s.strip("`")
            if s.lower().startswith("json"):
                s = s[4:]
        return json.loads(s)
    except Exception:
        return default if default is not None else {}


def finder(context, repo_files, xtrace_results=None, bandit_results=None) -> dict:
    code = _relevant_code(context, repo_files)
    xc = _format_xtrace(xtrace_results)
    bc = bandit_scanner.format_for_prompt(bandit_results or {})
    raw = chat([{"role": "system", "content": FINDER_PROMPT},
                {"role": "user", "content":
                    f"Error: {context.model_dump_json()}\n\nXTrace prior memory:\n{xc}\n\n{bc}\n\nCode:\n{code}"}],
               max_tokens=600)
    return _loads(raw, {"issue": raw, "confidence": "MEDIUM"})


def challenger(finder_output, repo_files) -> dict:
    code = (list(repo_files.values())[0][:3000] if repo_files else "")
    raw = chat([{"role": "system", "content": CHALLENGER_PROMPT},
                {"role": "user", "content": f"Finding: {json.dumps(finder_output)}\n\nCode:\n{code}"}],
               max_tokens=400)
    return _loads(raw, {"agree": True, "challenge": ""})


def reviser(finder_output, challenger_output, xtrace_results=None) -> tuple[Finding, dict]:
    if challenger_output.get("agree", True):
        revised = finder_output
    else:
        raw = chat([{"role": "system", "content": REVISER_PROMPT},
                    {"role": "user", "content":
                        f"Original: {json.dumps(finder_output)}\nChallenge: {json.dumps(challenger_output)}"}],
                   max_tokens=600)
        revised = _loads(raw, finder_output)
    finding = Finding(
        file=revised.get("file", finder_output.get("file", "unknown")),
        line=revised.get("line", finder_output.get("line")),
        issue=revised.get("issue", finder_output.get("issue", "")),
        standard=revised.get("standard", finder_output.get("standard", "")),
        confidence=revised.get("confidence", "MEDIUM"),
        xtrace_citation=finder_output.get("xtrace_citation"),
    )
    recon = _reconcile(finding.model_dump(), xtrace_results or {})
    finding.reconciliation = recon["status"]
    return finding, recon


def _reconcile(finding, xtrace_results) -> dict:
    facts = (xtrace_results or {}).get("facts", [])
    if not facts:
        return {"status": "new", "supersedes_file": None, "rationale": "No prior memory."}
    raw = chat([{"role": "system", "content": RECONCILE_PROMPT},
                {"role": "user", "content":
                    f"Confirmed finding: {json.dumps(finding, default=str)}\n\n"
                    f"Prior facts: {json.dumps(facts[:5], default=str)}"}],
               max_tokens=200)
    return _loads(raw, {"status": "new", "supersedes_file": None, "rationale": "parse-fallback"})


def run_cod(context, repo_files, xtrace_results, bandit_results, emit) -> tuple[Finding, dict]:
    """Run the full debate, emitting a log event per step so the UI shows each agent fire."""
    emit("COD_FINDER", "Finder: locating root cause...", (context.error_message or "")[:70])
    f = finder(context, repo_files, xtrace_results, bandit_results)
    emit("COD_FINDER", f"Finder: {str(f.get('issue', ''))[:70]}", f.get("standard", ""))

    emit("COD_CHALLENGER", "Challenger: is this the real root cause?", "")
    c = challenger(f, repo_files)
    emit("COD_CHALLENGER",
         "Challenger disagrees" if not c.get("agree", True) else "Challenger confirms",
         str(c.get("challenge", ""))[:70])

    finding, recon = reviser(f, c, xtrace_results)
    emit("COD_REVISER", f"Reviser: confirmed · {finding.standard}", (finding.issue or "")[:70])
    if recon["status"] in ("regression", "recurrence"):
        verb = "Superseding prior belief" if recon["status"] == "regression" else "Matches prior open issue"
        emit("XTRACE_RECONCILE", f"{recon['status'].upper()}: {verb}", recon.get("rationale", ""))
    return finding, recon


def _relevant_code(context, repo_content) -> str:
    rel = []
    for ref in (context.file_references or [])[:3]:
        for path, content in repo_content.items():
            if ref.lower() in path.lower():
                rel.append(f"# {path}\n{content[:2000]}")
    if not rel and repo_content:
        for path, content in list(repo_content.items())[:3]:
            rel.append(f"# {path}\n{content[:1200]}")
    return "\n\n".join(rel) or "No code found."


def _format_xtrace(xtrace_results) -> str:
    facts = (xtrace_results or {}).get("facts", [])
    if not facts:
        return "No prior memory for this repo."
    lines = ["Prior bugs recorded for this repo:"]
    for f in facts[:3]:
        lines.append(f"  - {f.get('content', f.get('text', ''))}")
    return "\n".join(lines)
