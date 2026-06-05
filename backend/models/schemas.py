"""Pydantic models for SnapFix v3."""
from __future__ import annotations
from pydantic import BaseModel
from typing import Optional


class StructuredContext(BaseModel):
    error_message: str = ""
    file_references: list[str] = []
    line_numbers: list[int] = []
    repo_hints: list[str] = []
    error_type: str = "Other"
    description: str = ""
    ci_log: Optional[str] = None           # raw CI failure log if entry via webhook


class Reconciliation(BaseModel):
    status: str = "new"                    # new / recurrence / regression
    supersedes_file: Optional[str] = None
    rationale: str = ""


class Finding(BaseModel):
    file: str
    line: Optional[int] = None
    issue: str
    standard: str                          # OWASP ref / CWE
    confidence: str = "MEDIUM"             # HIGH / MEDIUM / LOW
    fix: Optional[str] = None              # JSON: {original, fixed, explanation, citation, file}
    verified: bool = False
    test_output: Optional[str] = None
    xtrace_citation: Optional[str] = None  # prior XTrace memory cited by Finder
    reconciliation: Optional[str] = None   # new / recurrence / regression


class RunState(BaseModel):
    run_id: str
    user_id: Optional[str] = None
    slack_channel_id: Optional[str] = None
    slack_message_ts: Optional[str] = None
    input_type: str
    context: Optional[StructuredContext] = None
    repo_url: Optional[str] = None
    repo_content: dict = {}
    xtrace_results: dict = {}
    human_context: Optional[str] = None
    findings: list[Finding] = []
    events: list[dict] = []
    gate_status: dict = {"gate1": None, "gate2": None, "gate3": None}
    report_url: Optional[str] = None
    error: Optional[str] = None
