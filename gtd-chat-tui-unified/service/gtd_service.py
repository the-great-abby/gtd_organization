"""
GTD service: uses GTD API when GTD_API_URL is set, else wraps gtd-organization-system bin scripts.
"""
import json
import os
import subprocess
from pathlib import Path
import urllib.error

from config import GTD_REPO_ROOT, bin_path, GTD_API_URL

def _use_api() -> bool:
    return bool(GTD_API_URL)

def _api_err(e: Exception) -> dict:
    msg = str(e)
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode()
            msg = f"{e.code} {body[:200]}"
        except Exception:
            msg = f"{e.code} {e.reason}"
    return {"ok": False, "error": msg}

MCP_RUNBOOKS = GTD_REPO_ROOT / "mcp" / "runbooks"
MCP_SKILLS = GTD_REPO_ROOT / "mcp" / "skills"


def _run_script(
    script_name: str,
    args: list[str],
    stdin: str | None = None,
    env_extra: dict | None = None,
    timeout: int = 60,
) -> tuple[int, str, str]:
    script = bin_path(script_name)
    if not script.exists():
        return 1, "", f"Script not found: {script}"
    env = os.environ.copy()
    bin_dir = str(GTD_REPO_ROOT / "bin")
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    if env_extra:
        env.update(env_extra)
    cmd = ["/bin/bash", str(script)] + args
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(GTD_REPO_ROOT),
            env=env,
            input=stdin,
        )
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except Exception as e:
        return -1, "", str(e)


def capture(description: str, base_dir: str | None = None) -> dict:
    """
    Add item to inbox. Uses API if GTD_API_URL set, else gtd-capture.
    Returns { "ok": bool, "path": str | None, "error": str | None, "output": str }.
    """
    if not description or not description.strip():
        return {"ok": False, "path": None, "error": "Empty description", "output": ""}
    if _use_api():
        try:
            from . import api_client
            r = api_client.api_capture(description.strip())
            return r
        except Exception as e:
            return {"ok": False, "path": None, "error": str(e), "output": ""}
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-capture", [description.strip()], env_extra=env_extra or None)
    combined = (out + "\n" + err).strip()
    if code != 0:
        return {"ok": False, "path": None, "error": err or f"Exit code {code}", "output": combined}
    path = None
    for line in (out or "").splitlines():
        if "inbox:" in line.lower() or ".md" in line:
            part = line.split(":", 1)[-1].strip()
            if part.endswith(".md") and "/" in part:
                path = part
                break
    return {"ok": True, "path": path, "error": None, "output": combined}


def what_now(base_dir: str | None = None) -> dict | str:
    """Get "what should I do now?". Uses API if GTD_API_URL set, else gtd-now --plain."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_what_now()
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}
    args = ["--plain"]
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-now", args, env_extra=env_extra or None)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit code {code}"}
    return {"ok": True, "text": text, "error": None}


def dashboard(base_dir: str | None = None) -> dict:
    """Command-center summary. Uses API if GTD_API_URL set, else gtd-dashboard --plain."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_dashboard()
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}
    args = ["--plain"]
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-dashboard", args, env_extra=env_extra or None)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit code {code}"}
    return {"ok": True, "text": text, "error": None}


def daily_log(date: str = "today", base_dir: str | None = None) -> dict:
    """Get daily log content. Uses API if GTD_API_URL set, else gtd-log."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_daily_log(date=date)
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode()
                detail = json.loads(body).get("detail", body[:300])
                if isinstance(detail, list):
                    detail = detail[0] if detail else str(e)
                elif not isinstance(detail, str):
                    detail = str(e)
            except Exception:
                detail = f"{e.code} {e.reason}"
            return {"ok": False, "text": "", "error": detail}
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}
    args = [] if date == "today" else ["view", date]
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-log", args, env_extra=env_extra or None)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "text": text, "error": err or f"Exit code {code}"}
    return {"ok": True, "text": text, "error": None}


def process_daily_log_for_tasks(date: str = "today", mode: str = "review") -> dict:
    """Process daily log with AI: extract task suggestions; optionally create high-confidence tasks.
    mode: 'review' (suggestions only) or 'create_high_confidence'. Requires GTD API."""
    if not _use_api():
        return {"ok": False, "error": "Process daily log requires GTD API. Set GTD_API_URL.", "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}
    try:
        from . import api_client
        return api_client.api_process_daily_log(date=date, mode=mode)
    except Exception as e:
        return {"ok": False, "error": str(e), "suggestions_count": 0, "tasks_created": 0, "suggestions": [], "tasks": []}


def add_daily_log_entry(entry: str, base_dir: str | None = None) -> dict:
    """Append an entry to today's daily log. Uses API if GTD_API_URL set (POST /daily_log), else gtd-log add."""
    entry = (entry or "").strip()
    if not entry:
        return {"ok": False, "error": "No entry text to add."}
    if _use_api():
        try:
            from . import api_client
            return api_client.api_add_daily_log_entry(entry)
        except Exception as e:
            return {"ok": False, "error": str(e)}
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-log", ["add", entry], env_extra=env_extra or None)
    text = (out or "").strip()
    if code != 0:
        return {"ok": False, "error": err or text or f"Exit code {code}"}
    return {"ok": True, "error": None}


