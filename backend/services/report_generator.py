"""Report generator — the final deliverable: a plain-English compliance security report PDF.

LLM via the Butterbase gateway (services.llm); stored via Butterbase Storage (services.butterbase).
"""
from __future__ import annotations
import io
import json
from services.llm import chat
from services.butterbase import store_report

REPORT_PROMPT = """You are a security engineer writing a professional compliance report.
Given the finding, fix, verification results, and audit trail, write a clear plain-English
report a non-technical manager or CISO can understand.

Structure:
1. Executive Summary (2-3 sentences)
2. Finding (severity, standard, file, line, plain-English description)
3. Recommended Fix (before/after, plain explanation)
4. Verification Results (test output summary)
5. Audit Trail (who approved each gate, when, any human context)
6. Agent Memory Note (this finding is now in the team's XTrace memory)

Be professional. Cite OWASP/CWE. No jargon without explanation. Return plain text for PDF."""


def generate_report(run_id: str, finding: dict, fix: dict, verification: dict,
                    audit_trail: list, repo_url: str) -> tuple[str, str]:
    """Generate the report text via the gateway, render a PDF, store it. Returns (url, text)."""
    payload = {"run_id": run_id, "repo_url": repo_url, "finding": finding,
               "fix": fix, "verification": verification, "audit_trail": audit_trail}
    try:
        text = chat(
            [{"role": "system", "content": REPORT_PROMPT},
             {"role": "user", "content": json.dumps(payload, default=str)}],
            max_tokens=2000,
        )
    except Exception as e:
        text = (f"SnapFix Security Report — run {run_id}\nRepo: {repo_url}\n\n"
                f"[report generation unavailable: {e}]")
    pdf = render_to_pdf(text, run_id)
    url = store_report(run_id, pdf)
    return url, text


def render_to_pdf(text: str, run_id: str) -> bytes:
    """Render report text to PDF bytes (reportlab); falls back to plain bytes."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError:
        return text.encode()

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 750
    for raw in text.split("\n"):
        line = raw
        while len(line) > 100:
            c.drawString(50, y, line[:100]); line = line[100:]; y -= 14
            if y < 50:
                c.showPage(); y = 750
        c.drawString(50, y, line); y -= 14
        if y < 50:
            c.showPage(); y = 750
    c.save()
    return buf.getvalue()
