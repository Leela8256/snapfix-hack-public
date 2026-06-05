"""Bandit static security scanner — cross-validation layer.

Runs on cloned repo files BEFORE the Chain-of-Debate agents. No API key, ~seconds.
If Bandit flags the same file/line as the agents, the finding is independently verified
(objective signal #1; Daytona's passing tests are signal #2).
"""
from __future__ import annotations
import subprocess
import sys
import json
import tempfile
import os

# Fallback Bandit test-id -> CWE map (bandit usually emits issue_cwe directly).
_BANDIT_CWE = {
    "B608": "CWE-89",                                  # SQL injection
    "B105": "CWE-798", "B106": "CWE-798", "B107": "CWE-798",  # hardcoded password
    "B201": "CWE-94",                                   # flask debug
    "B301": "CWE-502",                                  # pickle
    "B307": "CWE-95",                                   # eval
    "B501": "CWE-295",                                  # ssl verify disabled
    "B601": "CWE-78", "B602": "CWE-78",                 # shell / subprocess injection
    "B703": "CWE-79", "B704": "CWE-79",                 # XSS
}


def scan_repo(repo_files: dict) -> dict:
    """Write the repo's .py files to a temp dir and run Bandit.

    Returns {"issues": [{file, line, test_id, severity, cwe, text}], "error": None}.
    """
    if not repo_files:
        return {"issues": [], "error": None}

    with tempfile.TemporaryDirectory() as tmpdir:
        written = 0
        for path, content in repo_files.items():
            if not path.endswith(".py") or not isinstance(content, str):
                continue
            # flatten path so nested files don't collide; reversed for display
            flat = path.strip("/").replace("/", "__")
            try:
                with open(os.path.join(tmpdir, flat), "w") as f:
                    f.write(content)
                written += 1
            except Exception:
                pass
        if written == 0:
            return {"issues": [], "error": None}

        try:
            result = subprocess.run(
                [sys.executable, "-m", "bandit", "-r", tmpdir, "-f", "json", "-q"],
                capture_output=True, text=True, timeout=60,
            )
            data = json.loads(result.stdout or "{}")
        except FileNotFoundError:
            return {"issues": [], "error": "bandit not installed"}
        except Exception as e:
            return {"issues": [], "error": str(e)}

        issues = []
        for it in data.get("results", []):
            cwe_obj = it.get("issue_cwe") or {}
            cwe = (f"CWE-{cwe_obj.get('id')}" if cwe_obj.get("id")
                   else _BANDIT_CWE.get(it.get("test_id", ""), ""))
            issues.append({
                "file": os.path.basename(it.get("filename", "")).replace("__", "/"),
                "line": it.get("line_number"),
                "test_id": it.get("test_id"),
                "severity": it.get("issue_severity"),
                "cwe": cwe,
                "text": it.get("issue_text"),
            })
        return {"issues": issues, "error": None}


def format_for_prompt(bandit_results: dict) -> str:
    """Format Bandit findings for injection into the CoD Finder prompt."""
    issues = (bandit_results or {}).get("issues", [])
    if not issues:
        return "Bandit static scan: no issues found."
    lines = ["Bandit static analysis found these issues (independently verified):"]
    for i in issues:
        lines.append(
            f"  - {i['test_id']} ({i['cwe']}) · {i['severity']} · "
            f"{i['file']}:{i['line']} — {i['text']}"
        )
    return "\n".join(lines)
