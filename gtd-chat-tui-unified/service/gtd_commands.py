"""
Registry of GTD API commands. Single source of truth for what operations exist
and how to invoke them. Used by the TUI, Ollama tools, and Cursor skills so
commands are data-driven and can be discovered dynamically.
"""
from __future__ import annotations

from typing import Any, Callable

from . import gtd_service


def _capture_cmd(description: str, base_dir: str | None = None) -> dict:
    return gtd_service.capture(description, base_dir=base_dir)


def _what_now_cmd(base_dir: str | None = None):
    return gtd_service.what_now(base_dir=base_dir)


def _dashboard_cmd(base_dir: str | None = None):
    return gtd_service.dashboard(base_dir=base_dir)


def _inbox_cmd(base_dir: str | None = None):
    return gtd_service.list_inbox(base_dir=base_dir)


def _daily_log_cmd(date: str = "today", base_dir: str | None = None):
    return gtd_service.daily_log(date=date, base_dir=base_dir)


def _review_daily_cmd(base_dir: str | None = None):
    return gtd_service.review_daily(base_dir=base_dir)


def _review_weekly_cmd(base_dir: str | None = None):
    return gtd_service.review_weekly(base_dir=base_dir)


def _runbooks_list_cmd():
    return gtd_service.list_runbooks()


def _runbook_get_cmd(name: str):
    return gtd_service.get_runbook_content(name)


def _skills_list_cmd():
    return gtd_service.list_skills()


def _skill_get_cmd(name: str):
    return gtd_service.get_skill_content(name)


def _context_cmd(max_chars: int = 2000) -> str:
    """Return combined GTD context (what now, dashboard, inbox, today's log) for display."""
    from .ollama_tools import get_gtd_context
    return get_gtd_context(max_chars)


# (primary_name, handler, help_text, aliases)
# Handlers take parsed args; for HTTP/CLI we map query/args into these.
GTD_COMMANDS: list[tuple[str, Callable[..., Any], str, list[str]]] = [
    ("capture", _capture_cmd, "Add an item to the GTD inbox", ["add", "inbox"]),
    ("what_now", _what_now_cmd, "Get recommended next action", ["now", "what now"]),
    ("dashboard", _dashboard_cmd, "Command-center summary (tasks, projects, inbox)", []),
    ("inbox", _inbox_cmd, "List inbox items", ["list_inbox"]),
    ("daily_log", _daily_log_cmd, "Get daily log for a date (default: today)", ["log", "daily"]),
    ("review_daily", _review_daily_cmd, "Run daily review", ["review daily"]),
    ("review_weekly", _review_weekly_cmd, "Run weekly review", ["review weekly"]),
    ("runbooks", _runbooks_list_cmd, "List available runbooks", ["runbook"]),
    ("runbook", _runbook_get_cmd, "Get runbook content by name", []),
    ("skills", _skills_list_cmd, "List available skills", ["skill"]),
    ("skill", _skill_get_cmd, "Get skill content by name", []),
    ("context", _context_cmd, "Combined GTD context (what now, dashboard, inbox, today's log)", []),
]


def list_command_names() -> list[str]:
    """Return primary names of all registered GTD commands (for discovery)."""
    return [c[0] for c in GTD_COMMANDS]


def get_command(name: str) -> tuple[Callable[..., Any], str] | None:
    """Return (handler, help_text) for a command by primary name or alias."""
    name_lower = name.lower().strip()
    for primary, handler, help_text, aliases in GTD_COMMANDS:
        if primary == name_lower or name_lower in aliases:
            return handler, help_text
    return None
