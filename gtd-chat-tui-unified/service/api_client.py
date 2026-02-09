"""
HTTP client for GTD Organization System API.
Uses config.GTD_API_URL (default http://127.0.0.1:8765); set GTD_API_URL= to use script wrappers.
"""
import json
import urllib.parse
import urllib.error
import urllib.request
from typing import Any

TIMEOUT = 60


def _base() -> str | None:
    from config import GTD_API_URL
    return GTD_API_URL


def _get(path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
    base = _base()
    if not base:
        raise ValueError("GTD_API_URL not set")
    url = f"{base}{path}"
    if params:
        q = "&".join(f"{k}={urllib.parse.quote(str(v), safe='/')}" for k, v in params.items())
        url = f"{url}?{q}"
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.reason
        try:
            body = e.read().decode()
            data = json.loads(body)
            detail = data.get("detail", detail)
            if isinstance(detail, list):
                detail = "; ".join(str(x) for x in detail)
        except Exception:
            pass
        raise ValueError(detail) from e


def _post(path: str, body: dict[str, Any]) -> dict[str, Any]:
    base = _base()
    if not base:
        raise ValueError("GTD_API_URL not set")
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{base}{path}",
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.reason
        try:
            body_bytes = e.read().decode()
            data = json.loads(body_bytes)
            detail = data.get("detail", detail)
            if isinstance(detail, list):
                detail = "; ".join(str(x) for x in detail)
        except Exception:
            pass
        raise ValueError(detail) from e


def use_api() -> bool:
    return bool(_base())


# --- API calls (raise on HTTP error; return same shape as script wrappers where possible) ---

def api_capture(description: str) -> dict:
    r = _post("/capture", {"description": description})
    return {"ok": True, "path": r.get("path"), "error": r.get("error"), "output": r.get("output", "")}


def api_what_now() -> dict:
    return _get("/what_now")


def api_dashboard() -> dict:
    return _get("/dashboard")


def api_inbox() -> dict:
    r = _get("/inbox")
    return {"ok": True, "items": r.get("items", []), "text": r.get("text", ""), "error": None}


def api_daily_log(date: str = "today") -> dict:
    return _get("/daily_log", {"date": date})


def api_process_daily_log(date: str = "today", mode: str = "review") -> dict:
    """Process daily log with AI: extract suggestions and optionally create high-confidence tasks.
    mode: 'review' (suggestions only) or 'create_high_confidence'."""
    return _post("/daily_log/process", {"date": date, "mode": mode})


def api_add_daily_log_entry(entry: str) -> dict:
    """Append an entry to today's daily log. Returns {ok, error}. Tries /daily_log (core API) then /api/daily-log (web backend)."""
    entry = (entry or "").strip()
    if not entry:
        return {"ok": False, "error": "No entry text to add."}
    last_err = None
    for path in ["/daily_log", "/api/daily-log"]:
        try:
            r = _post(path, {"entry": entry})
            return {"ok": True, "error": None, **{k: v for k, v in (r or {}).items() if k in ("path", "text")}}
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode()
                detail = json.loads(body).get("detail", body[:200]) if body else f"{e.code} {e.reason}"
            except Exception:
                detail = f"{e.code} {e.reason}"
            last_err = f"{path}: {e.code} {detail}"
            if e.code in (404, 405):
                continue  # Try next path (web backend uses /api/daily-log)
            return {"ok": False, "error": detail}
        except Exception as e:
            last_err = str(e)
            return {"ok": False, "error": str(e)}
    return {"ok": False, "error": f"Adding to daily log failed ({last_err or 'both paths returned 404/405'})."}


def api_list_tasks(status: str = "active") -> dict:
    return _get("/tasks", {"status": status})


def api_list_projects(status: str = "active") -> dict:
    return _get("/projects", {"status": status})


def api_list_runbooks() -> list[str]:
    r = _get("/runbooks")
    return r.get("runbooks", [])


def api_list_skills() -> list[str]:
    r = _get("/skills")
    return r.get("skills", [])


def api_get_runbook(name: str) -> dict:
    return _get(f"/runbooks/{name}")


def api_get_runbook_steps(name: str) -> list[tuple[str, str]]:
    r = _get(f"/runbooks/{name}/steps")
    steps = r.get("steps", [])
    return [(s["title"], s["question"]) for s in steps]


def api_get_skill(name: str) -> dict:
    return _get(f"/skills/{name}")


# --- Debug: data dirs, list dir, view file (container paths) ---

def api_debug_data_dirs() -> dict:
    """List data dirs the API sees and whether each exists. Use to confirm mounts."""
    return _get("/debug/data_dirs")


def api_debug_ls(path: str) -> dict:
    """List directory under a data dir (e.g. /daily-logs, /gtd-data). Path must be under GTD_BASE_DIR, SECOND_BRAIN_DIR, or DAILY_LOGS_DIR."""
    return _get("/debug/ls", {"path": path})


def api_debug_file(path: str) -> dict:
    """Return file contents. Path must be under a data dir (e.g. /daily-logs/2026-01-11.md)."""
    return _get("/debug/file", {"path": path})


# --- Process inbox (requires GTD API with POST /inbox/{id}/process) ---

def api_process_inbox_item(item_id: str, action: str, **params: Any) -> dict:
    """Process inbox item. item_id: 1-based index or filename. Actions: delete, reference, someday, complete, project, task.
    Returns {ok, error, result}. 404 means the endpoint is not yet implemented."""
    base = _base()
    if not base:
        return {"ok": False, "error": "GTD_API_URL not set", "result": None}
    body: dict[str, Any] = {"action": action, **params}
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{base}/inbox/{urllib.parse.quote(str(item_id), safe='')}/process",
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            out = json.loads(r.read().decode())
            return {"ok": True, "error": None, "result": out.get("result"), "path": out.get("path")}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": False, "error": "Process inbox requires GTD API update (POST /inbox/{id}/process). Coming soon.", "result": None}
        try:
            detail = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            detail = f"{e.code} {e.reason}"
        return {"ok": False, "error": detail, "result": None}
    except Exception as e:
        return {"ok": False, "error": str(e), "result": None}


# --- Advice results (from advice worker; list/view/mark reviewed) ---

def api_get_advice_results(unreviewed_only: bool = True) -> dict:
    """List advice results (completed/error). unreviewed_only: only those not yet reviewed.
    Returns {ok, results, count, error}. Requires GTD API (GET /advice-results)."""
    try:
        r = _get("/advice-results", {"unreviewed_only": "true" if unreviewed_only else "false"})
        return {"ok": True, "results": r.get("results", []), "count": r.get("count", 0), "error": None}
    except Exception as e:
        return {"ok": False, "results": [], "count": 0, "error": str(e)}


def api_get_advice_result(result_id: str) -> dict:
    """Get one advice result by id (full answer). Returns {ok, result, error}."""
    try:
        r = _get(f"/advice-results/{urllib.parse.quote(str(result_id), safe='')}")
        return {"ok": True, "result": r, "error": None}
    except Exception as e:
        return {"ok": False, "result": None, "error": str(e)}


def api_mark_advice_reviewed(result_id: str) -> dict:
    """Mark an advice result as reviewed. Returns {ok, error}."""
    try:
        _post(f"/advice-results/{urllib.parse.quote(str(result_id), safe='')}/review", {})
        return {"ok": True, "error": None}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# --- Guided review steps (requires GTD API with GET /review/steps) ---

def api_review_steps(review_type: str) -> dict:
    """Get guided review steps. review_type: inbox, daily, weekly. Returns {ok, steps, error}.
    404 means the endpoint is not yet implemented."""
    base = _base()
    if not base:
        return {"ok": False, "steps": [], "error": "GTD_API_URL not set"}
    try:
        r = _get("/review/steps", {"review_type": review_type})
        steps = r.get("steps", [])
        return {"ok": True, "steps": steps, "error": None}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": False, "steps": [], "error": "Guided review requires GTD API update (GET /review/steps). Coming soon."}
        try:
            detail = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            detail = f"{e.code} {e.reason}"
        return {"ok": False, "steps": [], "error": detail}
    except Exception as e:
        return {"ok": False, "steps": [], "error": str(e)}
