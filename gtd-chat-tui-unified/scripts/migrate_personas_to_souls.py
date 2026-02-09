#!/usr/bin/env python3
"""
Migrate wizard personas from gtd_persona_helper to souls/*.md.
Run from gtd-chat-tui-unified: python scripts/migrate_personas_to_souls.py

Reads PERSONAS from gtd-organization-system, writes soul files.
"""
from pathlib import Path
import sys

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
TUI_ROOT = SCRIPT_DIR.parent
GTD_ROOT = TUI_ROOT.parent / "gtd-organization-system"
SOULS_DIR = TUI_ROOT / "souls"

# Add gtd-organization-system to path
sys.path.insert(0, str(GTD_ROOT / "zsh" / "functions"))

try:
    from gtd_persona_helper import PERSONAS
except ImportError:
    print("Error: Could not import gtd_persona_helper. Run from gtd-chat-tui-unified.", file=sys.stderr)
    sys.exit(1)

MEMORY_FOOTER = """

When you ask for advice, I respond in character. I use the GTD tools (get_gtd_context, capture, etc.) when they're relevant. I save to the shared memory when you share something worth remembering—same as the other personas who use it.
"""


def main():
    SOULS_DIR.mkdir(parents=True, exist_ok=True)
    skip = {"random", "all"}  # Meta keys, not actual personas
    created = 0
    for key, info in PERSONAS.items():
        if key in skip:
            continue
        name = info.get("name", key.replace("-", " ").title())
        prompt = info.get("system_prompt", "")
        if not prompt:
            continue
        # Filename: use key, handle kingmaker-char -> kingmaker-char.md
        filename = f"{key}.md"
        path = SOULS_DIR / filename
        content = f"# {name}\n\n{prompt}{MEMORY_FOOTER}"
        path.write_text(content, encoding="utf-8")
        created += 1
        print(f"  Created {filename}")
    print(f"\nCreated {created} soul files in {SOULS_DIR}")


if __name__ == "__main__":
    main()
