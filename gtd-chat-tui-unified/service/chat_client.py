"""
Client for the chat API (service/chat_server). When CHAT_API_URL is set, the TUI
sends unknown-command prompts here instead of calling Ollama in-process.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from config import CHAT_API_URL, CHAT_COMPLETE_TIMEOUT


def use_chat_api() -> bool:
    return bool(CHAT_API_URL)


def trigger_ponder() -> dict:
    """POST to CHAT_API_URL/ponder to start a ponder cycle on demand. Returns {ok, message} or error."""
    if not CHAT_API_URL:
        return {"ok": False, "message": "CHAT_API_URL not set"}
    url = f"{CHAT_API_URL}/ponder"
    req = urllib.request.Request(url, data=b"{}", method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            out = json.loads(r.read().decode())
            return {"ok": out.get("ok", True), "message": out.get("message", "Ponder started")}
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode()
            detail = json.loads(body).get("detail", body[:200])
        except Exception:
            detail = f"{e.code} {e.reason}"
        return {"ok": False, "message": detail}
    except Exception as e:
        return {"ok": False, "message": str(e)}


def get_ponder_status() -> dict | None:
    """GET CHAT_API_URL/ponder-status; return dict with is_pondering, ponder_count, etc., or None if no API or error."""
    if not CHAT_API_URL:
        return None
    url = f"{CHAT_API_URL}/ponder-status"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            out = json.loads(r.read().decode())
            return out if isinstance(out, dict) else None
    except Exception:
        return None


def list_souls() -> list[str]:
    """GET CHAT_API_URL/souls; return list of soul names (empty if no chat API or error)."""
    if not CHAT_API_URL:
        return []
    url = f"{CHAT_API_URL}/souls"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            out = json.loads(r.read().decode())
            return out.get("souls") if isinstance(out, dict) else []
    except Exception:
        return []


def complete(prompt: str, soul: str | None = None) -> dict:
    """POST prompt (and optional soul name) to CHAT_API_URL/complete; return same shape as ollama.complete()."""
    if not CHAT_API_URL:
        return {"ok": False, "text": "", "error": "CHAT_API_URL not set", "model": ""}
    url = f"{CHAT_API_URL}/complete"
    body: dict = {"prompt": prompt}
    if soul and soul.strip():
        body["soul"] = soul.strip()
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=CHAT_COMPLETE_TIMEOUT) as r:
            out = json.loads(r.read().decode())
            return {
                "ok": out.get("ok", False),
                "text": out.get("text", ""),
                "error": out.get("error"),
                "model": out.get("model", ""),
                "memory_saved": out.get("memory_saved", False),
            }
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode()
            err = json.loads(body).get("error", body[:200])
        except Exception:
            err = f"{e.code} {e.reason}"
        return {"ok": False, "text": "", "error": err, "model": "", "memory_saved": False}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e), "model": "", "memory_saved": False}


def complete_async(prompt: str, soul: str | None = None) -> tuple[str | None, str | None]:
    """POST to /complete-async. Returns (request_id, None) on success or (None, error_message) on failure."""
    if not CHAT_API_URL:
        return (None, "CHAT_API_URL not set")
    url = f"{CHAT_API_URL}/complete-async"
    body: dict = {"prompt": prompt}
    if soul and soul.strip():
        body["soul"] = soul.strip()
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read().decode())
            rid = out.get("request_id")
            return (rid, None) if rid else (None, out.get("error", "No request_id in response"))
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode()
            detail = json.loads(err_body).get("error", err_body[:200])
        except Exception:
            detail = f"{e.code} {e.reason}"
        return (None, f"{e.code}: {detail}")
    except urllib.error.URLError as e:
        return (None, str(e.reason) if e.reason else str(e))
    except Exception as e:
        return (None, str(e))


def poll_complete_status(request_id: str) -> tuple[str, dict | None]:
    """GET /complete-status/<request_id>. Returns (status, result). status: queued|processing|completed|failed|not_found|error."""
    if not CHAT_API_URL:
        return ("error", None)
    url = f"{CHAT_API_URL}/complete-status/{request_id}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            out = json.loads(r.read().decode())
            return (out.get("status", "error"), out.get("result"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ("not_found", None)
        return ("error", None)
    except Exception:
        return ("error", None)


def complete_async_wait(
    prompt: str,
    soul: str | None = None,
    poll_interval: float = 0.5,
    timeout: float | None = None,
) -> dict | None:
    """Submit async, poll until completed or failed. Returns result dict or None on error/timeout."""
    rid, err = complete_async(prompt, soul)
    if rid is None:
        return None
    deadline = (time.time() + timeout) if timeout is not None else None
    while True:
        status, result = poll_complete_status(rid)
        if status in ("completed", "failed") and result is not None:
            return result
        if status in ("not_found", "error"):
            return None
        if deadline is not None and time.time() >= deadline:
            return None
        time.sleep(poll_interval)
