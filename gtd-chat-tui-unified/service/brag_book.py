"""
Brag book: record of wins the system can share with the human (insights surfaced, memories saved, etc.).
Appended automatically when ponder surfaces an insight or save_memory succeeds. User can list via "brag" / "wins".
"""
from __future__ import annotations

import datetime
import os
from pathlib import Path

BRAG_BOOK_MAX_ENTRIES = 200
SUMMARY_MAX_CHARS = 500


def _path() -> Path:
    return Path(__file__).resolve().parent.parent / "brag_book.toml"


def _now_local_str() -> str:
    """Current time in user TZ (YYYY-MM-DD HH:MM). Avoids importing ponder_prompt (no circular import)."""
    tz_name = os.environ.get("TZ", "America/Denver")
    try:
        import zoneinfo
        tz = zoneinfo.ZoneInfo(tz_name)
    except Exception:
        tz = datetime.timezone.utc
    return datetime.datetime.now(tz).strftime("%Y-%m-%d %H:%M")


def load_wins(limit: int = 0) -> list[dict]:
    """Load entries from brag_book.toml. Returns [{"at", "kind", "summary"}, ...] newest last. If limit > 0, return last limit entries."""
    path = _path()
    if not path.exists():
        return []
    try:
        import tomlkit
        raw = path.read_text(encoding="utf-8")
        doc = tomlkit.loads(raw)
        entries = doc.get("entry", [])
        if not isinstance(entries, list):
            return []
        out = []
        for e in entries:
            if hasattr(e, "items"):
                out.append({k: str(v) if v is not None else "" for k, v in e.items()})
            elif isinstance(e, dict):
                out.append({k: str(v) if v is not None else "" for k, v in e.items()})
        if limit > 0 and len(out) > limit:
            out = out[-limit:]
        return out
    except Exception:
        return []


def save_wins(entries: list[dict]) -> None:
    """Write entries back to brag_book.toml. Each entry: at, kind, summary (strings)."""
    path = _path()
    import tomlkit
    normalized = []
    for e in entries:
        normalized.append({
            "at": str(e.get("at", "")).strip(),
            "kind": str(e.get("kind", "other")).strip() or "other",
            "summary": str(e.get("summary", "")).strip()[:SUMMARY_MAX_CHARS],
        })
    path.write_text(tomlkit.dumps({"entry": normalized}), encoding="utf-8")


def append_win(kind: str, summary: str, at_iso: str | None = None) -> None:
    """Append one win. kind: insight | memory_saved | log_help | task_help | other. Trims to BRAG_BOOK_MAX_ENTRIES."""
    at = (at_iso or _now_local_str()).strip()
    summary = (summary or "").strip()[:SUMMARY_MAX_CHARS]
    if not summary:
        return
    kind = (kind or "other").strip() or "other"
    entries = load_wins()
    entries.append({"at": at, "kind": kind, "summary": summary})
    if len(entries) > BRAG_BOOK_MAX_ENTRIES:
        entries = entries[-BRAG_BOOK_MAX_ENTRIES:]
    save_wins(entries)


def list_wins(limit: int = 50, group_by_kind: bool = False) -> str:
    """Format recent wins for display. limit: how many to show (newest)."""
    entries = load_wins(limit=limit)
    if not entries:
        return "No wins yet. The system will add entries when it surfaces an insight (ponder) or saves a memory."
    lines = []
    for e in reversed(entries):
        at = e.get("at", "")
        kind = e.get("kind", "other")
        summary = (e.get("summary", "") or "").strip()
        if len(summary) > 80:
            summary = summary[:77] + "..."
        lines.append(f"  [dim]{at}[/] [cyan]{kind}[/]: {summary}")
    return "\n".join(lines)


def get_wins_text(max_chars: int = 0) -> str:
    """Plain text of recent wins for prompt injection. If max_chars > 0, truncate."""
    entries = load_wins(limit=30)
    parts = [f"{e.get('at', '')} [{e.get('kind', '')}] {e.get('summary', '')}" for e in reversed(entries)]
    text = "\n".join(parts)
    if max_chars > 0 and len(text) > max_chars:
        text = text[: max_chars - 3].rsplit("\n", 1)[0] + "\n..."
    return text