def review_daily(base_dir: str | None = None) -> dict:
    """Run daily review. May prompt in script; we show output (timeout 90s)."""
    args = ["daily"]
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-review", args, env_extra=env_extra or None, timeout=90)
    text = (out or "").strip()
    if code not in (0, -1):
        return {"ok": False, "text": text, "error": err or f"Exit code {code}"}
    return {"ok": True, "text": text or "(no output)", "error": None}


def review_weekly(base_dir: str | None = None) -> dict:
    """Run weekly review. May prompt in script; we show output (timeout 120s)."""
    args = ["weekly"]
    env_extra = {}
    if base_dir:
        env_extra["GTD_BASE_DIR"] = base_dir
    code, out, err = _run_script("gtd-review", args, env_extra=env_extra or None, timeout=120)
    text = (out or "").strip()
    if code not in (0, -1):
        return {"ok": False, "text": text, "error": err or f"Exit code {code}"}
    return {"ok": True, "text": text or "(no output)", "error": None}


def list_tasks(status: str = "active", base_dir: str | None = None) -> dict:
    """List tasks. Requires GTD API (GTD_API_URL). Returns {ok, text, error}."""
    if not _use_api():
        return {"ok": False, "text": "", "error": "Tasks require GTD API. Set GTD_API_URL (e.g. http://127.0.0.1:8765)."}
    try:
        from . import api_client
        return api_client.api_list_tasks(status=status)
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def list_projects(status: str = "active", base_dir: str | None = None) -> dict:
    """List projects. Requires GTD API (GTD_API_URL). Returns {ok, text, error}."""
    if not _use_api():
        return {"ok": False, "text": "", "error": "Projects require GTD API. Set GTD_API_URL (e.g. http://127.0.0.1:8765)."}
    try:
        from . import api_client
        return api_client.api_list_projects(status=status)
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def process_inbox_item(item_id: str, action: str, **params) -> dict:
    """Process inbox item (complete, delete, reference, someday, project, task). Requires GTD API with POST /inbox/{id}/process."""
    if not _use_api():
        return {"ok": False, "error": "Process inbox requires GTD API. Set GTD_API_URL.", "result": None}
    try:
        from . import api_client
        return api_client.api_process_inbox_item(item_id, action, **params)
    except Exception as e:
        return {"ok": False, "error": str(e), "result": None}


def get_review_steps(review_type: str) -> dict:
    """Get guided review steps (inbox, daily, weekly). Requires GTD API with GET /review/steps."""
    if not _use_api():
        return {"ok": False, "steps": [], "error": "Guided review requires GTD API. Set GTD_API_URL."}
    try:
        from . import api_client
        return api_client.api_review_steps(review_type)
    except Exception as e:
        return {"ok": False, "steps": [], "error": str(e)}


def list_inbox(base_dir: str | None = None) -> dict:
    """List inbox items. Uses API if GTD_API_URL set, else reads repo config + inbox dir."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_inbox()
        except Exception as e:
            return {"ok": True, "items": [], "text": f"API error: {e}", "error": str(e)}
    config_path = GTD_REPO_ROOT / "zsh" / ".gtd_config"
    cmd = [
        "/bin/bash", "-c",
        f"source \"{config_path}\" 2>/dev/null || true; "
        "echo \"${GTD_BASE_DIR:-$HOME/Documents/gtd}/${GTD_INBOX_DIR:-0-inbox}\""
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, env=os.environ, cwd=str(GTD_REPO_ROOT))
        dir_path = (r.stdout or "").strip() or str(Path.home() / "Documents" / "gtd" / "0-inbox")
    except Exception:
        dir_path = str(Path.home() / "Documents" / "gtd" / "0-inbox")
    inbox = Path(dir_path)
    if not inbox.is_dir():
        return {"ok": True, "items": [], "text": "(inbox dir not found)", "error": None}
    items = sorted(inbox.glob("*.md"), key=lambda p: p.name, reverse=True)
    lines = [f"  {p.name}" for p in items[:50]]
    text = f"Inbox ({len(items)} items):\n" + "\n".join(lines) if lines else "Inbox (empty)"
    return {"ok": True, "items": [p.name for p in items], "text": text, "error": None}


def _list_skill_dirs(base: Path) -> list[str]:
    """List directory names under base that contain SKILL.md."""
    if not base.is_dir():
        return []
    names = []
    for d in base.iterdir():
        if d.is_dir() and (d / "SKILL.md").exists():
            names.append(d.name)
    return sorted(names)


def list_runbooks() -> list[str]:
    """Runbook names. Uses API if GTD_API_URL set, else mcp/runbooks dirs."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_list_runbooks()
        except Exception:
            return []
    return _list_skill_dirs(MCP_RUNBOOKS)


