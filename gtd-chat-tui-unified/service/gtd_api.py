"""
GTD API: single callable surface for all GTD operations.

Use this module (or the HTTP API) instead of running external bin scripts.
The system should reference this API to do things; skills and the TUI call
these functions or the equivalent HTTP endpoints.

When GTD_API_URL is set, gtd_service delegates to the external API.
Otherwise gtd_service runs bin scripts. To avoid external commands entirely,
run the local API server (service.gtd_api_server) and set GTD_API_URL to its URL.
"""
from __future__ import annotations

from . import gtd_service
from .gtd_commands import GTD_COMMANDS, get_command, list_command_names

# Re-export the same interface as gtd_service so callers use "the API"
capture = gtd_service.capture
what_now = gtd_service.what_now
dashboard = gtd_service.dashboard
daily_log = gtd_service.daily_log
add_daily_log_entry = gtd_service.add_daily_log_entry
review_daily = gtd_service.review_daily
review_weekly = gtd_service.review_weekly
list_inbox = gtd_service.list_inbox
list_runbooks = gtd_service.list_runbooks
list_skills = gtd_service.list_skills
get_runbook_content = gtd_service.get_runbook_content
get_skill_content = gtd_service.get_skill_content
parse_runbook_steps = gtd_service.parse_runbook_steps

__all__ = [
    "capture",
    "what_now",
    "dashboard",
    "daily_log",
    "add_daily_log_entry",
    "review_daily",
    "review_weekly",
    "list_inbox",
    "list_runbooks",
    "list_skills",
    "get_runbook_content",
    "get_skill_content",
    "parse_runbook_steps",
    "list_command_names",
    "get_command",
    "GTD_COMMANDS",
]
