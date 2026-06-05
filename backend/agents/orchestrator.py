"""SnapFix orchestrator — conducts the full run and emits a log event for EVERY step
(so the web UI shows each stage live).

The Chain-of-Debate runs via the real RocketRide .pipe when ROCKETRIDE creds are present,
else via the app-side cod_agent fallback. Human gates (1/2/3) are enforced here because
RocketRide has no gate node: diagnose -> GATE 1 -> fix -> GATE 2 -> verify -> GATE 3 -> record.
"""
from __future__ import annotations
import json
import time
from models.schemas import RunState, Finding
from agents import input_parser, repo_fetcher, cod_agent, fix_generator, verifier
from services import bandit_scanner, xtrace, butterbase, report_generator, rocketride_runner, gates


def run_snapfix(run_id: str, inputs: dict, emit, done_fn):
    state = RunState(run_id=run_id, input_type=inputs.get("input_type", "text"),
                     user_id=inputs.get("user_id"), repo_url=inputs.get("repo_url"))
    audit: list = []

    def log(tag, text, sub=""):
        emit(tag, text, sub)
        audit.append({"tag": tag, "text": text, "sub": sub, "ts": time.time()})
        butterbase.save_run_event(run_id, tag, {"text": text, "sub": sub})
        butterbase.push_realtime(run_id, "log", {"tag": tag, "text": text, "sub": sub})

    def gate(name, message, finding=None) -> bool:
        gates.reset_gate(run_id, name)
        emit("GATE", message, name)
        butterbase.push_realtime(run_id, "gate", {"gate": name, "status": "pending", "message": message})
        try:
            from services import slack_bot
            slack_bot.post_gate_card(run_id, name, message, finding.model_dump() if finding else {})
        except Exception:
            pass
        if gates.auto_approve():
            time.sleep(1.0)
            gates.resolve_gate(run_id, name, approved=True, user_id="auto")
        result = gates.wait_for_gate(run_id, name)
        approved = result.get("approved", True)
        state.gate_status[name] = "approved" if approved else "rejected"
        if result.get("human_context"):
            state.human_context = result["human_context"]
        butterbase.push_realtime(run_id, "gate_update",
                                 {"gate": name, "status": state.gate_status[name],
                                  "approved_by": result.get("user_id")})
        emit("GATE_UPDATE", f"{name} {state.gate_status[name]}", result.get("user_id", ""))
        return approved

    try:
        # 1) PARSE INPUT (multimodal -> StructuredContext, via Butterbase gateway)
        log("INPUT_PARSER", f"Reading {state.input_type} input", "Butterbase gateway")
        context = input_parser.parse(inputs.get("file_bytes"), inputs.get("text"),
                                     state.input_type, inputs.get("ci_log"), inputs.get("filename"))
        state.context = context
        log("INPUT_PARSER", f"Parsed: {context.error_type}", (context.error_message or "")[:80])

        # 2) FETCH REPO (git clone) + index README into Butterbase RAG
        fetched = repo_fetcher.select_and_fetch(context, state.repo_url, log)
        state.repo_content = fetched.get("files", {})
        state.repo_url = fetched.get("repo_url") or state.repo_url
        log("REPO_FETCHER", f"{len(state.repo_content)} files indexed",
            fetched.get("_error", "") or (state.repo_url or "")[:60])
        butterbase.index_readme(run_id, fetched.get("readme", ""))

        # 3) XTRACE SEARCH (read team memory)
        log("XTRACE_SEARCH", "Searching team memory...", state.repo_url or "")
        state.xtrace_results = xtrace.search_memory(state.repo_url or "", context)
        log("XTRACE_SEARCH", f"{len(state.xtrace_results.get('facts', []))} prior memory item(s)", "")

        # 4) BANDIT scan (independent cross-validation)
        log("BANDIT", "Static security scan...", "bandit")
        bandit_results = bandit_scanner.scan_repo(state.repo_content)
        log("BANDIT", f"Bandit: {len(bandit_results.get('issues', []))} issue(s)",
            bandit_results.get("error") or "")

        # 5) CHAIN OF DEBATE (RocketRide pipe if creds, else app-side)
        finding, recon = _run_cod(context, state, bandit_results, log)
        state.findings = [finding]

        # GATE 1
        if not gate("gate1", f"Finding: {finding.standard} in {finding.file}. Approve before fix?", finding):
            raise RuntimeError("Run stopped at Gate 1")

        # 6) FIX GENERATION (honors human context from Gate 1)
        finding = fix_generator.generate_fix(finding, state.repo_content, state.human_context, log)
        state.findings = [finding]

        # GATE 2
        if not gate("gate2", "Fix ready. Review the diff before sandbox verification?", finding):
            raise RuntimeError("Run stopped at Gate 2")

        # 7) DAYTONA verification (objective signal)
        finding = verifier.verify(finding, state.repo_content, log)
        state.findings = [finding]

        # GATE 3
        if not gate("gate3", f"Verified={finding.verified}. Approve to record + report?", finding):
            raise RuntimeError("Run stopped at Gate 3")

        # 8) XTRACE WRITE (fact + artifact + episode; supersede on regression)
        log("XTRACE_WRITE", "Writing to team memory...", recon.get("status", "new"))
        fix_obj = json.loads(finding.fix) if finding.fix else {}
        verification = {"success": finding.verified, "tests_passed": 1 if finding.verified else 0,
                        "tests_total": 1, "output": finding.test_output}
        xres = xtrace.write_session(run_id, state.repo_url or "", finding.model_dump(), fix_obj,
                                    verification, reconciliation=recon,
                                    human_context=state.human_context)
        if xres.get("stored") == "xtrace":
            log("XTRACE_WRITE", "Ingested to XTrace (async extraction)", f"job {xres.get('job_id', '')}")
        else:
            log("XTRACE_WRITE", f"XTrace write: {xres.get('stored')}", str(xres.get("status_code") or ""))

        # 9) REPORT (PDF -> Butterbase storage)
        log("REPORT", "Generating security report...", "")
        report_url, _ = report_generator.generate_report(
            run_id, finding.model_dump(), fix_obj, verification, audit, state.repo_url or "")
        state.report_url = report_url
        log("REPORT", "Security report ready", (report_url or "")[:60])

        log("DONE", "SnapFix complete", f"{finding.standard} · verified={finding.verified}")
    except Exception as e:
        log("DONE", f"Error: {str(e)[:140]}", "")
        state.error = str(e)

    butterbase.update_run_status(run_id, "complete" if not state.error else "error",
                                 findings=[f.model_dump() for f in state.findings],
                                 report_url=state.report_url)
    done_fn({
        "findings": [f.model_dump() for f in state.findings],
        "report_url": state.report_url,
        "meta": {"repo_url": state.repo_url, "input_type": state.input_type,
                 "gate_status": state.gate_status, "error": state.error},
    })


