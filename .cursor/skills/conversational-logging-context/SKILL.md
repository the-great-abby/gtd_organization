---
name: conversational-logging-context
description: Use conversational logging and the shared glossary to get enough context when the user's situation is vague or brief. Use when implementing or debugging chat, advice, capture, daily log, probe-for-info, or prompt/skill flows.
---

# Conversational Logging & Context

When the user (or the system) has too little context to act well—brief messages, vague situations, or minimal log entries—use **conversational logging**: probe with curiosity, then log or suggest tasks once you have enough.

## Shared vocabulary

The **glossary** is the source of truth for shared shorthand. The system and the user can update it.

- **Canonical store:** `gtd-chat-tui-unified/glossary.toml` (TOML: `[[entry]]` with `term`, `category`, `definition`).
- **TUI commands:** `glossary` (list), `glossary add <term> | <definition> [| category]`, `glossary remove <term>`. User-added entries use category `personal` by default.
- **In code:** `service.glossary.load_glossary()`, `glossary_add()`, `glossary_remove()`, `glossary_as_text(max_chars)` for prompt injection.
- **Doc:** `gtd-chat-tui-unified/docs/GLOSSARY.md` describes usage and commands.

When editing system prompts, souls, or GTD skills, prefer glossary terms. When adding features (e.g. "offer to log after chat"), use "probe then log" and "log → tasks" as in the glossary. When the user adds life-specific shorthand, they can add it via **glossary add** so the system stays aligned.

## When to apply this skill

- User asks to improve or implement "conversational logging," "probe for context," or "get more context before logging."
- Implementing or debugging: chat flow, advice flow, capture, daily log, or how the model responds to brief messages.
- Adding or changing prompts/skills that affect when the model probes, logs, or suggests tasks.

## How the system already does it

1. **Brief, non-command messages** (≤150 chars, not e.g. "what now" or "capture X"): **Conversational Logging** GTD skill is injected (`gtd-organization-system/mcp/skills/conversational-logging/SKILL.md`). The model is guided to ask 1–2 curious follow-ups, then use `add_daily_log_entry` when there’s enough for a useful log entry.

2. **Injection** happens in `gtd-chat-tui-unified/service/ollama.py` via `_get_injected_skill_blocks()` when `is_brief and not is_explicit_gtd`.

3. **Tools available:** `add_daily_log_entry`, `daily_log`, `get_gtd_context`, `suggest_tasks_from_daily_log` (review or create_high_confidence), `capture`, `save_memory`.

## What to do when implementing

- **Probe then log:** After 1–2 rounds of follow-ups, if there’s enough for a useful log entry, offer to add it and call `add_daily_log_entry`. Optionally offer `suggest_tasks_from_daily_log(mode='review')` or `create_high_confidence` if the user agrees.
- **Brevity as a signal:** Don’t treat a one-line user message as "nothing to say." Use curiosity, not forms or long question lists.
- **Consistent terms:** In any new or edited prompt/skill, use the glossary (e.g. "log entry," "context," "probe then log") so the model and other parts of the system stay aligned.

## References

- **Glossary (TOML):** `gtd-chat-tui-unified/glossary.toml` — edit or use TUI: `glossary`, `glossary add`, `glossary remove`
- **Glossary doc:** `gtd-chat-tui-unified/docs/GLOSSARY.md`
- **Doc (probe, append, log→tasks, tools):** `gtd-chat-tui-unified/docs/CONVERSATIONAL_LOGGING_AND_CAPTURE.md`
- **GTD skill (model-facing):** `gtd-organization-system/mcp/skills/conversational-logging/SKILL.md`
- **Injection logic:** `gtd-chat-tui-unified/service/ollama.py` — `_get_injected_skill_blocks()`, brief-message detection
- **Glossary service:** `gtd-chat-tui-unified/service/glossary.py` — load_glossary, add_entry, remove_entry, glossary_as_text
