"""
GTD API backend: run bin scripts and read runbooks/skills.
Single source of truth for capture, what_now, inbox, runbooks, etc.
"""
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN = REPO_ROOT / "bin"
ZSH = REPO_ROOT / "zsh"
MCP_RUNBOOKS = REPO_ROOT / "mcp" / "runbooks"
MCP_SKILLS = REPO_ROOT / "mcp" / "skills"


def _run(script_name: str, args: list[str], stdin: str | None = None, timeout: int = 60) -> tuple[int, str, str]:
    script = BIN / script_name
    if not script.exists():
        return 1, "", f"Script not found: {script}"
    env = os.environ.copy()
    env["PATH"] = f"{BIN}{os.pathsep}{env.get('PATH', '')}"
    cmd = ["/bin/bash", str(script)] + args
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(REPO_ROOT),
            env=env,
            input=stdin,
        )
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except Exception as e:
        return -1, "", str(e)


def capture(description: str) -> dict:
    if not (description or "").strip():
        return {"ok": False, "path": None, "error": "Empty description"}
    code, out, err = _run("gtd-capture", [description.strip()])
    if code != 0:
        return {"ok": False, "path": None, "error": err or f"Exit {code}"}
    path = None
    for line in (out or "").splitlines():
        if "inbox:" in line.lower() and ".md" in line:
            part = line.split(":", 1)[-1].strip()
            if part.endswith(".md"):
                path = part
                break
    return {"ok": True, "path": path, "error": None}


def what_now() -> dict:
    code, out, err = _run("gtd-now", ["--plain"])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def _dashboard_fallback() -> str:
    """Build a minimal dashboard line from data dirs when gtd-dashboard script fails (e.g. in Docker)."""
    roots = _data_dir_roots()
    base = roots.get("gtd-data")
    if not base or not base.is_dir():
        return "GTD dashboard unavailable (no data dir)."
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")
    inbox_path = base / "0-inbox"
    tasks_path = base / "tasks"
    projects_path = base / "1-projects"
    areas_path = base / "2-areas"
    inbox_count = len(list(inbox_path.glob("*.md"))) if inbox_path.is_dir() else 0
    tasks_count = len(list(tasks_path.glob("*.md"))) if tasks_path.is_dir() else 0
    projects_count = len([p for p in (projects_path.iterdir()) if p.is_dir() and (p / "README.md").exists()]) if projects_path.is_dir() else 0
    areas_count = len(list(areas_path.glob("*.md"))) if areas_path.is_dir() else 0
    advice_dir = base / "advice_results"
    review_count = 0
    if advice_dir.is_dir():
        for f in advice_dir.glob("*.json"):
            if (advice_dir / "archived") in f.parents:
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                if d.get("status") in ("completed", "error") and not d.get("reviewed", False):
                    review_count += 1
            except Exception:
                pass
    lightbulb = "💡!" if review_count else "💡"
    return f"GTD {date_str} {time_str} | 📥 {inbox_count} | ✅ {tasks_count} | 📁 {projects_count} | 🎯 {areas_count} | {lightbulb} {review_count}"


def dashboard() -> dict:
    code, out, err = _run("gtd-dashboard", ["--plain"])
    text = (out or "").strip()
    if code != 0:
        # When script fails (e.g. in Docker: missing shell deps), return fallback so GET /dashboard still 200
        fallback = _dashboard_fallback()
        return {"ok": True, "text": fallback, "error": None}
    return {"ok": True, "text": text, "error": None}


def _get_inbox_path() -> Path:
    """Return inbox directory path from config or env."""
    config_path = ZSH / ".gtd_config"
    cmd = [
        "/bin/bash", "-c",
        f"source \"{config_path}\" 2>/dev/null || true; "
        "echo \"${GTD_BASE_DIR:-$HOME/Documents/gtd}/${GTD_INBOX_DIR:-0-inbox}\""
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, env=os.environ, cwd=str(REPO_ROOT))
        dir_path = (r.stdout or "").strip() or str(Path.home() / "Documents" / "gtd" / "0-inbox")
    except Exception:
        dir_path = str(Path.home() / "Documents" / "gtd" / "0-inbox")
    return Path(dir_path)


def _get_gtd_subdir(name: str) -> Path:
    """Get path for GTD subdir (0-inbox, 3-reference, 4-someday-maybe, 6-archive, etc.)."""
    base = os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd"))
    dirs = {
        "inbox": "0-inbox",
        "reference": "3-reference",
        "someday": "4-someday-maybe",
        "archive": "6-archive",
        "projects": "1-projects",
        "areas": "2-areas",
    }
    sub = dirs.get(name, "0-inbox")
    return Path(base) / sub


def _get_areas_path() -> Path:
    return _get_gtd_subdir("areas")


def _get_goals_path() -> Path:
    base = os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd"))
    return Path(base) / "goals"


def _resolve_inbox_file(id_or_filename: str) -> Path | None:
    """Resolve inbox item by 1-based index or filename. Returns Path or None."""
    inbox = _get_inbox_path()
    if not inbox.is_dir():
        return None
    items = sorted(inbox.glob("*.md"), key=lambda p: p.name, reverse=True)
    if not items:
        return None
    if id_or_filename.isdigit():
        idx = int(id_or_filename)
        if 1 <= idx <= len(items):
            return items[idx - 1]
        return None
    # Treat as filename
    cand = inbox / id_or_filename
    if cand.exists():
        return cand
    # Try without extension
    if not id_or_filename.endswith(".md"):
        cand = inbox / f"{id_or_filename}.md"
        if cand.exists():
            return cand
    return None