def list_skills() -> list[str]:
    """Skill names. Uses API if GTD_API_URL set, else mcp/skills dirs."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_list_skills()
        except Exception:
            return []
    return _list_skill_dirs(MCP_SKILLS)


def get_runbook_content(name: str) -> dict:
    """Runbook SKILL.md. Uses API if GTD_API_URL set, else reads file."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_get_runbook(name)
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}
    path = MCP_RUNBOOKS / name / "SKILL.md"
    if not path.exists():
        return {"ok": False, "text": "", "error": f"Runbook not found: {name}"}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "text": text, "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def get_skill_content(name: str) -> dict:
    """Skill SKILL.md. Uses API if GTD_API_URL set, else reads file."""
    if _use_api():
        try:
            from . import api_client
            return api_client.api_get_skill(name)
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}
    path = MCP_SKILLS / name / "SKILL.md"
    if not path.exists():
        return {"ok": False, "text": "", "error": f"Skill not found: {name}"}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "text": text, "error": None}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e)}


def parse_runbook_steps(text: str) -> list[tuple[str, str]]:
    """Parse SKILL.md for interactive steps. Returns [(step_title, question), ...].
    Looks for ### Step N: Title and **Question:** \"...\" """
    import re
    steps: list[tuple[str, str]] = []
    step_blocks = re.split(r"\n### Step \d+:", text, flags=re.IGNORECASE)
    for block in step_blocks[1:]:
        lines = block.split("\n")
        title = lines[0].strip() if lines else ""
        rest = "\n".join(lines[1:])
        # Extract **Question:** "..." - allow multi-line quoted string
        q_match = re.search(r"\*\*Question:\*\*\s*\"([^\"]*)\"", rest, re.DOTALL)
        if not q_match:
            q_match = re.search(r"\*\*Question:\*\*\s*(.+?)(?=\n\*\*|\n---|\n###|$)", rest, re.DOTALL)
        question = (q_match.group(1).strip() if q_match else "").strip()
        if title or question:
            steps.append((title, question))
    return steps


def debug_data_dirs() -> dict:
    """List data dirs the API sees (and whether each exists). Only when GTD_API_URL is set."""
    if not _use_api():
        return {"ok": False, "data_dirs": [], "error": "Debug commands require GTD API. Set GTD_API_URL (e.g. http://gtd-api:8765)."}
    try:
        from . import api_client
        return api_client.api_debug_data_dirs()
    except Exception as e:
        return _api_err(e)


def debug_ls(path: str) -> dict:
    """List directory under a data dir. Only when GTD_API_URL is set. Path: e.g. /daily-logs, /gtd-data."""
    if not _use_api():
        return {"ok": False, "error": "Debug commands require GTD API. Set GTD_API_URL."}
    if not (path or "").strip():
        return {"ok": False, "error": "Usage: /debug ls <path> (e.g. /daily-logs, /gtd-data)"}
    try:
        from . import api_client
        return api_client.api_debug_ls(path.strip())
    except Exception as e:
        return _api_err(e)


def debug_file(path: str) -> dict:
    """View file contents. Only when GTD_API_URL is set. Path: e.g. /daily-logs/2026-01-11.md."""
    if not _use_api():
        return {"ok": False, "error": "Debug commands require GTD API. Set GTD_API_URL."}
    if not (path or "").strip():
        return {"ok": False, "error": "Usage: /debug file <path> (e.g. /daily-logs/2026-01-11.md)"}
    try:
        from . import api_client
        return api_client.api_debug_file(path.strip())
    except Exception as e:
        return _api_err(e)
