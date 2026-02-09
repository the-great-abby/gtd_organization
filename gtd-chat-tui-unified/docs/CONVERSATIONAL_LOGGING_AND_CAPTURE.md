# Conversational Logging, Probe-for-Info, and Capture During Chat

This doc answers: (1) probing for information until we have a good log entry, (2) updating vs appending log entries, (3) whether chat can become log entries and tasks/projects, and (4) whether we have the tools/skills we need.

**Shared terms:** See [GLOSSARY.md](GLOSSARY.md) for system-wide shorthand (capture, inbox, daily log, probe, conversational logging, log→tasks, etc.).

---

## 1. Probing for information until we have a decent log entry

**Yes, this exists.** The system already injects the **Conversational Logging** skill when the user sends a **brief message** (≤150 chars or ≤25 words) that is **not** an explicit GTD command (e.g. not "what now" or "capture buy milk").

- **Where:** `gtd-organization-system/mcp/skills/conversational-logging/SKILL.md` describes curiosity-based follow-ups (e.g. "What stood out about that?", "What would make this worth remembering later?").
- **Injection:** In `gtd-chat-tui-unified/service/ollama.py`, `_get_injected_skill_blocks()` adds that skill when `is_brief and not is_explicit_gtd`. The model is told to follow up with probing questions, then use `add_daily_log_entry` once there’s enough for a meaningful entry.

**Possible improvements:**

- Make the “probe then log” flow more explicit in the system prompt (e.g. “After 1–2 rounds of curious follow-ups, if you have enough for a useful log entry, offer to add it and call `add_daily_log_entry`.”).
- Optionally add a TUI “Log entry” mode that always injects conversational-logging and sets the expectation that the goal is one good log entry (with probing if needed).

---

## 2. Updating existing log entries vs appending

**Today: append only.** Every path (GTD API, web backend, gtd_service, ollama_tools) only **appends** a new timestamped line to the daily log file. There is no API or tool to **edit** or **replace** an existing log entry.

- **GTD API:** `POST /daily_log` with `{"entry": "...", "date": "today"}` → appends one line (e.g. `HH:MM - entry text`).
- **Files:** `DAILY_LOGS_DIR/YYYY-MM-DD.md` is written with `open(..., "a")`; no PATCH or “replace line N”.

**What would make sense:**

- **Keep append-only as default:** Simple, audit-friendly, and matches “log as stream of events.”
- **Optional “correction” pattern:** If you need to “fix” something, append a follow-up line (e.g. “(Correction: …)” or “(Update: …)”) instead of editing the old line. No backend change required.
- **Future “update entry” feature (optional):** If you want true edits, you’d add something like:
  - An API that returns today’s log as structured entries (e.g. with line/block ids or timestamps), and
  - A PATCH or PUT that replaces a specific entry (by index or id).
  That would be a new feature in the GTD API and in the TUI tools.

Recommendation: **stay append-only for now**; use the “append a correction” pattern when needed. Revisit an “update entry” API only if you find you need it often.

---

## 3. Chat vs log entry — and capturing as tasks/projects during conversation

**Yes, the system is set up so that conversation can flow into log and then into tasks/projects.**

- **Chat → log:** The model has `add_daily_log_entry(entry)`. During a conversation it can add what you discussed to today’s log (e.g. after probing or after you say “add that to my log”).
- **Log → tasks/projects:** The model has `suggest_tasks_from_daily_log(date="today", mode="review"|"create_high_confidence")`. So it can:
  - **review:** get suggestions only, or  
  - **create_high_confidence:** create tasks (and the backend can attach projects) from high-confidence suggestions.

So: **we are doing capture (log + tasks/projects) during conversation**, as long as the model actually uses these tools. It already has permission and instructions to use them when the user asks to log, to process the log, or to turn the log into tasks.

**What would make it more reliable:**

- In the system prompt (or in the gtd-api / conversational-logging skill), add one line like: “After a substantive exchange that includes accomplishments, plans, or action items, you may offer to (1) add a short summary to today’s log and (2) optionally run `suggest_tasks_from_daily_log(mode='review')` and report back, or `create_high_confidence` if the user agrees.”
- That keeps “sometimes I just want to chat” intact (no obligation to log every message) while making “this conversation could become a log entry and tasks” an explicit, offered option.

---

## 4. Do we have access to all the tools and skills we need?

**Yes, for the goals above.** Summary:

| Goal | Tool / skill | Where |
|------|----------------|-------|
| Add to daily log | `add_daily_log_entry(entry)` | `ollama_tools.py` → gtd_service → GTD API |
| Read today’s log | `daily_log(date="today")` | same |
| Get GTD context (what now, dashboard, inbox, log) | `get_gtd_context(max_chars)` | same |
| Turn log → task suggestions / create tasks | `suggest_tasks_from_daily_log(date, mode)` | same → GTD API `POST /daily_log/process` |
| Quick capture to inbox | `capture(description)` | same |
| Save learned facts for future sessions | `save_memory(...)` | same → `bot_memories.toml` |
| Probe when user is brief | **Conversational Logging** skill | Injected by `ollama.py` when message is brief and not explicit GTD |
| GTD tool usage instructions | **gtd-api** skill | Injected when message looks GTD-related |
| Daily log advice | Today’s log pre-injected | When user asks for advice/review on their log |

**Gaps (optional):**

- **Update existing log entry:** No tool or API today; see section 2 (append-only + optional future API).
- **Stronger “offer to log + suggest tasks”:** No missing tool; only a small prompt/skill tweak so the model offers that flow more consistently after substantive chat.

---

## Summary

| Question | Answer |
|----------|--------|
| Probe for information until we have a decent log entry? | **Yes.** Conversational Logging skill is injected for brief, non-command messages; model is guided to ask follow-ups then call `add_daily_log_entry`. Optional: make “probe then log” and/or a “Log entry” mode more explicit. |
| Update existing log entries or only append? | **Only append** today. Append-only is intentional. Use “append a correction” if needed; add an update-entry API only if you find you need it. |
| Does chat become log entries and tasks/projects? | **Yes.** Model can use `add_daily_log_entry` and `suggest_tasks_from_daily_log` during/after conversation. Optional: one prompt line to “offer to log + suggest tasks” after substantive exchanges. |
| Do we have the tools/skills? | **Yes.** All of the above use existing tools and injected skills. No new tools required for probe→log or log→tasks; only optional prompt/skill tweaks. |
