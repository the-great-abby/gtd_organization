"""
Ponder prompt building and ponder log read/append.
Used by chat_server for idle-time reflection (ponder) cycles.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

PONDER_PROMPT_BASE = (
    "You have no user request right now. You are thinking to yourself—no one is reading this in real time. "
    "Your focus: how to help your human talk more and put log entries into the system. "
    "Log entries lead to tasks; tasks lead to projects. The pipeline starts with capture and daily log. "
    "Reflect inwardly: write as internal monologue or first-person reflection, not as questions or advice directed at the user. "
    "Use get_gtd_context when you need concrete state (today's log, inbox, tasks). "
    "If something feels worth remembering or worth suggesting later, use save_memory. "
    "Prefer ending your ponder with a single line the human can see: Insight to surface: <one sentence—nudge, prompt, or concrete suggestion>. "
    "Use that exact line when you have something actionable or encouraging to surface; if you're only musing with no takeaway, you can omit it."
)

PONDER_SEEDS = (
    "Given the time of day and today's log state: what gentle nudge would help the human capture or log something?",
    "If today's log is empty or sparse: what might lower the bar for the next entry?",
    "If today's log has several entries but few tasks: how could log content turn into tasks?",
    "What's one prompt or question that would make the human more likely to share an update you could help log?",
    "Given inbox and task counts: where's the bottleneck—capture, logging, or processing?",
    "What time-of-day pattern might help: morning check-in, midday capture, end-of-day reflection?",
    "If the human hasn't logged today: what's a low-friction way they could start?",
    "If logs are flowing but tasks aren't: what would help them extract next actions from their log?",
    "How could the conversational-logging flow (brief update → follow-up → log) be nudged along?",
    "What would make 'just tell me what you did' feel easier than formal capture?",
    "Given the current GTD state: is the human over-capturing, under-logging, or stuck processing?",
    "What's one thing about their log/task rhythm that, if they noticed it, would help?",
    "If they have lots of logs but few projects: what's the bridge from log entries to project thinking?",
    "What would make the next chat message more likely to become a log entry?",
    "How does time of day (morning vs evening) change what kind of log advice would land?",
    "What's a pattern in their capture vs log vs task flow that you could remember for next time?",
    "If the inbox is full but the log is empty: what's the story there, and what would help?",
    "What would make 'add that to my log' feel like a natural next step in conversation?",
    "Given today's progress: celebrate something small, or identify the smallest next step?",
    "What question could you ask next time they chat that would lead to a useful log entry?",
)

PONDER_LOG_MAX_ENTRIES = 20
PONDER_LOG_SUMMARY_CHARS = 300

_PONDER_REPETITION_PHRASES = (
    "lower the bar",
    "gentle nudge",
    "log entry",
    "capture or log",
    "next step",
    "low-friction",
)


def ponder_log_path() -> Path:
    """Path to the ponder log (project root, next to bot_memories.toml)."""
    return Path(__file__).resolve().parent.parent / "ponder_log.toml"


def load_ponder_log() -> list[dict]:
    """Load last N entries from the ponder log. Returns [{\"at\": iso, \"text\": \"...\"}, ...]."""
    path = ponder_log_path()
    json_path = path.with_suffix(".json")
    try:
        if path.exists():
            import tomlkit
            raw = path.read_text(encoding="utf-8")
            doc = tomlkit.loads(raw)
            arr = doc.get("entry")
            if arr is None or not isinstance(arr, list):
                return []
            entries = [dict(e) if hasattr(e, "items") else e for e in arr]
            return entries[-PONDER_LOG_MAX_ENTRIES:]
        if json_path.exists():
            raw = json_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, list):
                return []
            import tomlkit
            path.write_text(tomlkit.dumps({"entry": data}), encoding="utf-8")
            try:
                json_path.unlink()
            except OSError:
                pass
            return data[-PONDER_LOG_MAX_ENTRIES:]
        return []
    except Exception:
        return []


# Prefixes we accept for the "one sentence for the human" line (lowercase, with length for strip)
_INSIGHT_PREFIXES = [
    "insight to surface:",   # 18 chars — canonical
    "insight to surface :", # 19 chars — variant with space before colon
    "insight:",             # 9 chars
    "takeaway:",
    "one sentence for the human:",
    "surface to human:",
]


def extract_insight_to_surface(text: str) -> str | None:
    """Extract the insight line if present (any accepted prefix). Returns the insight text or None."""
    if not text or not isinstance(text, str):
        return None
    for line in (text or "").strip().splitlines():
        raw = line.strip()
        lower = raw.lower()
        for prefix in _INSIGHT_PREFIXES:
            if lower.startswith(prefix):
                rest = raw[len(prefix):].strip()
                return rest if rest else None
    return None


def append_ponder_log(
    at_iso: str,
    text: str,
    respondent_soul: str | None = None,
    respondent_insight: str | None = None,
) -> None:
    """Append one entry and trim to PONDER_LOG_MAX_ENTRIES. Extracts 'Insight to surface: …' if present. Optionally include respondent soul and insight."""
    import tomlkit
    path = ponder_log_path()
    entries = load_ponder_log()
    full = (text or "").strip()
    insight = extract_insight_to_surface(full)
    summary = full
    if len(summary) > PONDER_LOG_SUMMARY_CHARS:
        summary = summary[:PONDER_LOG_SUMMARY_CHARS].rstrip() + "…"
    entry: dict = {"at": at_iso, "text": summary}
    if insight:
        entry["insight"] = insight
    if respondent_soul and respondent_insight:
        entry["respondent_soul"] = respondent_soul
        entry["respondent_insight"] = (respondent_insight or "").strip()
    entries.append(entry)
    if len(entries) > PONDER_LOG_MAX_ENTRIES:
        entries = entries[-PONDER_LOG_MAX_ENTRIES:]
    try:
        path.write_text(tomlkit.dumps({"entry": entries}), encoding="utf-8")
    except Exception:
        pass
    if insight:
        try:
            from . import brag_book
            brag_book.append_win("insight", insight, at_iso=at_iso)
        except Exception:
            pass


def _ponder_tz() -> datetime.timezone:
    """User's timezone for ponder (TZ env, default America/Denver)."""
    tz_name = os.environ.get("TZ", "America/Denver")
    try:
        import zoneinfo
        return zoneinfo.ZoneInfo(tz_name)
    except Exception:
        return datetime.timezone.utc


def now_local_str() -> str:
    """Current date and time in user's timezone, format YYYY-MM-DD HH:MM (for log entries)."""
    return datetime.datetime.now(_ponder_tz()).strftime("%Y-%m-%d %H:%M")


def _get_ponder_datetime_str() -> str:
    """Current date and time in user's timezone for ponder context."""
    tz_name = os.environ.get("TZ", "America/Denver")
    now = datetime.datetime.now(_ponder_tz())
    return now.strftime("%A %Y-%m-%d %H:%M") + f" ({tz_name})"


def _get_ponder_gtd_snapshot() -> str:
    """Brief GTD state for ponder: log entries today, inbox count, dashboard summary. Returns empty on error."""
    try:
        from . import gtd_service
        parts = []
        r = gtd_service.daily_log("today")
        if r.get("ok") and r.get("text"):
            log_text = (r.get("text", "") or "").strip()
            n_lines = len([ln for ln in log_text.splitlines() if ln.strip()])
            if n_lines == 0:
                parts.append("Today's log: empty")
            elif n_lines <= 3:
                parts.append(f"Today's log: {n_lines} entry/entries")
            else:
                parts.append(f"Today's log: {n_lines} entries")
        else:
            parts.append("Today's log: (unavailable)")
        r = gtd_service.list_inbox()
        items = r.get("items") or []
        parts.append(f"Inbox: {len(items)} items")
        r = gtd_service.dashboard()
        if r.get("ok") and r.get("text"):
            dash = (r.get("text", "") or "").strip()[:400]
            parts.append(f"Dashboard summary: {dash}")
        return "\n".join(parts)
    except Exception:
        return ""


def ponder_log_shows_repetition(entries: list[dict], min_entries: int = 3) -> bool:
    """True if the last min_entries ponders repeat the same theme (e.g. same opening or metaphor)."""
    if len(entries) < min_entries:
        return False
    recent_text = " ".join((e.get("text") or "").lower() for e in entries[-min_entries:])
    return sum(1 for p in _PONDER_REPETITION_PHRASES if p in recent_text) >= 2


def build_ponder_prompt(ponder_count: int = 0) -> str:
    """Build prompt with time, GTD snapshot, seed, and recent ponder log."""
    seed_idx = ponder_count % len(PONDER_SEEDS)
    seed = PONDER_SEEDS[seed_idx]
    lines = [
        f"**Current time:** {_get_ponder_datetime_str()}",
        "",
        f"**GTD state (use for timely advice):**",
        _get_ponder_gtd_snapshot() or "(unavailable—use get_gtd_context if needed)",
        "",
        "---",
        "",
        PONDER_PROMPT_BASE,
        "",
        f"**This time, consider:** {seed}",
    ]
    recent = load_ponder_log()
    if recent:
        lines.extend([
            "",
            "Recent ponders (you already explored these—build on them in a new direction, go deeper, or switch to a completely different theme; do NOT repeat the same idea):",
        ])
        for e in recent:
            at = e.get("at", "")
            text = (e.get("text") or "").strip()
            respondent_soul = (e.get("respondent_soul") or "").strip()
            respondent_insight = (e.get("respondent_insight") or "").strip()
            if text:
                lines.append(f"  - {at}: {text}")
            if respondent_soul and respondent_insight:
                lines.append(f"    → {respondent_soul} (to ponder): {respondent_insight[:200]}{'…' if len(respondent_insight) > 200 else ''}")
        lines.append("")
        lines.append(
            "Do not repeat the same theme. If recent ponders already explored a similar angle, "
            "answer the seed above in a different way (e.g. focus on a different part of the log→task→project pipeline)."
        )
        if ponder_log_shows_repetition(recent):
            lines.append("")
            lines.append(
                "You have returned to this theme several times. This round: pick a different "
                "angle—e.g. time-of-day advice, a concrete GTD bottleneck, or a fresh prompt idea."
            )
    return "\n".join(lines)
