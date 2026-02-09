# GTD System Glossary

Shared shorthand and terms used across the system (TUI, chat, ponder, API, runbooks, skills, and agents). Use these consistently in prompts, skills, and docs.

**Source of truth:** `glossary.toml` (project root). The system and the user can update it.

**TUI commands (add/remove as your life evolves):**
- **glossary** — List all terms (grouped by category).
- **glossary add \<term\> | \<definition\> [| category]** — Add or update an entry. Category defaults to `personal` if omitted.
- **glossary remove \<term\>** — Remove an entry (case-insensitive).
- **brag** / **wins** — List recent wins (insights surfaced, memories saved)—the system’s record of what it has instilled or helped with, for the human to see.

Categories in the default glossary: `core_flows`, `conversational_logging`, `chat_and_ponder`, `system_and_api`. User-added entries typically use `personal`.

---

## Reading the glossary in code

- **Python:** `service.glossary.load_glossary()` returns `[{"term", "category", "definition"}, ...]`. `glossary.glossary_as_text(max_chars)` returns plain text for prompt injection.
- **TOML:** Edit `glossary.toml` directly; each entry is `[[entry]]` with `term`, `category`, `definition`.

---

## When to use this glossary

- **Writing or editing** system prompts, souls, or GTD skills: use these terms so the model and agents stay aligned.
- **Implementing** chat, advice, capture, or daily-log flows: use "probe then log," "context," "log entry" as above.
- **Adding terms:** Use **glossary add** in the TUI (or append to `glossary.toml`) as new shorthand enters your workflow.

For conversational logging details, see `CONVERSATIONAL_LOGGING_AND_CAPTURE.md` and `mcp/skills/conversational-logging/SKILL.md` (in gtd-organization-system).
