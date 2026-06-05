"""Daytona sandbox verification of the generated fix (objective pass/fail signal)."""
from __future__ import annotations
import json
from models.schemas import Finding
from services import daytona

_LANG = {"py": "python", "js": "javascript", "jsx": "javascript", "ts": "typescript",
         "tsx": "typescript", "go": "go", "rb": "ruby", "java": "java"}


def verify(finding: Finding, repo_files: dict, emit, test_code: str | None = None) -> Finding:
    if not finding.fix:
        return finding
    try:
        fix = json.loads(finding.fix)
    except Exception:
        fix = {}
    original, fixed = fix.get("original", ""), fix.get("fixed", "")
    ext = finding.file.rsplit(".", 1)[-1] if "." in (finding.file or "") else "py"
    language = _LANG.get(ext, "python")

    emit("DAYTONA", "Running fix in isolated sandbox", f"{language} · {finding.file}")
    result = daytona.verify_fix(original, fixed, language, test_code=test_code)

    finding.verified = result.get("success", False)
    finding.test_output = result.get("output", "")
    passed, total = result.get("tests_passed", 0), result.get("tests_total", 1)
    emit("DAYTONA",
         f"{passed}/{total} tests {'passing' if finding.verified else 'FAILED'}",
         f"sandbox: {result.get('sandbox', 'local')}")
    return finding
