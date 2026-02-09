# GTD Runbooks & Processes – What Exists and How to Trigger Them

Yes. You have **runbooks** and **processes** you can trigger from the terminal, TUI, and chat.

---

## Processes (direct triggers)

### Morning / evening check-in

- **What**: Guided morning or evening check-in (priorities, reflection, habits, daily log).
- **How to trigger**:
  - **CLI**: `gtd-checkin`, `gtd-checkin morning`, `gtd-checkin evening`
  - **TUI**: Command bar → type **checkin** (or use quick action “Morning/Evening Check-In”)
  - **Wizard menu**: 19) Morning/Evening Check-In
- **Also**: `gtd-review` (daily) uses `gtd-checkin` under the hood.

---

## Runbooks (step-by-step procedures)

Runbooks live in **`mcp/runbooks/`** and **`mcp/skills/`**. Many are interactive (ask questions, wait for your answers).

### In `mcp/runbooks/`

| Runbook | Description |
|--------|-------------|
| **log-capture-runbook** | Guided log capture: good/bad examples, topical leading questions based on recent entries (wizard-style). |
| **daily-log-review-runbook** | Review daily log with structured steps (load, analyze, cross-reference GTD, suggest actions). |
| **interactive-morning-review-runbook** | Interactive morning check-in: asks questions, waits for your answers, helps plan the day. |
| **interactive-daily-log-review-runbook** | Interactive daily log review with back-and-forth. |
| **daily-log-update-runbook** | Update daily log in a structured way. |
| **weekly-review-runbook** | Weekly review procedure. |
| **monthly-review-runbook** | Monthly review procedure. |

### In `mcp/skills/` (runbook-style skills)

Examples you can run with **`gtd-runbook`**:

- **interactive-morning-review-runbook** – same as above if present in skills
- **interactive-energy-audit** – energy audit
- **interactive-goal-setting-session** – goal-setting
- **interactive-project-planning** – project planning
- **interactive-context-review** – context review
- **weekly-review**, **monthly-review**, **daily-review**
- Plus many more (see `gtd-runbook list`).

### How to trigger runbooks

1. **CLI – list and run**
   - `gtd-runbook` or `gtd-runbook list` – list runbooks
   - `gtd-runbook <runbook-name>` – run one (e.g. `gtd-runbook interactive-morning-review-runbook`)
   - `gtd-runbook search <keyword>` – search by keyword
   - `gtd-runbook info <runbook-name>` – show details

2. **Chat (Life OS)**
   - `gtd chat`
   - Then say e.g.:
     - “Use the runbook to review my daily log”
     - “Follow the morning review runbook”
     - “Follow the daily log review runbook”
   - The AI uses MCP tools to load and follow the runbook step-by-step.

3. **Resume a runbook session**
   - `gtd-runbook-resume` – list or resume saved sessions
   - `gtd-runbook-resume resume <session_id>`

---

## Quick reference

| Want to… | Command / action |
|----------|-------------------|
| Morning or evening check-in | `gtd-checkin` or `gtd-checkin morning` / `gtd-checkin evening` or TUI: **checkin** |
| List runbooks | `gtd-runbook` or `gtd-runbook list` |
| Run a specific runbook | `gtd-runbook <name>` (e.g. `gtd-runbook interactive-morning-review-runbook`) |
| Use a runbook via chat | `gtd chat` → “Follow the [name] runbook” / “Use the runbook to review my daily log” |
| Daily review | `gtd-review` or `gtd-checkin` (or TUI **review** / **checkin**) |

Full runbook format and conventions: **`docs/RUNBOOKS_GUIDE.md`**.