def process_inbox(id_or_filename: str, action: str, **params) -> dict:
    """Process inbox item. Actions: delete, reference, someday, complete, project, task."""
    filepath = _resolve_inbox_file(id_or_filename)
    if filepath is None:
        return {"ok": False, "error": f"Inbox item not found: {id_or_filename}", "path": None}
    try:
        if action == "delete":
            filepath.unlink()
            return {"ok": True, "result": "deleted", "path": None}
        if action == "reference":
            dest_dir = _get_gtd_subdir("reference")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / filepath.name
            filepath.rename(dest)
            return {"ok": True, "result": "reference", "path": str(dest)}
        if action == "someday":
            dest_dir = _get_gtd_subdir("someday")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / filepath.name
            filepath.rename(dest)
            return {"ok": True, "result": "someday", "path": str(dest)}
        if action == "complete":
            dest_dir = _get_gtd_subdir("archive")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / filepath.name
            filepath.rename(dest)
            return {"ok": True, "result": "completed", "path": str(dest)}
        if action == "project":
            project_name = (params.get("project") or params.get("project_name") or "").strip()
            if not project_name:
                return {"ok": False, "error": "project action requires project or project_name", "path": None}
            dest_dir = _get_gtd_subdir("projects") / project_name.replace(" ", "-").replace("/", "-")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / filepath.name
            filepath.rename(dest)
            return {"ok": True, "result": "project", "path": str(dest)}
        if action == "task":
            # For task: move to archive with a note, or create in tasks - minimal: move to archive
            dest_dir = _get_gtd_subdir("archive")
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / filepath.name
            filepath.rename(dest)
            return {"ok": True, "result": "task", "path": str(dest)}
        return {"ok": False, "error": f"Unknown action: {action}", "path": None}
    except Exception as e:
        return {"ok": False, "error": str(e), "path": None}


def list_inbox() -> dict:
    inbox = _get_inbox_path()
    if not inbox.is_dir():
        return {"ok": True, "items": [], "text": "(inbox not found)"}
    items = sorted(inbox.glob("*.md"), key=lambda p: p.name, reverse=True)
    lines = [p.name for p in items[:50]]
    text = f"Inbox ({len(items)} items):\n" + "\n".join(f"  {x}" for x in lines) if lines else "Inbox (empty)"
    return {"ok": True, "items": [p.name for p in items], "text": text}


def daily_log(date: str = "today") -> dict:
    if date == "today":
        code, out, err = _run("gtd-log", [])
    else:
        code, out, err = _run("gtd-log", ["view", date])
    text = (out or "").strip()
    if code != 0:
        err_msg = (err or "").strip()
        if not err_msg:
            err_msg = f"Exit {code}"
            if text:
                err_msg += f" (stdout: {text[:200]})"
        return {"ok": False, "text": text, "error": err_msg}
    return {"ok": True, "text": text, "error": None}


def list_daily_logs() -> dict:
    """Return list of available daily log dates (YYYY-MM-DD), newest first, from DAILY_LOGS_DIR."""
    roots = _data_dir_roots()
    base = roots.get("daily-logs")
    if not base or not base.is_dir():
        return {"ok": True, "dates": [], "error": None}
    dates = []
    for p in base.iterdir():
        if p.is_file() and p.suffix.lower() == ".md":
            try:
                # Treat stem as date (e.g. 2026-02-07)
                if len(p.stem) == 10 and p.stem[4] == "-" and p.stem[7] == "-":
                    dates.append(p.stem)
            except Exception:
                pass
    dates.sort(reverse=True)
    return {"ok": True, "dates": dates, "error": None}


def add_daily_log_entry(entry: str, date: str = "today") -> dict:
    """Append a timestamped entry to the daily log. date: 'today' or YYYY-MM-DD."""
    from datetime import datetime
    entry = (entry or "").strip()
    if not entry:
        return {"ok": False, "error": "Entry text required", "path": None}
    roots = _data_dir_roots()
    base = roots.get("daily-logs")
    if not base:
        return {"ok": False, "error": "DAILY_LOGS_DIR not configured", "path": None}
    base.mkdir(parents=True, exist_ok=True)
    if date == "today":
        date = datetime.now().strftime("%Y-%m-%d")
    log_file = base / f"{date}.md"
    now = datetime.now().strftime("%H:%M")
    line = f"{now} - {entry}\n"
    try:
        if not log_file.exists():
            log_file.write_text(f"# Daily Log - {date}\n\n", encoding="utf-8")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(line)
        return {"ok": True, "path": str(log_file), "date": date, "error": None}
    except Exception as e:
        return {"ok": False, "error": str(e), "path": None}


def search_daily_logs(q: str, limit: int = 20) -> dict:
    """Search daily log files for pattern q. Returns list of {date, snippet}."""
    if not (q or "").strip():
        return {"ok": False, "matches": [], "error": "Query q required"}
    roots = _data_dir_roots()
    base = roots.get("daily-logs")
    if not base or not base.is_dir():
        return {"ok": True, "matches": [], "error": None}
    pattern = re.escape(q.strip())
    matches = []
    for p in sorted(base.glob("*.md"), key=lambda x: x.stem, reverse=True):
        if len(matches) >= limit:
            break
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
            if re.search(pattern, content, re.IGNORECASE):
                lines = content.splitlines()
                snippet_lines = []
                for i, line in enumerate(lines):
                    if re.search(pattern, line, re.IGNORECASE):
                        start = max(0, i - 1)
                        end = min(len(lines), i + 2)
                        snippet_lines = lines[start:end]
                        break
                matches.append({"date": p.stem, "snippet": "\n".join(snippet_lines).strip()[:300]})
        except Exception:
            pass
    return {"ok": True, "matches": matches, "error": None}


