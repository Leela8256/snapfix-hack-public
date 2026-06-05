"""Repo fetcher — git clone -> {path: content} + README (replaces the v1 Apify path)."""
from __future__ import annotations
import os
import subprocess
import tempfile

CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".java",
            ".rs", ".c", ".cpp", ".cs", ".php"}
_SKIP = ("/.git", "/node_modules", "/venv", "/.venv", "/dist", "/build", "/__pycache__")


def fetch(repo_url: str, context=None) -> dict:
    """Shallow-clone a repo. Returns {"files": {path: content}, "readme": str}."""
    if not repo_url:
        return {"files": {}, "readme": ""}
    files: dict[str, str] = {}
    readme = ""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(["git", "clone", "--depth", "1", repo_url, tmp],
                           capture_output=True, timeout=60, check=True)
        except Exception as e:
            return {"files": {}, "readme": "", "_error": str(e)}
        for root, _, names in os.walk(tmp):
            if any(skip in root for skip in _SKIP):
                continue
            for fn in names:
                path = os.path.join(root, fn)
                rel = os.path.relpath(path, tmp)
                if fn.lower().startswith("readme") and not readme:
                    try:
                        readme = open(path, errors="ignore").read()[:8000]
                    except Exception:
                        pass
                if any(fn.endswith(ext) for ext in CODE_EXT):
                    try:
                        files[rel] = open(path, errors="ignore").read()
                    except Exception:
                        pass
    return {"files": files, "readme": readme}


def select_and_fetch(context, repo_url: str | None = None, emit=None) -> dict:
    """Pick the repo and fetch it: explicit URL -> a github hint in the message -> autonomous
    scan of REPO_CANDIDATES (scoring by how well file paths match the error's file_references).
    Returns {"files", "readme", "repo_url"} (+ optional "_error")."""
    def _log(text, sub=""):
        if emit:
            emit("REPO_FETCHER", text, sub)

    if repo_url:
        _log("Cloning repo...", repo_url[:60])
        r = fetch(repo_url, context); r["repo_url"] = repo_url
        return r

    for h in (getattr(context, "repo_hints", None) or []):
        if "github.com" in h:
            u = h if h.startswith("http") else f"https://{h}"
            _log("Cloning repo from hint...", u[:60])
            r = fetch(u, context); r["repo_url"] = u
            return r

    candidates = [c.strip() for c in os.getenv("REPO_CANDIDATES", "").split(",") if c.strip()]
    if not candidates and os.getenv("DEMO_REPO_URL"):
        candidates = [os.getenv("DEMO_REPO_URL")]
    if not candidates:
        _log("No repo to scan — analysing from context only", "")
        return {"files": {}, "readme": "", "repo_url": None}

    refs = [r.lower() for r in (getattr(context, "file_references", None) or [])]
    best, best_score = None, -1
    for i, u in enumerate(candidates, 1):
        _log(f"Scanning repo {i}/{len(candidates)}...", u[:60])
        r = fetch(u, context)
        files = r.get("files", {})
        score = sum(5 for path in files if any(ref and ref in path.lower() for ref in refs))
        score += 1 if files else 0
        r["repo_url"] = u
        if score > best_score:
            best, best_score = r, score
        if best_score >= 5:
            break
    _log("Selected repo", (best or {}).get("repo_url", "")[:60])
    return best or {"files": {}, "readme": "", "repo_url": None}


def discover_repo(hints) -> str | None:
    """Pick a GitHub repo URL out of vision-extracted hints, else the demo repo."""
    for h in (hints or []):
        if "github.com" in h:
            return h if h.startswith("http") else f"https://{h}"
    return os.getenv("DEMO_REPO_URL") or None
