"""
Skills available for the TUI to use: in-repo skills (e.g. .cursor/skills/)
loaded dynamically. Merged with gtd-organization-system skills so the TUI
can list and view both.
"""
from __future__ import annotations

from pathlib import Path

# Project root (parent of service/)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_CURSOR_SKILLS_DIR = _PROJECT_ROOT / ".cursor" / "skills"


def list_tui_skills() -> list[str]:
    """List skill names from this repo's .cursor/skills/ (each subdir with SKILL.md)."""
    if not _CURSOR_SKILLS_DIR.is_dir():
        return []
    names = []
    for d in _CURSOR_SKILLS_DIR.iterdir():
        if d.is_dir() and (d / "SKILL.md").exists():
            names.append(d.name)
    return sorted(names)


def get_tui_skill_content(name: str) -> dict:
    """Get SKILL.md content for an in-repo skill. Returns {ok, text, error}."""
    path = _CURSOR_SKILLS_DIR / name / "SKILL.md"
    if not path.exists():
        return {"ok": False, "text": "", "error": f"Skill not found: {name}"}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "text": text, "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def list_all_skills() -> list[str]:
    """List skills from both this repo and gtd-organization-system (no duplicates)."""
    from . import gtd_service
    tui = list_tui_skills()
    gtd = gtd_service.list_skills()
    seen = set()
    out = []
    for s in tui + gtd:
        if s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return sorted(out, key=str.lower)


def get_skill_content(name: str) -> dict:
    """Get skill content: try in-repo first, then gtd-organization-system."""
    tui_result = get_tui_skill_content(name)
    if tui_result.get("ok"):
        return tui_result
    from . import gtd_service
    return gtd_service.get_skill_content(name)
