# SnapFix

> **Your screenshot is your bug report — fixed, verified, and reported before you leave Slack.**

SnapFix is an autonomous code‑review and bug‑fix agent that lives **inside Slack**. A developer drops a bug report — a **screenshot**, a **photo of a sticky note**, a **voice memo**, or plain **text** — into a channel. SnapFix then, on its own:

1. figures out **which repository** the bug is in,
2. diagnoses the **root cause** through a multi‑agent **Chain of Debate**,
3. generates a **minimal, cited fix**,
4. **verifies** it in an isolated sandbox,
5. records the outcome to **durable team memory**, and
6. delivers a plain‑English **security report** —

…with **three human approval gates**, all handled through Slack interactive buttons. A web dashboard **mirrors the entire run live** so anyone can watch the agent think.

**The 30 / 70 principle:** the agent investigates, cites, and verifies (the 70%); a human **approves every gate in Slack** (the 30%). Nothing ships without a person clicking *Approve*.

---

## Sponsor Integration

SnapFix is built on the three mandatory sponsor platforms, each woven into the core product (not bolted on), plus a few supporting tools.

### 🚀 RocketRide — pipeline & multi‑agent orchestration
- The reasoning core is a **real RocketRide `.pipe`** ([`backend/pipelines/snapfix.pipe`](backend/pipelines/snapfix.pipe), **24 components**): `webhook → question → RAG (embedding + Chroma) → orchestrator agent` coordinating **Finder → Challenger → Reviser → FixGen** sub‑agents in a hierarchical *agent‑as‑tool* debate. Each agent has its own LLM + internal memory, and the Finder wields `tool_git` / `tool_github` / `tool_python`.
- It's driven from the FastAPI app via the **async `RocketRideClient`** ([`services/rocketride_runner.py`](backend/services/rocketride_runner.py)) against the self‑hosted RocketRide engine; if the engine key isn't present it transparently falls back to an **equivalent app‑side Chain of Debate**, so the product always runs.
- RocketRide has no human‑gate primitive, so the **3 approval gates are orchestrated app‑side** around the pipeline.
- **Unlocks:** a genuine, inspectable multi‑agent debate instead of a single opaque LLM call — judges (and users) watch Finder/Challenger/Reviser fire one by one.

### 🧈 Butterbase — backend + AI gateway (all six features)
- **AI Model Gateway** — **100% of LLM + vision calls** (input parsing, the 3 debate agents, fix generation, the report) route through Butterbase's OpenAI‑compatible gateway ([`services/llm.py`](backend/services/llm.py)). One key for `gpt‑4o`, Claude, and 300+ models — including the LLMs *inside* the RocketRide pipeline.
- **Database** — every run and audit event is persisted to Butterbase tables (`runs`, `audit_events`, `realtime_events`), created via the `schema/apply` API.
- **Auth** — Butterbase login / JWT (optional; the UI is guest‑able).
- **Storage** — the final PDF report.
- **Realtime + RAG** — gate/status events and repo‑README grounding for the debate.
- **Hosting** — the web dashboard is **deployed on Butterbase** at **https://snapfix.butterbase.dev**.
- **Unlocks:** one platform for the model gateway, the data of record, and the hosted UI — the whole product experience flows through it.

### 🧠 XTrace — persistent agent memory
- **Read (before the debate):** `search_memory()` recalls prior bugs for the repo; the Finder **cites prior knowledge** instead of starting cold ([`services/xtrace.py`](backend/services/xtrace.py)).
- **Write (after verification):** the confirmed finding + fix + verification is ingested as a conversation turn; XTrace extracts a **fact** (the vulnerability), an **artifact** (the patch), and an **episode** (the session), and maintains **supersede/revision chains**.
- **Reconciliation:** every finding is classified **new / recurrence / regression**; on a *regression* the prior belief is **superseded (versioned)** rather than duplicated — using XTrace's contradiction‑reconciliation, not plain RAG.
- **Unlocks:** institutional memory — the second time a class of bug appears, SnapFix already knows about it and flags the regression.

### Supporting tools
- **Daytona** — runs the candidate fix in an **isolated sandbox** for an objective pass/fail signal.
- **Bandit** — an independent static security scan that **cross‑validates** the agents' findings (e.g. independently confirms `CWE‑89` / `B608`). Two independent signals, not one subjective claim.
- **Slack** — the **human interface**: triggers runs, streams progress, and hosts all three approval gates as interactive cards.
- **GitHub** — repository cloning (a CI‑failure webhook entry point is scaffolded for future use).

