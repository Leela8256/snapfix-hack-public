"""Citation-first fix generation (via the Butterbase gateway). Honors human context from Gate 1."""
from __future__ import annotations
import json
from models.schemas import Finding
from services.llm import chat

FIX_PROMPT = """You are an expert security engineer generating a precise, cited fix.
Given a finding and the original code (plus optional human guidance), produce the MINIMAL fix —
change only what's necessary to fix the root cause. Return ONLY JSON:
{"original_snippet","fixed_snippet","explanation"(one sentence),"citation"(OWASP/CWE/docs ref)}"""


def generate_fix(finding: Finding, repo_files: dict, human_context: str | None, emit) -> Finding:
    code = _file_code(finding.file, repo_files)
    emit("FIX_GENERATOR", f"Generating cited fix for {finding.file}", finding.standard)
    user = (f"Finding:\n{finding.model_dump_json()}\n\n"
            f"Original code ({finding.file}):\n{code[:3000]}")
    if human_context:
        user += f"\n\nHuman guidance to incorporate: {human_context}"
    raw = chat([{"role": "system", "content": FIX_PROMPT},
                {"role": "user", "content": user}], max_tokens=1000)
    data = _loads(raw, {"original_snippet": "", "fixed_snippet": "",
                        "explanation": raw, "citation": finding.standard})
    finding.fix = json.dumps({
        "original": data.get("original_snippet", ""),
        "fixed": data.get("fixed_snippet", ""),
        "explanation": data.get("explanation", ""),
        "citation": data.get("citation", finding.standard),
        "file": finding.file,
    })
    emit("FIX_GENERATOR", f"Fix ready · {finding.file}", str(data.get("citation", ""))[:60])
    return finding


def _loads(raw, default):
    try:
        s = (raw or "").strip()
        if s.startswith("```"):
            s = s.strip("`")
            if s.lower().startswith("json"):
                s = s[4:]
        return json.loads(s)
    except Exception:
        return default


def _file_code(filename: str, repo_files: dict) -> str:
    for path, content in repo_files.items():
        if filename and filename.lower() in path.lower():
            return content
    return "# File not found in fetched repo"
