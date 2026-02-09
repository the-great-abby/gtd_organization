"""
GTD tools for Ollama: callable by the model. Each uses gtd_service (API or scripts).
Google-style docstrings are used by the Ollama client to build the tool schema.
Includes save_memory so the bot can persist things it learns for future sessions.
Tool docs are kept out of the system prompt; the gtd-api skill is injected when needed.
"""

from datetime import datetime, timezone
from pathlib import Path


def _trunc(s: str, max_len: int, suffix: str = "…") -> str:
    s = (s or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - len(suffix)].rstrip() + suffix


def capture(description: str) -> str:
    """Add an item to the GTD inbox (quick capture).

    Args:
        description: The thing to capture (task, idea, note).

    Returns:
        str: Result message: path if saved, or error.
    """
    from . import gtd_service
    r = gtd_service.capture(description)
    if r.get("ok"):
        path = r.get("path") or "saved"
        return f"Captured to inbox: {path}"
    return f"Error: {r.get('error', 'unknown')}"


def what_now() -> str:
    """Get what the user should do next (recommended next action from GTD).

    Returns:
        str: The "what now" recommendation text.
    """
    from . import gtd_service
    r = gtd_service.what_now()
    if isinstance(r, dict) and r.get("ok"):
        return r.get("text", "") or "(nothing suggested)"
    err = r.get("error", "failed") if isinstance(r, dict) else "failed"
    return f"Error: {err}"


def dashboard() -> str:
    """Get the GTD dashboard summary (overview of tasks, projects, inbox).

    Returns:
        str: Dashboard text.
    """
    from . import gtd_service
    r = gtd_service.dashboard()
    if r.get("ok"):
        return r.get("text", "") or "(empty)"
    return f"Error: {r.get('error', 'unknown')}"


def inbox() -> str:
    """List items in the GTD inbox (uncaptured/unsorted items).

    Returns:
        str: Inbox listing (count and item names).
    """
    from . import gtd_service
    r = gtd_service.list_inbox()
    return r.get("text", r.get("error", "(unavailable)")) or "(empty)"


def daily_log(date: str = "today") -> str:
    """Get the daily log for a date (what was logged that day).

    Args:
        date: Either "today" or a date like "2025-01-30".

    Returns:
        str: The daily log content.
    """
    from . import gtd_service
    r = gtd_service.daily_log(date=date)
    if r.get("ok"):
        return r.get("text", "") or "(no entries)"
    return f"Error: {r.get('error', 'unknown')}"


def add_daily_log_entry(entry: str) -> str:
    """Add a line to today's daily log (timestamped entry).

    Use when the user asks to log something, add a note to today's log, or record
    what they did. Not for the inbox—use capture for that.

    Args:
        entry: The text to append to today's log (e.g. "Meeting with team at 3pm").

    Returns:
        str: Confirmation or error (e.g. if the GTD API does not support adding to log yet).
    """
    from . import gtd_service
    r = gtd_service.add_daily_log_entry(entry)
    if r.get("ok"):
        return "Added to today's log."
    return f"Error: {r.get('error', 'unknown')}"


def suggest_tasks_from_daily_log(date: str = "today", mode: str = "review") -> str:
    """Process the daily log with AI to suggest or create tasks.

    Use when the user wants to turn log entries into tasks, or when you (e.g. during
    ponder) have looked at the log and think there may be actionable items.
    review: return suggestions only. create_high_confidence: create tasks for
    high-confidence suggestions.

    Args:
        date: Which day's log (e.g. "today" or "2026-02-07").
        mode: "review" (suggestions only) or "create_high_confidence" (create tasks).

    Returns:
        str: Summary of suggestions and any tasks created.
    """
    from . import gtd_service
    r = gtd_service.process_daily_log_for_tasks(date=date, mode=mode)
    if not r.get("ok"):
        return f"Error: {r.get('error', 'unknown')}"
    n = r.get("suggestions_count", 0)
    created = r.get("tasks_created", 0)
    msg = r.get("message", "")
    if created:
        return f"{msg} Created {created} task(s); {n} suggestion(s) total."
    if n:
        suggestions = r.get("suggestions") or []
        lines = [f"- {s.get('title', '')} (confidence {s.get('confidence', 0)})" for s in suggestions[:10]]
        return f"{n} suggestion(s):\n" + "\n".join(lines) + (f"\n... and {n - 10} more." if n > 10 else "")
    return msg or "No suggestions from this log."