---

## How it works — the pipeline

```
Slack message (text / image / audio)
        │
        ▼
1. Input Parser      multimodal → StructuredContext        (Butterbase gateway)
2. Repo Scan         autonomously locate + clone the repo  (git)
3. XTrace Search     recall prior memory for this repo      (XTrace)
4. Bandit Scan       independent static security scan       (Bandit)
5. Chain of Debate   Finder → Challenger → Reviser          (RocketRide)
        │                → confirmed finding + reconciliation
   ── GATE 1 (Slack): approve before generating a fix ──
6. Fix Generator     minimal, cited fix (OWASP/CWE)         (Butterbase gateway)
   ── GATE 2 (Slack): review the diff ──
7. Daytona Verify    run the fix in a sandbox               (Daytona)
   ── GATE 3 (Slack): approve to record ──
8. XTrace Write      fact + artifact + episode              (XTrace)
9. Report            plain‑English PDF → Storage            (Butterbase)
```

Every step is streamed live to the web dashboard (pipeline rail, agent log, gate indicators, XTrace prior‑knowledge panel, before/after diff, Daytona output, report link), and key milestones are echoed back into the Slack thread.

---

## Architecture & tech stack

| Layer | Tech |
|---|---|
| Backend | FastAPI (Python 3.13), Server‑Sent Events, async run manager |
| Reasoning | RocketRide `.pipe` + `RocketRideClient` (app‑side fallback) |
| AI | Butterbase AI Gateway (`gpt‑4o`), Bandit, Daytona |
| Memory | XTrace Memory REST API |
| Frontend | React 19 + Vite + TypeScript + Zustand (Mint‑green theme) |
| Human interface | Slack (Bolt) |
| Hosting | Frontend on **Butterbase**; backend local + ngrok tunnel |

### Repository layout
```
snapfix/
├── backend/
│   ├── main.py                  # FastAPI: /analyze (SSE), /runs/{id}/stream, /gate, /webhook/slack
│   ├── pipelines/snapfix.pipe   # the real 24‑component RocketRide pipeline
│   ├── agents/                  # input_parser, repo_fetcher, cod_agent, fix_generator, verifier, orchestrator
│   ├── services/                # llm(gateway), butterbase, xtrace, bandit_scanner, daytona, report_generator, slack_bot, runs, gates, rocketride_runner
│   └── models/schemas.py
└── frontend/                    # React dashboard (live mirror)
```

---

## Running it

**Backend** (`backend/.env` holds the sponsor credentials):
```bash
cd backend && source venv/bin/activate
uvicorn main:app --port 8000
```
**Frontend (local dev):**
```bash
cd frontend && npm run dev          # http://localhost:5173
```
**Key env vars:** `BUTTERBASE_KEY` + `BUTTERBASE_APP_ID` (gateway + DB), `XTRACE_API_KEY` + `XTRACE_ORG_ID` (memory), `ROCKETRIDE_URI` + `ROCKETRIDE_APIKEY` (engine; optional — app‑side fallback otherwise), `SLACK_BOT_TOKEN` + `SLACK_SIGNING_SECRET`, `DAYTONA_API_KEY`. `GATE_AUTO_APPROVE=1` makes gates auto‑advance for a hands‑free web demo; leave unset to require real Slack approvals.

---

## Status & honest notes
- **Hosted:** the **frontend** is live on Butterbase (`snapfix.butterbase.dev`). The **FastAPI backend** runs locally and is exposed via an **ngrok** tunnel (Butterbase hosts static frontends + serverless functions, not an arbitrary Python/SSE server). Keep the backend + ngrok running during a demo; a reserved ngrok domain (or a Python host) makes it permanent.
- **RocketRide engine:** the `.pipe` runs against the self‑hosted engine when its key is set; otherwise the identical debate runs app‑side through the Butterbase gateway.
- **XTrace extraction is asynchronous** — a written memory appears in search a short time after the run completes.
- **Slack** requires the app's Event Subscriptions + Interactivity to point at the backend's public `/webhook/slack` URL, and the bot to be invited to the channel.