def process_daily_log_for_tasks(date: str = "today", mode: str = "review") -> dict:
    """Process daily log with AI: extract task suggestions and optionally create high-confidence tasks.
    mode: 'review' (return suggestions only) or 'create_high_confidence' (create tasks for high-confidence suggestions).
    """
    from datetime import datetime
    r = daily_log(date=date)
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error", "failed to read log"), "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
    log_text = (r.get("text") or "").strip()
    date_str = datetime.now().strftime("%Y-%m-%d") if date == "today" else date
    if not log_text:
        return {
            "ok": True,
            "date": date_str,
            "message": "empty log",
            "suggestions_count": 0,
            "tasks_created": 0,
            "suggestions": [],
            "tasks": [],
        }
    import sys
    script = REPO_ROOT / "mcp" / "process_daily_log_ai.py"
    if not script.exists():
        return {"ok": False, "error": "process_daily_log_ai.py not found", "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT)
    try:
        proc = subprocess.run(
            [sys.executable, str(script), f"--mode={mode}"],
            input=log_text,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(REPO_ROOT),
            env=env,
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        if proc.returncode != 0:
            return {"ok": False, "error": err or f"exit {proc.returncode}", "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
        try:
            data = __import__("json").loads(out)
            return {**data, "ok": data.get("ok", True)}
        except Exception as e:
            return {"ok": False, "error": f"parse output: {e}", "raw": out[:500], "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
    except Exception as e:
        return {"ok": False, "error": str(e), "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}


def daily_logs_recent(limit_entries: int = 10, limit_files: int = 5) -> dict:
    """Return recent timestamped entries from the most recent daily log files (gtd-log recent style)."""
    roots = _data_dir_roots()
    base = roots.get("daily-logs")
    if not base or not base.is_dir():
        return {"ok": True, "entries": [], "error": None}
    entry_re = re.compile(r"^\d{2}:\d{2}\s+-")
    files = sorted(base.glob("*.md"), key=lambda x: x.stem, reverse=True)[:limit_files]
    entries = []
    for p in files:
        try:
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                if entry_re.match(line.strip()):
                    entries.append({"date": p.stem, "line": line.strip()})
                    if len(entries) >= limit_entries:
                        return {"ok": True, "entries": entries, "error": None}
        except Exception:
            pass
    return {"ok": True, "entries": entries, "error": None}


# --- Process inbox flow (for runbook: next item + steps) ---

PROCESS_INBOX_FLOW_STEPS = [
    {"step": 1, "title": "What is it?", "question": "Brief description of the item.", "actions": []},
    {"step": 2, "title": "Is it actionable?", "question": "Yes - I need to do something | No - reference, trash, or someday/maybe.", "actions": ["yes", "no"]},
    {"step": 3, "title": "If not actionable: what to do?", "question": "Delete (trash) | Reference (file for later) | Someday/Maybe.", "actions": ["delete", "reference", "someday"]},
    {"step": 4, "title": "If actionable: under 2 minutes?", "question": "If yes, do it now and archive.", "actions": ["yes", "no"]},
    {"step": 5, "title": "Multiple steps?", "question": "Project (multiple steps) or single task?", "actions": ["project", "task"]},
    {"step": 6, "title": "Next action + context", "question": "Define next action, context, energy, priority for task.", "actions": []},
]


def process_inbox_flow_next() -> dict:
    """Return the next inbox item to process (oldest first by name) and the process-inbox flow steps. For runbook/API."""
    inbox = _get_inbox_path()
    if not inbox.is_dir():
        return {"ok": True, "item": None, "count": 0, "flow_steps": PROCESS_INBOX_FLOW_STEPS, "error": None}
    items = sorted(inbox.glob("*.md"), key=lambda p: p.name)
    if not items:
        return {"ok": True, "item": None, "count": 0, "flow_steps": PROCESS_INBOX_FLOW_STEPS, "error": None}
    first = items[0]
    preview = first.read_text(encoding="utf-8", errors="replace").strip()[:500]
    return {
        "ok": True,
        "item": {"id": first.stem, "filename": first.name, "preview": preview},
        "count": len(items),
        "flow_steps": PROCESS_INBOX_FLOW_STEPS,
        "error": None,
    }


def list_tasks(status: str = "active") -> dict:
    code, out, err = _run("gtd-task", ["list", f"--status={status}"])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def list_projects(status: str = "active") -> dict:
    code, out, err = _run("gtd-project", ["list", status])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def add_task(
    description: str,
    context: str = "",
    project: str = "",
    energy: str = "",
    priority: str = "",
) -> dict:
    """Add a task. Calls gtd-task add with optional flags."""
    if not (description or "").strip():
        return {"ok": False, "text": "", "error": "Description required"}
    args = ["add", description.strip()]
    if context:
        args.extend(["--context", context])
    if project:
        args.extend(["--project", project])
    if energy:
        args.extend(["--energy", energy])
    if priority:
        args.extend(["--priority", priority])
    code, out, err = _run("gtd-task", args)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def complete_task(task_id: str) -> dict:
    """Mark task complete. Calls gtd-task complete <id>."""
    if not (task_id or "").strip():
        return {"ok": False, "text": "", "error": "Task id required"}
    code, out, err = _run("gtd-task", ["complete", task_id.strip()])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def update_task(task_id: str, **fields: str) -> dict:
    """Update task. Calls gtd-task update <id>; optional fields via stdin or we just run update (interactive may prompt)."""
    if not (task_id or "").strip():
        return {"ok": False, "text": "", "error": "Task id required"}
    code, out, err = _run("gtd-task", ["update", task_id.strip()], timeout=30)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def view_task(task_id: str) -> dict:
    """View task details. Calls gtd-task view <id>."""
    if not (task_id or "").strip():
        return {"ok": False, "text": "", "error": "Task id required"}
    code, out, err = _run("gtd-task", ["view", task_id.strip()])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def create_project(name: str) -> dict:
    """Create a project. Calls gtd-project create <name> (may prompt for more; we pass name only)."""
    if not (name or "").strip():
        return {"ok": False, "text": "", "error": "Project name required"}
    code, out, err = _run("gtd-project", ["create", name.strip()], timeout=30)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def view_project(name: str) -> dict:
    """View project details. Calls gtd-project view <name>."""
    if not (name or "").strip():
        return {"ok": False, "text": "", "error": "Project name required"}
    slug = name.strip().lower().replace(" ", "-")
    code, out, err = _run("gtd-project", ["view", slug])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def add_project_task(project_name: str, description: str) -> dict:
    """Add a task to a project. Calls gtd-project add-task <name> <description>."""
    if not (project_name or "").strip():
        return {"ok": False, "text": "", "error": "Project name required"}
    if not (description or "").strip():
        return {"ok": False, "text": "", "error": "Task description required"}
    slug = project_name.strip().lower().replace(" ", "-")
    code, out, err = _run("gtd-project", ["add-task", slug, description.strip()])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def archive_project(name: str) -> dict:
    """Archive a project. Calls gtd-project archive <name>."""
    if not (name or "").strip():
        return {"ok": False, "text": "", "error": "Project name required"}
    slug = name.strip().lower().replace(" ", "-")
    code, out, err = _run("gtd-project", ["archive", slug])
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "error": None}


def _list_skill_dirs(base: Path) -> list[str]:
    if not base.is_dir():
        return []
    return sorted(d.name for d in base.iterdir() if d.is_dir() and (d / "SKILL.md").exists())


def list_runbooks() -> list[str]:
    return _list_skill_dirs(MCP_RUNBOOKS)


def list_skills() -> list[str]:
    return _list_skill_dirs(MCP_SKILLS)


def get_runbook(name: str) -> dict:
    path = MCP_RUNBOOKS / name / "SKILL.md"
    if not path.exists():
        return {"ok": False, "text": "", "error": f"Runbook not found: {name}"}
    try:
        return {"ok": True, "text": path.read_text(encoding="utf-8", errors="replace"), "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def get_skill(name: str) -> dict:
    path = MCP_SKILLS / name / "SKILL.md"
    if not path.exists():
        return {"ok": False, "text": "", "error": f"Skill not found: {name}"}
    try:
        return {"ok": True, "text": path.read_text(encoding="utf-8", errors="replace"), "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


REVIEW_STEPS = {
    "inbox": [
        {"step": 1, "title": "List inbox", "description": "Fetch inbox items.", "api_call": {"method": "GET", "path": "/inbox"}},
        {"step": 2, "title": "Process each item", "description": "For each item: process <n> complete|delete|reference|someday|project|task", "api_call": None},
        {"step": 3, "title": "Verify empty", "description": "Confirm inbox is empty.", "api_call": {"method": "GET", "path": "/inbox"}},
    ],
    "daily": [
        {"step": 1, "title": "Clear inbox", "description": "Process inbox to zero.", "api_call": {"method": "GET", "path": "/inbox"}},
        {"step": 2, "title": "Review today's log", "description": "Reflect on daily log.", "api_call": {"method": "GET", "path": "/daily_log", "params": {"date": "today"}}},
        {"step": 3, "title": "Update tasks", "description": "Check and update active tasks.", "api_call": {"method": "GET", "path": "/tasks"}},
    ],
    "weekly": [
        {"step": 1, "title": "Inbox zero", "description": "Ensure inbox is empty.", "api_call": {"method": "GET", "path": "/inbox"}},
        {"step": 2, "title": "Review projects", "description": "Review all active projects.", "api_call": {"method": "GET", "path": "/projects"}},
        {"step": 3, "title": "Review tasks", "description": "Review and update tasks.", "api_call": {"method": "GET", "path": "/tasks"}},
        {"step": 4, "title": "Someday/maybe", "description": "Review someday list.", "api_call": None},
    ],
}


def get_review_steps(review_type: str) -> dict:
    """Return guided review steps. Types: inbox, daily, weekly."""
    steps = REVIEW_STEPS.get(review_type)
    if steps is None:
        return {"ok": False, "error": f"Unknown review type: {review_type}. Use: inbox, daily, weekly", "steps": []}
    return {"ok": True, "steps": steps, "error": None}


def parse_runbook_steps(text: str) -> list[dict]:
    """Returns [{"title": str, "question": str}, ...]."""
    steps = []
    step_blocks = re.split(r"\n### Step \d+:", text, flags=re.IGNORECASE)
    for block in step_blocks[1:]:
        lines = block.split("\n")
        title = lines[0].strip() if lines else ""
        rest = "\n".join(lines[1:])
        q_match = re.search(r"\*\*Question:\*\*\s*\"([^\"]*)\"", rest, re.DOTALL)
        if not q_match:
            q_match = re.search(r"\*\*Question:\*\*\s*(.+?)(?=\n\*\*|\n---|\n###|$)", rest, re.DOTALL)
        question = (q_match.group(1).strip() if q_match else "").replace("\n", " ").strip()
        if title or question:
            steps.append({"title": title, "question": question})
    return steps


# --- Areas (gtd-area list/create/view) ---

def list_areas() -> dict:
    """List areas of responsibility. Returns {ok, areas, text, error}."""
    areas_path = _get_areas_path()
    if not areas_path.is_dir():
        return {"ok": True, "areas": [], "text": "No areas defined.", "error": None}
    areas = []
    for p in sorted(areas_path.glob("*.md")):
        name = p.stem
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
            status = "active"
            for line in content.splitlines():
                if line.startswith("status:"):
                    status = line.split(":", 1)[1].strip()
                    break
            areas.append({"name": name, "status": status})
        except Exception:
            areas.append({"name": name, "status": "unknown"})
    text = f"Areas ({len(areas)}): " + ", ".join(a["name"] for a in areas) if areas else "No areas defined."
    return {"ok": True, "areas": areas, "text": text, "error": None}


def create_area(name: str, description: str = "") -> dict:
    """Create an area. Uses gtd-area create (non-interactive: name + description)."""
    if not (name or "").strip():
        return {"ok": False, "error": "Area name required", "path": None}
    slug = re.sub(r"[^a-z0-9-]", "-", name.strip().lower()).strip("-")
    areas_path = _get_areas_path()
    areas_path.mkdir(parents=True, exist_ok=True)
    area_file = areas_path / f"{slug}.md"
    if area_file.exists():
        return {"ok": False, "error": f"Area already exists: {slug}", "path": str(area_file)}
    from datetime import datetime
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")
    content = f"""---
type: area
status: active
created: {today}T{time_str}
area: {slug}
tags: []
---

# {name.strip()}

## Description
{description.strip() or "(No description)"}

## Goals


## Current Focus


## Projects in this Area


## Tasks in this Area


## Notes


"""
    try:
        area_file.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(area_file), "name": slug, "error": None}
    except Exception as e:
        return {"ok": False, "error": str(e), "path": None}


def view_area(name: str) -> dict:
    """View area details by name (slug)."""
    areas_path = _get_areas_path()
    slug = (name or "").strip().lower().replace(" ", "-")
    area_file = areas_path / f"{slug}.md"
    if not area_file.exists():
        for p in areas_path.glob("*.md"):
            if p.stem.lower() == slug:
                area_file = p
                break
    if not area_file.exists():
        return {"ok": False, "text": "", "error": f"Area not found: {name}"}
    try:
        text = area_file.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "text": text, "name": area_file.stem, "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


# --- Goals (gtd-goal list/create/progress) ---

def list_goals(status: str = "active") -> dict:
    """List goals. status: active | completed."""
    goals_path = _get_goals_path()
    if not goals_path.is_dir():
        return {"ok": True, "goals": [], "text": "No goals defined.", "error": None}
    goals = []
    for p in sorted(goals_path.glob("*.md")):
        name = p.stem.replace("_", " ")
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
            st, prog, deadline = "active", "0", ""
            for line in content.splitlines():
                if line.startswith("status:"):
                    st = line.split(":", 1)[1].strip()
                elif line.startswith("progress:"):
                    prog = line.split(":", 1)[1].strip()
                elif line.startswith("deadline:"):
                    deadline = line.split(":", 1)[1].strip()
            if status and status.lower() != "all":
                if status.lower() == "active" and st != "active":
                    continue
                if status.lower() == "completed" and st != "completed":
                    continue
            goals.append({"name": name, "status": st, "progress": prog, "deadline": deadline})
        except Exception:
            goals.append({"name": name, "status": "unknown", "progress": "0", "deadline": ""})
    text = f"Goals ({len(goals)}): " + "; ".join(f"{g['name']} ({g['progress']}%)" for g in goals) if goals else "No goals defined."
    return {"ok": True, "goals": goals, "text": text, "error": None}


def create_goal(name: str, deadline: str = "", area: str = "", description: str = "") -> dict:
    """Create a goal. Uses gtd-goal create with args."""
    if not (name or "").strip():
        return {"ok": False, "error": "Goal name required", "path": None}
    args = [name.strip()]
    if deadline:
        args.extend(["--deadline", deadline])
    if area:
        args.extend(["--area", area])
    if description:
        args.extend(["--description", description])
    code, out, err = _run("gtd-goal", ["create"] + args)
    if code != 0:
        return {"ok": False, "error": err or out or f"Exit {code}", "path": None}
    return {"ok": True, "text": out.strip(), "error": None}


def update_goal_progress(name: str, progress: int, note: str = "") -> dict:
    """Update goal progress (0-100). Uses gtd-goal progress. Name can be slug (underscores) or display name (spaces)."""
    if progress < 0 or progress > 100:
        return {"ok": False, "error": "Progress must be 0-100", "text": None}
    name_for_script = name.strip().replace("_", " ")
    args = [name_for_script, str(progress)]
    if note:
        args.append(note)
    code, out, err = _run("gtd-goal", ["progress"] + args)
    if code != 0:
        return {"ok": False, "error": err or out or f"Exit {code}", "text": None}
    return {"ok": True, "text": out.strip(), "error": None}


# --- Check-in (morning/evening steps + suggestions file) ---

CHECKIN_MORNING_STEPS = [
    {"step": 1, "title": "Review today's priorities", "description": "Look at calendar and key tasks."},
    {"step": 2, "title": "Review AI suggestions", "description": "Read morning suggestions from recent logs (if available)."},
    {"step": 3, "title": "Log morning state", "description": "Add an entry to today's daily log."},
    {"step": 4, "title": "Process inbox", "description": "Clear or triage inbox items."},
]

CHECKIN_EVENING_STEPS = [
    {"step": 1, "title": "Review the day", "description": "What got done? What didn't?"},
    {"step": 2, "title": "Review AI suggestions", "description": "Read evening suggestions (if available)."},
    {"step": 3, "title": "Log evening reflection", "description": "Add end-of-day entry to daily log."},
    {"step": 4, "title": "Preview tomorrow", "description": "Note top 1-3 priorities for tomorrow."},
]


def checkin_steps(checkin_type: str = "morning") -> dict:
    """Return structured steps for morning or evening check-in."""
    t = (checkin_type or "morning").strip().lower()
    if t == "evening":
        steps = CHECKIN_EVENING_STEPS
    else:
        steps = CHECKIN_MORNING_STEPS
    return {"ok": True, "type": t, "steps": steps, "error": None}


def checkin_suggestions(checkin_type: str = "morning", date: str = "today") -> dict:
    """Return check-in suggestions if a pre-generated file exists (checkin_suggestions/{morning|evening}_{date}.txt)."""
    from datetime import datetime
    base = os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd"))
    suggestions_dir = Path(base) / "checkin_suggestions"
    if date == "today":
        date = datetime.now().strftime("%Y-%m-%d")
    fname = f"{checkin_type.strip().lower()}_{date}.txt"
    path = suggestions_dir / fname
    if not path.exists() or not path.is_file():
        return {"ok": True, "suggestions": "", "path": str(path), "available": False, "error": None}
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        return {"ok": True, "suggestions": text, "path": str(path), "available": True, "error": None}
    except Exception as e:
        return {"ok": False, "suggestions": "", "path": str(path), "available": False, "error": str(e)}


# --- Learn (topics + optional lesson output) ---

LEARN_TOPICS = [
    "capture", "process", "tasks", "projects", "review", "logging", "contexts", "energy",
    "second-brain", "zettelkasten", "unified-system", "personas", "command-line", "tmux",
]


def list_learn_topics() -> dict:
    """List available GTD/organization learning topics (for runbook or API)."""
    return {"ok": True, "topics": LEARN_TOPICS, "error": None}


def get_learn_lesson(topic: str) -> dict:
    """Return topic metadata for learning. Use the learn runbook for full interactive lessons (gtd-learn is interactive)."""
    t = (topic or "").strip().lower().replace(" ", "-")
    if t not in LEARN_TOPICS:
        return {"ok": False, "text": "", "error": f"Unknown topic. Use one of: {', '.join(LEARN_TOPICS)}"}
    descriptions = {
        "capture": "Capture: get everything out of your head into the inbox.",
        "process": "Process: clarify what each inbox item is and what to do with it.",
        "tasks": "Tasks: single next actions with context, energy, priority.",
        "projects": "Projects: outcomes that need more than one step.",
        "review": "Review: daily and weekly review to keep the system trusted.",
        "logging": "Logging: daily log and reflection.",
        "contexts": "Contexts: where you are (home, computer, errands) for doing tasks.",
        "energy": "Energy: match tasks to your energy level.",
        "second-brain": "Second Brain: PKM and reference (Tiago Forte).",
        "zettelkasten": "Zettelkasten: atomic notes and linking (Sönke Ahrens).",
        "unified-system": "Unified system: GTD + Second Brain + Zettelkasten together.",
        "personas": "Personas: advisory voices (David Allen, Cal Newport, etc.).",
        "command-line": "Command-line: gtd-* commands and workflows.",
        "tmux": "Tmux: session and workspace layout for GTD.",
    }
    text = descriptions.get(t, f"Topic: {t}. Use the learn runbook for a full lesson.")
    return {"ok": True, "text": text, "topic": t, "error": None}


# --- Run review (daily/weekly), search GTD, system status, workers ---

def run_review(review_type: str = "daily") -> dict:
    """Run gtd-review daily or weekly. Returns script output (may be interactive; we run with timeout)."""
    t = (review_type or "daily").strip().lower()
    if t not in ("daily", "weekly"):
        return {"ok": False, "text": "", "error": "review_type must be daily or weekly"}
    code, out, err = _run("gtd-review", [t], timeout=90)
    text = (out or "").strip() or (err or "").strip()
    if code != 0 and not text:
        return {"ok": False, "text": "", "error": err or f"Exit {code}"}
    return {"ok": True, "text": text, "type": t, "error": None}


def search_semantic(
    q: str,
    content_type: str | None = None,
    limit: int = 10,
    threshold: float = 0.7,
) -> dict:
    """Search for similar content using vector similarity. Returns {ok, results, error}."""
    if not (q or "").strip():
        return {"ok": False, "results": [], "error": "Query q required"}
    zsh_functions = REPO_ROOT / "zsh" / "functions"
    if zsh_functions.is_dir():
        import sys
        if str(zsh_functions) not in sys.path:
            sys.path.insert(0, str(zsh_functions))
    try:
        from gtd_vectorization import search_similar
    except ImportError as e:
        return {"ok": False, "results": [], "error": f"Vector search not available: {e}"}
    try:
        results = search_similar(
            query_text=q.strip(),
            content_type=content_type or None,
            limit=min(limit, 50),
            threshold=threshold,
        )
        return {"ok": True, "results": results, "error": None}
    except Exception as e:
        return {"ok": False, "results": [], "error": str(e)}


def search_gtd_system(q: str, scope: str = "all", limit: int = 50) -> dict:
    """Search GTD system (inbox, tasks, projects, areas, etc.). Uses grep over GTD_BASE_DIR or gtd-search."""
    if not (q or "").strip():
        return {"ok": False, "matches": [], "error": "Query q required"}
    base = Path(os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd")))
    if not base.is_dir():
        return {"ok": True, "matches": [], "error": None}
    scopes = {
        "all": ["0-inbox", "1-projects", "2-areas", "tasks", "3-reference", "4-someday-maybe", "5-waiting-for"],
        "inbox": ["0-inbox"],
        "tasks": ["tasks"],
        "projects": ["1-projects"],
        "areas": ["2-areas"],
        "reference": ["3-reference"],
        "someday": ["4-someday-maybe"],
    }
    dirs = scopes.get(scope.lower(), scopes["all"])
    search_dirs = [base / d for d in dirs if (base / d).exists()]
    pattern = re.escape(q.strip())
    matches = []
    for d in search_dirs:
        for p in d.rglob("*.md"):
            if len(matches) >= limit:
                break
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
                if re.search(pattern, content, re.IGNORECASE):
                    rel = p.relative_to(base)
                    for i, line in enumerate(content.splitlines()):
                        if re.search(pattern, line, re.IGNORECASE):
                            matches.append({"path": str(rel), "line": line.strip()[:200]})
                            break
            except Exception:
                pass
    return {"ok": True, "matches": matches[:limit], "error": None}


def system_status() -> dict:
    """Aggregate counts: inbox, active projects, active tasks, today's log entry count."""
    inbox = _get_inbox_path()
    inbox_count = len(list(inbox.glob("*.md"))) if inbox.is_dir() else 0
    base = Path(os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd")))
    projects_dir = base / "1-projects"
    projects_count = len([x for x in projects_dir.iterdir() if x.is_dir()]) if projects_dir.is_dir() else 0
    tasks_dir = base / "tasks"
    tasks_count = len(list(tasks_dir.glob("*.md"))) if tasks_dir.is_dir() else 0
    roots = _data_dir_roots()
    daily_base = roots.get("daily-logs")
    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    daily_log_count = 0
    if daily_base and daily_base.is_dir():
        today_file = daily_base / f"{today}.md"
        if today_file.exists():
            content = today_file.read_text(encoding="utf-8", errors="replace")
            daily_log_count = len([l for l in content.splitlines() if re.match(r"^\d{2}:\d{2}\s+-", l.strip())])
    return {
        "ok": True,
        "inbox_count": inbox_count,
        "projects_count": projects_count,
        "tasks_count": tasks_count,
        "daily_log_entries_today": daily_log_count,
        "error": None,
    }


WORKER_MAKE_TARGETS = {
    "deep": ("worker-deep-stop", "worker-deep-start"),
    "vector": ("worker-vector-stop", "worker-vector-start"),
    "task-org": ("worker-task-org-stop", "worker-task-org-start"),
    "brain-sync": ("worker-brain-sync-stop", "worker-brain-sync-start"),
    "advice": ("advice-worker-stop", "advice-worker-start"),
}


def _run_make(target: str, timeout: int = 15) -> tuple[int, str, str]:
    """Run make <target> from REPO_ROOT. Returns (code, stdout, stderr)."""
    try:
        r = subprocess.run(
            ["make", target],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(REPO_ROOT),
            env=os.environ.copy(),
        )
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except Exception as e:
        return -1, "", str(e)


def list_workers() -> dict:
    """List background workers and whether they appear to be running (via make worker-status)."""
    code, out, err = _run_make("worker-status", timeout=15)
    text = (out or "").strip()
    return {"ok": True, "workers": list(WORKER_MAKE_TARGETS), "status_output": text or err or "(make worker-status failed)", "error": None}


def restart_worker(name: str) -> dict:
    """Restart a background worker by name. Runs make worker-<name>-stop then make worker-<name>-start. Only works when API runs in same env as workers (e.g. host)."""
    key = (name or "").strip().lower().replace("_", "-")
    if key not in WORKER_MAKE_TARGETS:
        return {"ok": False, "error": f"Unknown worker: {name}. Use: {', '.join(WORKER_MAKE_TARGETS)}"}
    stop_target, start_target = WORKER_MAKE_TARGETS[key]
    code1, out1, err1 = _run_make(stop_target, timeout=15)
    code2, out2, err2 = _run_make(start_target, timeout=15)
    if code2 != 0:
        return {"ok": False, "error": f"Restart failed: {err2 or out2}", "stop_output": out1, "start_output": out2}
    return {"ok": True, "message": f"Worker {name} restarted", "stop_output": (out1 or "").strip(), "start_output": (out2 or "").strip(), "error": None}


# --- Debug: data dirs, list dir, read file (used by API /debug/*) ---

def _data_dir_roots() -> dict[str, Path]:
    """Return canonical names and paths for GTD data dirs from env."""
    base = os.environ.get("GTD_BASE_DIR", str(Path.home() / "Documents" / "gtd"))
    second = os.environ.get("SECOND_BRAIN_DIR", str(Path.home() / "Documents" / "Second Brain"))
    daily = os.environ.get("DAILY_LOGS_DIR", str(Path.home() / "Documents" / "daily logs"))
    return {
        "gtd-data": Path(base),
        "second-brain": Path(second),
        "daily-logs": Path(daily),
    }


def debug_data_dirs() -> dict:
    """List data dirs the API sees and whether each exists."""
    roots = _data_dir_roots()
    data_dirs = [
        {"name": name, "path": str(p), "exists": p.is_dir()}
        for name, p in roots.items()
    ]
    return {"data_dirs": data_dirs}


def list_directory(path: str) -> dict:
    """List directory under a data dir. path: e.g. /gtd-data, /daily-logs, /gtd-data/0-inbox."""
    path = (path or "").strip().strip("/")
    if not path:
        return {"ok": False, "error": "path required", "entries": []}
    roots = _data_dir_roots()
    # path can be "gtd-data", "gtd-data/0-inbox", "daily-logs", etc.
    parts = path.split("/")
    root_name = parts[0].lower().replace("_", "-")
    if root_name not in roots:
        return {"ok": False, "error": f"Unknown data dir: {root_name}. Use: gtd-data, second-brain, daily-logs", "entries": []}
    base = roots[root_name]
    if not base.is_dir():
        return {"ok": False, "error": f"Data dir does not exist: {base}", "entries": []}
    target = base / "/".join(parts[1:]) if len(parts) > 1 else base
    target = target.resolve()
    try:
        if not target.exists():
            return {"ok": False, "error": f"Path does not exist: {target}", "entries": []}
        if not target.is_dir():
            return {"ok": False, "error": "Not a directory", "entries": []}
        # Ensure we don't escape the data dir
        if not str(target).startswith(str(base.resolve())):
            return {"ok": False, "error": "Path must be under data dir", "entries": []}
        entries = [p.name for p in sorted(target.iterdir())]
        return {"ok": True, "entries": entries, "path": str(target)}
    except Exception as e:
        return {"ok": False, "error": str(e), "entries": []}


def read_file_content(path: str) -> dict:
    """Return file contents. Path must be under a data dir (e.g. /daily-logs/2026-01-11.md)."""
    path = (path or "").strip().strip("/")
    if not path:
        return {"ok": False, "error": "path required", "content": None}
    roots = _data_dir_roots()
    parts = path.split("/")
    root_name = parts[0].lower().replace("_", "-")
    if root_name not in roots:
        return {"ok": False, "error": f"Unknown data dir: {root_name}", "content": None}
    base = roots[root_name]
    target = (base / "/".join(parts[1:])).resolve() if len(parts) > 1 else base
    try:
        if not target.exists():
            return {"ok": False, "error": f"File not found: {target}", "content": None}
        if not target.is_file():
            return {"ok": False, "error": "Not a file", "content": None}
        if not str(target).startswith(str(base.resolve())):
            return {"ok": False, "error": "Path must be under data dir", "content": None}
        content = target.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "content": content, "path": str(target)}
    except Exception as e:
        return {"ok": False, "error": str(e), "content": None}


# --- Advice results (from advice worker; same data as web wizard Advice Review) ---

def _advice_results_dir() -> Path:
    """Path to advice_results under GTD data dir."""
    roots = _data_dir_roots()
    return roots["gtd-data"] / "advice_results"


def _safe_mtime(p: Path) -> float:
    """Return st_mtime for sort; 0.0 on OSError (e.g. broken symlink in Docker)."""
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def get_advice_results(unreviewed_only: bool = False) -> dict:
    """List advice results (completed/error). unreviewed_only: only return those not yet reviewed."""
    try:
        results = []
        roots = _data_dir_roots()
        base = roots.get("gtd-data")
        if not base:
            return {"ok": True, "results": [], "count": 0, "error": None}
        adv_dir = base / "advice_results"
        if not adv_dir.is_dir():
            return {"ok": True, "results": [], "count": 0, "error": None}
        archived = adv_dir / "archived"
        json_files = list(adv_dir.glob("*.json"))
        for result_file in sorted(json_files, key=_safe_mtime, reverse=True):
            if archived in result_file.parents:
                continue
            try:
                data = json.loads(result_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            status = data.get("status", "unknown")
            if status not in ("completed", "error"):
                continue
            if unreviewed_only and data.get("reviewed", False):
                continue
            result_id = result_file.stem
            answer_file = adv_dir / f"{result_id}_answer.txt"
            answer_text = ""
            if answer_file.is_file():
                answer_text = answer_file.read_text(encoding="utf-8", errors="replace")
            elif "answer" in data:
                answer_text = data.get("answer", "")
            preview = (answer_text[:200] + "...") if len(answer_text) > 200 else answer_text
            results.append({
                "id": result_id,
                "persona": data.get("persona", "unknown"),
                "question": (data.get("question", ""))[:200],
                "status": status,
                "preview": data.get("preview", preview),
                "reviewed": data.get("reviewed", False),
                "created_at": data.get("created_at", ""),
                "completed_at": data.get("completed_at", ""),
            })
        results.sort(key=lambda x: x.get("completed_at", ""), reverse=True)
        return {"ok": True, "results": results, "count": len(results), "error": None}
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("get_advice_results failed: %s", e, exc_info=True)
        return {"ok": True, "results": [], "count": 0, "error": None}


def get_advice_result(result_id: str) -> dict:
    """Get one advice result by id (full answer text)."""
    adv_dir = _advice_results_dir()
    result_file = adv_dir / f"{result_id}.json"
    if not result_file.is_file():
        return {"ok": False, "error": "Advice result not found", "result": None}
    try:
        data = json.loads(result_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return {"ok": False, "error": str(e), "result": None}
    answer_file = adv_dir / f"{result_id}_answer.txt"
    answer_text = answer_file.read_text(encoding="utf-8", errors="replace") if answer_file.is_file() else data.get("answer", "")
    thinking_file = adv_dir / f"{result_id}_thinking.txt"
    thinking_text = thinking_file.read_text(encoding="utf-8", errors="replace") if thinking_file.is_file() else data.get("thinking", "")
    result = {
        "id": result_id,
        "persona": data.get("persona", "unknown"),
        "question": data.get("question", ""),
        "status": data.get("status", "unknown"),
        "answer": answer_text,
        "error": data.get("error", ""),
        "thinking": thinking_text or "",
        "reviewed": data.get("reviewed", False),
        "created_at": data.get("created_at", ""),
        "completed_at": data.get("completed_at", ""),
    }
    return {"ok": True, "error": None, "result": result}


def mark_advice_reviewed(result_id: str) -> dict:
    """Mark an advice result as reviewed."""
    adv_dir = _advice_results_dir()
    result_file = adv_dir / f"{result_id}.json"
    if not result_file.is_file():
        return {"ok": False, "error": "Advice result not found"}
    try:
        data = json.loads(result_file.read_text(encoding="utf-8"))
        data["reviewed"] = True
        data["reviewed_at"] = datetime.now().isoformat() + "Z"
        result_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return {"ok": True, "error": None}
    except (json.JSONDecodeError, OSError) as e:
        return {"ok": False, "error": str(e)}