def get_gtd_context(max_chars: int = 2000) -> str:
    """Get current GTD state (what now, dashboard, inbox, today's log). Call when you need context to answer.

    Args:
        max_chars: Approximate max length of the returned string (default 2000).

    Returns:
        str: Current what now, dashboard summary, inbox count, and today's log.
    """
    from . import gtd_service
    limit = max(500, min(max_chars, 4000))
    per_section = max(200, (limit - 80) // 4)
    parts = []

    def add(title: str, text: str) -> None:
        block = f"## {title}\n{_trunc((text or '').strip(), per_section)}\n"
        parts.append(block)

    r = gtd_service.what_now()
    if isinstance(r, dict) and r.get("ok"):
        add("What now", r.get("text", "") or "(nothing)")
    else:
        add("What now", "(unavailable)")
    r = gtd_service.dashboard()
    if r.get("ok"):
        add("Dashboard", r.get("text", "") or "(empty)")
    else:
        add("Dashboard", "(unavailable)")
    r = gtd_service.list_inbox()
    items = r.get("items") or []
    inbox_text = f"{len(items)} items" + (f": {', '.join(items[:5])}" if items else "")
    if len(items) > 5:
        inbox_text += " …"
    add("Inbox", inbox_text)
    r = gtd_service.daily_log("today")
    if r.get("ok") and r.get("text"):
        add("Today's log", r.get("text", ""))
    else:
        add("Today's log", "(empty)")
    body = "".join(parts)
    if len(body) > limit:
        body = _trunc(body, limit)
    return body or "(no context)"


def _memories_path() -> Path:
    """Path to the bot's persistent memory file (project root)."""
    return Path(__file__).resolve().parent.parent / "bot_memories.toml"


_MAX_MEMORIES = 200


def _load_memories_data() -> list[dict]:
    """Load memories from TOML, migrating from JSON if present."""
    path = _memories_path()
    json_path = path.with_suffix(".json")
    try:
        if path.exists():
            import tomlkit
            raw = path.read_text(encoding="utf-8")
            doc = tomlkit.loads(raw)
            arr = doc.get("memory")
            if arr is None:
                return []
            return [dict(item) if hasattr(item, "items") else item for item in (list(arr) if isinstance(arr, list) else [])]
        if json_path.exists():
            import json
            import tomlkit
            raw = json_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, list):
                return []
            path.write_text(tomlkit.dumps({"memory": data}), encoding="utf-8")
            try:
                json_path.unlink()
            except OSError:
                pass
            return data
        return []
    except Exception:
        return []


def _save_memories_data(entries: list[dict]) -> None:
    """Write memories to TOML."""
    import tomlkit
    path = _memories_path()
    path.write_text(tomlkit.dumps({"memory": entries}), encoding="utf-8")


# Max length for a single memory entry (chars). Longer content is truncated to avoid bloating bot_memories.toml.
SAVE_MEMORY_MAX_CHARS = 1000


def save_memory(content: str) -> str:
    """Save something you learned about the user or their context for future sessions.

    Use when the user shares a preference, habit, project name, constraint, or other
    fact that would help you be more helpful next time. Keep each memory concise (one
    short sentence or bullet). Do not save the current message verbatim; distill what
    is worth remembering.

    Args:
        content: One concise memory to store (e.g. "User prefers morning for deep work").

    Returns:
        str: Confirmation that the memory was saved, or an error.
    """
    content = (content or "").strip()
    if not content:
        return "No content to save; memory not stored."
    truncated = len(content) > SAVE_MEMORY_MAX_CHARS
    if truncated:
        content = content[: SAVE_MEMORY_MAX_CHARS - 1].rstrip() + "…"
    now = datetime.now(timezone.utc).isoformat()
    entry = {"content": content, "created": now}
    try:
        data = _load_memories_data()
        data.append(entry)
        if len(data) > _MAX_MEMORIES:
            data = data[-_MAX_MEMORIES:]
        _save_memories_data(data)
        try:
            from . import brag_book
            brag_book.append_win("memory_saved", content, at_iso=None)
        except Exception:
            pass
        return "Memory saved (truncated to one short sentence)." if truncated else "Memory saved."
    except Exception as e:
        return f"Error saving memory: {e}"


# List of tool callables for Ollama (order stable for schema)
GTD_TOOLS = [
    capture,
    what_now,
    dashboard,
    inbox,
    daily_log,
    add_daily_log_entry,
    suggest_tasks_from_daily_log,
    get_gtd_context,
    save_memory,
]
