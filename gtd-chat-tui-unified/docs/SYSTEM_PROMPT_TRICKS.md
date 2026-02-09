# System Prompt Tricks for the GTD Chat

You're already doing a lot right: soul first, memories next, a short tool-reminder block, and **contextual injection in the user message** (gtd-api, conversational-logging, today's log) so the system prompt stays lean. Here are tricks to consider.

---

## 1. **Put the most important rule last (recency)**

Models often weight the end of the system prompt more. Your tool paragraph is already last. You can add one closing line that encodes the top priority, e.g.:

- *"Use the right tool for the request; don't list tools. Prefer one clear action and a short reply."*
- Or: *"When unsure, call get_gtd_context first, then respond."*

That way "be concise and use tools" is the last thing in system before the conversation.

---

## 2. **Keep the tool block to a single, scannable paragraph**

You already do: one short paragraph listing tool names + when to use + get_gtd_context + save_memory + ponder. Avoid expanding it into long bullet lists in system; keep detailed docs in the **injected skills** (gtd-api, conversational-logging) so they only load when relevant. Your current split (system = reminder, user injection = full reference) is the right trick.

---

## 3. **Cap soul + memories so they don't dominate**

If a soul file or `bot_memories.toml` gets huge, system prompt blows up and tool instructions get less weight. Simple trick: enforce a soft cap per section (e.g. soul 600 tokens, memories 400) and truncate with "... (truncated)" so the model still sees the end of each block. You already cap memories; consider a similar cap for soul content (e.g. first N chars + "…" if over limit).

---

## 4. **Use negative instructions sparingly and at the end**

You have "What I'm not" in SOUL.md — good. One more in the **tool block** can help: e.g. *"Do not list available tools; use the one that fits and say what you did in plain language."* Keeps the model from echoing the tool list and pushes it to act.

---

## 5. **Order tool names by frequency**

In the system tool sentence, list tools in order of how often they should be used: e.g. get_gtd_context first (need state), then add_daily_log_entry / capture, then suggest_tasks_from_daily_log, etc. Doesn't change semantics much but can nudge the model toward the right tool first.

---

## 6. **Clear delimiter before the user message**

You already use `---` and `[User]` for injected blocks. One more trick: after the last injected block, add a single line like *"[End of context. User message below.]"* so the model has a clear boundary between "context for this turn" and "what the user said." Reduces bleed between injected log/skill text and the actual query.

---

## 7. **Don't duplicate soul content in the tool block**

Your SOUL already says "use GTD tools when they help," "save_memory when something's worth remembering," "brevity as a signal." The system tool block can stay minimal (tool names + get_gtd_context + save_memory + ponder) and avoid repeating soul narrative. Shorter system = more room for conversation and injected context.

---

## 8. **Optional: one-line "offer to log + suggest tasks"**

If you want the model to offer turning a conversation into a log entry and/or task suggestions, add a single line at the **end** of the tool block:

- *"After a substantive exchange (accomplishments, plans, action items), you may offer to add a short summary to today's log and/or run suggest_tasks_from_daily_log(mode='review'); only create tasks if the user agrees."*

That keeps "sometimes I just want to chat" intact while making the offer explicit.

---

## 9. **Controller vs direct Ollama: tools**

When using Ollama Controller, `submit_to_controller` currently passes `tools=None`. If the controller is supposed to support tool calls, the request may need to include the same `GTD_TOOLS` schema as the direct `ollama.chat(..., tools=ollama_tools.GTD_TOOLS)` path. Worth confirming so behavior is consistent.

---

## Summary

| Trick | What you're already doing | Optional tweak |
|-------|---------------------------|----------------|
| Recency | Tool block last in system | Add one closing line (e.g. "Use the right tool; don't list them") |
| Lean system | No preloaded GTD context; inject on demand | Keep it; consider soul/memory caps |
| Negative instruction | "What I'm not" in soul | One line in tool block: don't list tools |
| Delimiter | `---` and `[User]` | Optional: "[End of context. User message below.]" |
| Order | Tool names in one paragraph | Order by frequency (get_gtd_context first, etc.) |
| Offer log+tasks | — | One line at end of tool block (offer after substantive exchange) |

Your current design (soul → memories → short tool reminder, with heavy lifting in user-message injection) is already in good shape; these are small refinements you can try one at a time and keep what works.
