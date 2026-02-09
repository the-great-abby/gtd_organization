"""
Glossary: load/save/add/remove entries. Source of truth is glossary.toml (project root).
Used by TUI commands and can be read by prompts/skills for consistent terminology.
"""
from __future__ import annotations

from pathlib import Path


def _glossary_path() -> Path:
    return Path(__file__).resolve().parent.parent / "glossary.toml"


def load_glossary() -> list[dict]:
    """Load all entries from glossary.toml. Returns [{"term": "...", "category": "...", "definition": "..."}, ...]."""
    path = _glossary_path()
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
            if hasattr(e, "keys"):
                out.append({k: str(v) if v is not None else "" for k, v in e.items()})
            elif isinstance(e, dict):
                out.append({k: str(v) if v is not None else "" for k, v in e.items()})
        return out
    except Exception:
        return []


def save_glossary(entries: list[dict]) -> None:
    """Write entries back to glossary.toml. Each entry must have term, category, definition (strings)."""
    path = _glossary_path()
    import tomlkit
    normalized = []
    for e in entries:
        normalized.append({
            "term": str(e.get("term", "")).strip(),
            "category": str(e.get("category", "personal")).strip() or "personal",
            "definition": str(e.get("definition", "")).strip(),
        })
    path.write_text(tomlkit.dumps({"entry": normalized}), encoding="utf-8")


def _normalize_term(term: str) -> str:
    return (term or "").strip().lower()


def add_entry(term: str, definition: str, category: str = "personal") -> str:
    """Add or update a glossary entry. Returns message (success or error)."""
    term = (term or "").strip()
    definition = (definition or "").strip()
    category = (category or "personal").strip() or "personal"
    if not term:
        return "Term cannot be empty."
    if not definition:
        return "Definition cannot be empty."
    entries = load_glossary()
    key = _normalize_term(term)
    for i, e in enumerate(entries):
        if _normalize_term(e.get("term", "")) == key:
            entries[i] = {"term": term, "category": category, "definition": definition}
            save_glossary(entries)
            return f"Updated: [bold]{term}[/bold]"
    entries.append({"term": term, "category": category, "definition": definition})
    save_glossary(entries)
    return f"Added: [bold]{term}[/bold] ({category})"


def remove_entry(term: str) -> str:
    """Remove a glossary entry by term (case-insensitive). Returns message."""
    term = (term or "").strip()
    if not term:
        return "Term cannot be empty."
    entries = load_glossary()
    key = _normalize_term(term)
    new_entries = [e for e in entries if _normalize_term(e.get("term", "")) != key]
    if len(new_entries) == len(entries):
        return f"No entry found for \"{term}\"."
    save_glossary(new_entries)
    return f"Removed: [bold]{term}[/bold]"


def list_entries(group_by_category: bool = True) -> str:
    """Format glossary for display. If group_by_category, group by category then term."""
    entries = load_glossary()
    if not entries:
        return "Glossary is empty. Use [bold]glossary add &lt;term&gt; | &lt;definition&gt; [category][/] to add entries."
    if group_by_category:
        by_cat: dict[str, list[dict]] = {}
        for e in entries:
            cat = (e.get("category") or "other").strip()
            by_cat.setdefault(cat, []).append(e)
        lines = []
        for cat in sorted(by_cat.keys()):
            lines.append(f"[bold]{cat}[/]")
            for e in sorted(by_cat[cat], key=lambda x: (x.get("term") or "").lower()):
                t = e.get("term", "")
                d = (e.get("definition") or "").strip()
                if len(d) > 80:
                    d = d[:77] + "..."
                lines.append(f"  [cyan]{t}[/]: {d}")
            lines.append("")
        return "\n".join(lines).strip()
    return "\n".join(f"  {e.get('term', '')}: {e.get('definition', '')}" for e in entries)


def glossary_as_text(max_chars: int = 0) -> str:
    """Return glossary as plain text for injection into prompts. If max_chars > 0, truncate."""
    entries = load_glossary()
    parts = [f"{e.get('term', '')}: {e.get('definition', '')}" for e in entries]
    text = "\n".join(parts)
    if max_chars > 0 and len(text) > max_chars:
        text = text[: max_chars - 3].rsplit("\n", 1)[0] + "\n..."
    return text
