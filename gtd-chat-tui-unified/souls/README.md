# Multiple souls (personas)

Each `.md` file here is a **persona** (soul): identity, tone, and values for the LLM.  
**Memory is shared** across all souls: one `bot_memories.toml` at the project root.

- **Default persona:** `SOUL.md` at the project root (soul name `default`).
- **Extra personas:** `souls/<name>.md` (e.g. `souls/hank.md` → use with `advice @hank <question>`).
- **Ponder soul:** `souls/ponder.md` is used automatically by the idle-time ponder loop—a creative, associative voice for background reflection. Not user-selectable via `@ponder`.

In chat: `advice <question>` uses the default soul; `advice @hank <question>` uses `souls/hank.md`.  
Type **souls** in the TUI to list available persona names.

Personas migrated from the wizard (gtd_persona_helper) include: hank, david, cal, james, marie, warren, sherlock, picard, louiza, goggins, questmaster, and many more. The TUI + chat API + ponder loop replaces the separate advice worker.
