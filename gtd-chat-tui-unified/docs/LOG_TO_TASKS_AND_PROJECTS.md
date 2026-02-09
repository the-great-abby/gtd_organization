# Processing Logs to Generate Tasks and Projects

**Summary:** The right source for task/project generation is the **daily log** (your entries), not the ponder log. You can run it **on-demand** (chat/TUI or API) or **optionally during ponder** when the ponder soul has looked at the log and calls the tool.

**Implemented:**
- **AI extraction** for daily log → task suggestions (same prompt as MCP `suggest_tasks_from_text`).
- **On-demand:** GTD API `POST /daily_log/process` with `{ "date": "today", "mode": "review" | "create_high_confidence" }`. TUI tool `suggest_tasks_from_daily_log(date, mode)` for chat and ponder.
- **Ponder:** The ponder soul may call `suggest_tasks_from_daily_log` when it has looked at the log and thinks there may be actionable items (optional, not every cycle).

---

## Two kinds of “logs”

| Log | What it is | Good for task/project generation? |
|-----|------------|-----------------------------------|
| **Daily log** | Your entries (e.g. `Documents/daily_logs/YYYY-MM-DD.md`). Fetched via `daily_log("today")` / `get_gtd_context`. | **Yes.** This is the source of “I said I’d do X” and “follow up on Y”. |
| **Ponder log** (`ponder_log.toml`) | The AI’s reflection output (timestamp + text). | **No.** It’s meta-commentary. Use it for insights/prompts, not as the main source for tasks. |

So “process the logs” = process the **daily log** to extract actionable items and create tasks (and optionally projects).

---

## What exists today

### Backend (gtd-organization-system)

- **`process_daily_log_safe`** (in `mcp/enhanced_gtd_tools.py`):  
  - Runs over daily log content and creates tasks with duplicate prevention and locking.  
  - **Extraction is keyword-based only** (e.g. “need to”, “should”, “follow up”, “call”, “email”).  
  - So it **misses** indirect or nuanced action items (e.g. “the pipeline from log to task feels like a bridge with a plank missing” won’t become a task).

- **`suggest_tasks_from_text`** (MCP / tool registry):  
  - **AI-based**: sends text (e.g. log content) to a model and gets back structured task suggestions (with confidence, project, context).  
  - Used by the **Log-to-Tasks** skill as a **manual** workflow: read log → suggest → review → create.

- **Log-to-Tasks skill** (`mcp/skills/log-to-tasks/`):  
  - Describes how to use `read_daily_log` + `suggest_tasks_from_text` + review + create.  
  - No automatic run; it’s a workflow for you or an agent to follow.

- **Safe Auto Task Creation runbook**:  
  - Uses `process_daily_log_safe` (keyword extraction only).

### TUI / Ponder (gtd-chat-tui-unified)

- Ponder gets a **short GTD snapshot** in the prompt: “Today’s log: N entries”, inbox count, dashboard. It does **not** get full daily log text in the prompt (to keep size down).
- Ponder **has tools**: `get_gtd_context`, `daily_log`, `capture`, etc. So it *can* read today’s log via `daily_log("today")` or `get_gtd_context()`.
- Ponder **does not** have a tool to “suggest tasks from text” or “process daily log for tasks”. So it can reflect on the “log → task pipeline” but cannot run that pipeline itself.

---

## Do we need to do it during pondering?

**No.** You have three main options:

1. **On a schedule**  
   - e.g. “Every evening” run AI-based extraction on today’s daily log and create tasks (or suggestions for review).  
   - Can be a cron job or a scheduled call to an API that wraps `suggest_tasks_from_text` + create-from-high-confidence.

2. **On-demand**  
   - Command in the TUI (“Process today’s log for tasks”) or an API endpoint that:  
     - Reads today’s daily log,  
     - Calls AI extraction (e.g. `suggest_tasks_from_text`),  
     - Creates tasks (and optionally projects) from high-confidence suggestions, with duplicate prevention.

3. **During ponder (optional)**  
   - Give the ponder soul a **new tool** (e.g. `suggest_tasks_from_daily_log` or `process_daily_log_for_tasks`).  
   - When it thinks there might be actionable items in today’s log, it can call that tool; the tool would use the backend’s AI extraction and either return suggestions or create tasks in “review” mode.  
   - Pros: uses idle time; aligns with ponder’s focus on “log → task → project”.  
   - Cons: ponder is mainly for reflection; adding task creation can blur that and add cost. So this is optional and can be “suggest only” or gated (e.g. only if log has grown since last run).

Recommendation: **implement (1) or (2) first** so that log → tasks/projects works well and predictably; **then** consider (3) as an optional use of idle ponder time.

---

## What would make log → tasks/projects work well

1. **Use AI for extraction**  
   - Replace or augment the keyword-only `_extract_actionable_items` with an AI step: e.g. send daily log content to `suggest_tasks_from_text` (or a dedicated “extract actions from log” prompt), then create tasks from high-confidence suggestions.  
   - Keep duplicate prevention and locking from `process_daily_log_safe`.

2. **When to run**  
   - Evening batch, and/or on-demand (TUI command or API), and/or (optionally) from ponder when it chooses to call the new tool.

3. **Projects**  
   - The same suggestion payload can include `suggested_project`. Existing logic (e.g. in `gtd_smart_suggestions`) can create or attach projects when creating tasks.

4. **Expose to the TUI**  
   - If you want “Process today’s log” from the chat/TUI, add an API in gtd-organization-system (e.g. `POST /daily_log/process` or reuse an existing endpoint) that:  
     - Reads today’s log,  
     - Runs AI extraction + create-from-suggestions,  
     - Returns counts and maybe the list of created tasks.  
   - Then the TUI (or a GTD tool) can call that API; optionally, the ponder soul can call it via a new tool that wraps this API.

---

## Optional: tool for ponder

If you want ponder to *optionally* help turn log into tasks:

- **New tool** in `gtd-chat-tui-unified` (e.g. in `ollama_tools.py`):  
  `suggest_tasks_from_daily_log(date="today", mode="review"|"create_high_confidence")`  
  - Implementation: call gtd-organization-system (API or script) that runs `suggest_tasks_from_text` on the daily log content, then either returns suggestions only (`mode="review"`) or creates tasks for high-confidence suggestions (`mode="create_high_confidence"`).
- **Ponder soul** already has “log → task → project” in its remit; the prompt could say it *may* call this tool when it notices the log has substantive content and might contain action items, without requiring it every cycle.

This way, processing logs for tasks and projects does **not** depend on pondering, but pondering *can* contribute when you want it to.
