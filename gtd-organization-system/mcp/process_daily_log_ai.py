#!/usr/bin/env python3
"""
Process daily log with AI: extract actionable tasks and optionally create them.
Reads log content from stdin. Outputs JSON to stdout.
Used by the GTD API POST /daily_log/process and by the TUI suggest_tasks_from_daily_log tool.

Usage:
  cat log.md | python -m mcp.process_daily_log_ai --mode=review
  cat log.md | python -m mcp.process_daily_log_ai --mode=create_high_confidence
  python -m mcp.process_daily_log_ai --mode=review --date=2026-02-07   # reads log file for date
"""
import argparse
import json
import re
import sys
from pathlib import Path
from datetime import datetime

# Run from repo root so mcp is importable
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Optional: read log from file if --date given (same locations as gtd-log / load_daily_log_context)
def _read_log_file(date: str) -> str:
    """Read daily log file for date (YYYY-MM-DD)."""
    log_dir = Path.home() / "Documents" / "daily_logs"
    if not log_dir.is_dir():
        return ""
    for ext in (".md", ".txt"):
        p = log_dir / f"{date}{ext}"
        if p.exists():
            return p.read_text(encoding="utf-8", errors="replace")
    return ""


def _extract_suggestions_from_log(log_content: str, context: str = "daily_log") -> list:
    """Use same AI extraction as MCP suggest_tasks_from_text. Returns list of suggestion dicts."""
    from mcp.gtd_mcp_server import call_fast_ai
    prompt = f"""Analyze the following text and suggest actionable tasks.

Text: {log_content[:8000]}
Context: {context}

For each task you identify, provide:
1. A clear, actionable task title
2. A brief reason why this task is important
3. A confidence score (0.0 to 1.0)
4. Suggested context (home, office, computer, phone, errands)
5. Suggested priority (urgent_important, not_urgent_important, urgent_not_important, not_urgent_not_important)

Format your response as JSON array of objects with keys: title, reason, confidence, context, priority.

Only suggest tasks that are clearly actionable. If no tasks are found, return an empty array."""
    response = call_fast_ai(
        prompt,
        "You are a GTD task extraction expert. Return only valid JSON.",
        use_instruct=True,
    )
    try:
        json_match = re.search(r"\[.*\]", response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except Exception:
        pass
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Process daily log with AI; optionally create tasks.")
    parser.add_argument("--mode", choices=("review", "create_high_confidence"), default="review")
    parser.add_argument("--date", default=None, help="YYYY-MM-DD; if set, read log from file instead of stdin")
    args = parser.parse_args()

    if args.date:
        log_content = _read_log_file(args.date)
        if not log_content.strip():
            print(json.dumps({
                "ok": True,
                "date": args.date,
                "message": "empty or missing log",
                "suggestions_count": 0,
                "tasks_created": 0,
                "suggestions": [],
                "tasks": [],
            }))
            return
    else:
        log_content = sys.stdin.read()

    if not log_content.strip():
        date_str = args.date or datetime.now().strftime("%Y-%m-%d")
        print(json.dumps({
            "ok": True,
            "date": date_str,
            "message": "empty log",
            "suggestions_count": 0,
            "tasks_created": 0,
            "suggestions": [],
            "tasks": [],
        }))
        return

    suggestions = _extract_suggestions_from_log(log_content)
    date_str = args.date or datetime.now().strftime("%Y-%m-%d")
    tasks_created = []
    created_count = 0

    if args.mode == "create_high_confidence":
        try:
            from mcp.gtd_smart_suggestions import (
                create_task_from_suggestion,
                get_confidence_thresholds,
                should_auto_create,
            )
            thresholds = get_confidence_thresholds()
            for s in suggestions:
                s["status"] = "pending"
                s["source_text"] = log_content[:500]
                s["source_context"] = "daily_log"
                confidence = float(s.get("confidence", 0.5))
                if should_auto_create(confidence):
                    success, message = create_task_from_suggestion(s, ask_for_project=True)
                    if success:
                        created_count += 1
                        tasks_created.append({
                            "title": s.get("title", ""),
                            "message": message,
                        })
        except ImportError as e:
            print(json.dumps({
                "ok": False,
                "error": f"create_high_confidence requires gtd_smart_suggestions: {e}",
                "suggestions_count": len(suggestions),
                "tasks_created": 0,
                "suggestions": [{"title": s.get("title"), "confidence": s.get("confidence")} for s in suggestions],
                "tasks": [],
            }), file=sys.stderr)
            sys.exit(1)

    out = {
        "ok": True,
        "date": date_str,
        "message": f"{len(suggestions)} suggestions; {created_count} tasks created" if args.mode == "create_high_confidence" else f"{len(suggestions)} suggestions (review mode)",
        "suggestions_count": len(suggestions),
        "tasks_created": created_count,
        "suggestions": [
            {"title": s.get("title"), "reason": s.get("reason"), "confidence": s.get("confidence")}
            for s in suggestions
        ],
        "tasks": tasks_created,
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
