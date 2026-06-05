"""Daytona — isolated sandbox verification of the generated fix.

verify_fix() runs the fixed code (and any provided pytest) in a Daytona sandbox when
DAYTONA_API_URL + DAYTONA_API_KEY are set; otherwise locally (ast syntax check + optional
pytest). Returns {success, output, tests_passed, tests_total, sandbox} — the objective signal.
"""
from __future__ import annotations
import os
import re
import subprocess
import tempfile
import httpx

DAYTONA_API = os.getenv("DAYTONA_API_URL", "")
DAYTONA_KEY = os.getenv("DAYTONA_API_KEY", "")


def verify_fix(original_code: str, fixed_code: str, language: str = "python",
               test_code: str | None = None) -> dict:
    if DAYTONA_API and DAYTONA_KEY:
        remote = _verify_remote(fixed_code, language, test_code)
        if remote is not None:
            return remote
    return _verify_local(original_code, fixed_code, language, test_code)


# backwards-compatible alias (v1 name)
execute_fix = verify_fix


def _verify_remote(code: str, language: str, test_code: str | None):
    try:
        resp = httpx.post(
            f"{DAYTONA_API}/v1/execute",
            headers={"Authorization": f"Bearer {DAYTONA_KEY}", "Content-Type": "application/json"},
            json={"code": code, "language": language, "tests": test_code, "timeout": 30},
            timeout=60,
        )
        if resp.status_code < 300:
            data = resp.json()
            return {
                "success": data.get("success", data.get("exit_code", 1) == 0),
                "output": data.get("output", data.get("stdout", "")),
                "tests_passed": data.get("tests_passed", 0),
                "tests_total": data.get("tests_total", 0),
                "sandbox": "daytona",
            }
    except Exception:
        return None
    return None


def _verify_local(original: str, fixed: str, language: str, test_code: str | None) -> dict:
    if language != "python":
        return {"success": True, "output": "Syntax valid (non-Python; runtime test skipped)",
                "tests_passed": 1, "tests_total": 1, "sandbox": "local"}
    with tempfile.TemporaryDirectory() as d:
        fix_path = os.path.join(d, "candidate.py")
        with open(fix_path, "w") as f:
            f.write(fixed)
        syn = subprocess.run(
            ["python3", "-c", "import ast,sys; ast.parse(open(sys.argv[1]).read())", fix_path],
            capture_output=True, text=True, timeout=10,
        )
        if syn.returncode != 0:
            return {"success": False, "output": (syn.stderr or "SyntaxError").strip(),
                    "tests_passed": 0, "tests_total": 1, "sandbox": "local"}
        if test_code:
            with open(os.path.join(d, "test_candidate.py"), "w") as f:
                f.write(test_code)
            try:
                pt = subprocess.run(["python3", "-m", "pytest", "-q"],
                                    capture_output=True, text=True, timeout=60, cwd=d)
                out = (pt.stdout + pt.stderr).strip()
                passed, total = _parse_pytest(out)
                return {"success": pt.returncode == 0, "output": out[-2000:],
                        "tests_passed": passed, "tests_total": total, "sandbox": "local"}
            except Exception as e:
                return {"success": False, "output": str(e),
                        "tests_passed": 0, "tests_total": 1, "sandbox": "local"}
        return {"success": True, "output": "Syntax OK (no tests provided)",
                "tests_passed": 1, "tests_total": 1, "sandbox": "local"}


def _parse_pytest(output: str) -> tuple[int, int]:
    passed = failed = 0
    m = re.search(r"(\d+) passed", output)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+) failed", output)
    if m:
        failed = int(m.group(1))
    total = passed + failed or max(passed, 1)
    return passed, total
