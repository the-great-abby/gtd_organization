# GTD Chat/TUI Unified Plan

This directory holds the **plan and design** for building GTD processes **into** the chat and TUI interfaces — so capture, review, process inbox, and "what should I do now?" are native actions in the same app, not separate bash wizards you launch.

## Purpose

Export these plans so that:

- A **new directory** (or repo) can pick up and run with the idea.
- Implementation can happen without re-deriving the architecture or context.
- The vision (GTD as built-in, not launched) is clearly documented.

## Contents

| File | Description |
|------|-------------|
| **README.md** | This file — overview and how to use the plan. |
| **PLAN.md** | Full plan: vision, problem, architecture, phases, API sketch, current state. |
| **PHASES.md** | Phased implementation checklist. |
| **CONTEXT.md** | Why this plan exists; what we tried; one-line summary. |
| **EXPORT_AND_START.md** | How to export existing work vs start in a new repo; Option A (export) vs Option B (point at dotfiles). |

## How to Pick This Up

1. **Read EXPORT_AND_START.md** to decide: export existing work into the new repo (Option A) or build only the new layer and point at dotfiles (Option B).
2. **Read PLAN.md** for vision, architecture, and concrete next steps.
3. **Copy this directory** (or its contents) into your working repo/folder.
4. **Start with Phase 1** in the plan: define a minimal GTD service and wire Capture + What now in the TUI.
5. **Extend** to chat tools and more flows (process inbox, review) as in PLAN.md.

## One-Sentence Vision

**GTD processes (capture, review, process, what now) are first-class in the chat and TUI; a single backend is called by both; no "launch wizard" or terminal input required.**

## Does it connect to the old infrastructure?

**Yes.** The plan reuses the existing GTD infrastructure. The new GTD service is an **adapter** that calls the same scripts (`gtd-capture`, `gtd-now`, `gtd-review`, etc.), config (`GTD_BASE_DIR`, `.gtd_config`), and file layout (inbox, tasks, projects). It does not replace them from scratch. See PLAN.md §3.0 for details.

## Where This Lives in the Repo

- Plan lives under: `projects/gtd-chat-tui-unified/`
- Current GTD code: `bin/` (gtd-wizard-tui.py, gtd-common.sh, gtd-capture, gtd-now, etc.)
- Chat: `bin/claude-ask-tui`, life_os persona; MCP under `mcp/`

## Setup & Run (this repo)

This repo implements the new layer and **points at** `gtd-organization-system` (no export).

1. **Prerequisites**
   - Python 3.10+
   - **gtd-organization-system** at `../gtd-organization-system` (sibling of this repo), or set `GTD_ORGANIZATION_SYSTEM_REPO` to its path.

2. **Setup and run (Makefile)**
   ```bash
   cd gtd-chat-tui-unified
   make          # list targets
   make setup    # create .venv and install deps
   make run      # run the TUI (or: make tui)
   ```
   - **Capture**: Type in the input and press **Capture** (or Enter).
   - **What now**: Shown below; press **r** to refresh.
   - **Other**: `make test` = sanity check (config + what_now); `make test-unit` = run all unit tests (service layer); `make clean` = remove venv/cache.

3. **Optional**: Copy `.env.example` to `.env` and set `GTD_ORGANIZATION_SYSTEM_REPO` if your GTD repo is elsewhere.

4. **GTD API (default)**  
   The TUI uses the GTD API by default (http://127.0.0.1:8765). Start the API in **gtd-organization-system**: `make api-setup` then `make api`. Then `make run` — the TUI will call the API for capture, what now, inbox, runbooks, etc.  
   To use bin script wrappers instead, set `GTD_API_URL=` (empty) in `.env`.

5. **Docker**  
   - **Chat in Docker, GUI on host (recommended on Mac):** Run only the chat API in Docker; TUI (or another GUI) runs natively.  
     ```bash
     make docker-chat   # terminal 1
     export CHAT_API_URL=http://127.0.0.1:5050 && make run   # terminal 2
     ```
   - **Full TUI in Docker:**  
     ```bash
     export GTD_REPO_PATH=/path/to/gtd-organization-system
     make docker-run
     ```  
   **On Mac, "connection refused"** to the GTD API when running full TUI in Docker: see **DOCKER.md**. Prefer chat-in-Docker + TUI on host above.

6. **Commands vs chat**  
   - **Recognized commands** (e.g. `capture …`, `what now`, `dashboard`, `inbox`, `advice …`) are executed **directly** by the TUI (via the GTD service/API or Ollama). You get an immediate result.  
   - **Anything else** is sent to the chat API (or Ollama) as a **single prompt**. You see "Asking chat… (waiting for response)" (or "Asking Ollama…") until the model replies; the model may use GTD tools (e.g. capture) or just answer. The chat API does not parse or execute commands itself — it always runs completion; tool use is up to the model.

## Status

- **Plan**: Written and exported here.
- **Phase 1**: GTD service (`service/gtd_service.py`) + TUI Capture and What now in this repo; backend is `gtd-organization-system`.