def _run_cod(context, state, bandit_results, log):
    """Diagnosis via the real RocketRide pipe when creds are present, else app-side CoD."""
    if rocketride_runner.available():
        log("ROCKETRIDE", "Running multi-agent debate in RocketRide pipe...", "snapfix.pipe")
        question = _assemble_question(context, state.repo_content, state.xtrace_results, bandit_results)
        raw = rocketride_runner.run_diagnosis(question)
        if raw:
            finding = Finding(
                file=raw.get("file", "unknown"), line=raw.get("line"),
                issue=raw.get("issue", ""), standard=raw.get("standard", ""),
                confidence=raw.get("confidence", "MEDIUM"),
                xtrace_citation=raw.get("xtrace_citation"),
                reconciliation=raw.get("reconciliation", "new"))
            recon = {"status": raw.get("reconciliation", "new"), "rationale": "via RocketRide pipe"}
            log("COD_REVISER", f"RocketRide confirmed · {finding.standard}", (finding.issue or "")[:70])
            if recon["status"] in ("regression", "recurrence"):
                log("XTRACE_RECONCILE", recon["status"].upper(), "")
            return finding, recon
        log("ROCKETRIDE", "Pipe unavailable — using app-side debate", "fallback")
    return cod_agent.run_cod(context, state.repo_content, state.xtrace_results, bandit_results, log)


def _assemble_question(context, repo_files, xtrace_results, bandit_results) -> str:
    code = cod_agent._relevant_code(context, repo_files)
    xc = cod_agent._format_xtrace(xtrace_results)
    bc = bandit_scanner.format_for_prompt(bandit_results or {})
    return (f"Error context: {context.model_dump_json()}\n\n"
            f"XTrace prior memory:\n{xc}\n\n{bc}\n\nCode:\n{code}")
