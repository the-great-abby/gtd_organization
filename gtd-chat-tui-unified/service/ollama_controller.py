"""
Ollama Controller client: submit to OpenAI-compatible /v1/chat/completions endpoint,
handle queued responses (request_id), and poll for completion status.
Used when OLLAMA_HOST points to a controller (e.g. port 31080) instead of direct Ollama.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any


def is_controller_url(url: str | None) -> bool:
    """True if url points to Ollama Controller (port 31080)."""
    if not url:
        return False
    return ":31080" in url or "31080" in url


def _base_url(host: str) -> str:
    """Strip /v1/chat/completions if present; return base URL."""
    s = (host or "").strip().rstrip("/")
    for suffix in ["/v1/chat/completions", "/v1"]:
        if s.endswith(suffix):
            s = s[: -len(suffix)].rstrip("/")
    return s


def submit(
    base_url: str,
    messages: list[dict[str, Any]],
    model: str,
    tools: list[dict] | None = None,
    timeout: float = 30.0,
) -> tuple[str | None, dict | None]:
    """
    POST to /v1/chat/completions. Returns (request_id, None) if queued,
    or (None, result_dict) if immediate. result_dict has ok, text, error, model.
    On error returns (None, {"ok": False, "text": "", "error": str, "model": model}).
    """
    url = f"{_base_url(base_url)}/v1/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if tools:
        body["tools"] = tools
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            # Queued: status + request_id
            if data.get("status") in ("queued", "processing") and data.get("request_id"):
                return (data["request_id"], None)
            # Immediate: choices
            if "choices" in data and data.get("choices"):
                choice = data["choices"][0]
                msg = choice.get("message") or choice.get("delta") or {}
                content = (msg.get("content") or "").strip()
                return (None, {"ok": True, "text": content, "error": None, "model": model})
            return (None, {"ok": False, "text": "", "error": "No choices in response", "model": model})
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            err_body = e.read().decode("utf-8")
            err_data = json.loads(err_body)
            err_msg = err_data.get("error", {}).get("message", err_body) if isinstance(err_data.get("error"), dict) else str(err_data)
        except Exception:
            err_msg = str(e)
        return (None, {"ok": False, "text": "", "error": f"HTTP {code}: {err_msg}", "model": model})
    except Exception as e:
        return (None, {"ok": False, "text": "", "error": str(e), "model": model})


def get_status(base_url: str, request_id: str, timeout: float = 10.0) -> dict[str, Any]:
    """
    GET /v1/chat/completions/{request_id}. Returns:
    {"status": "queued"|"processing"|"completed"|"failed", "result": None|dict, "error": None|str}
    When completed, result has OpenAI format with choices.
    """
    url = f"{_base_url(base_url)}/v1/chat/completions/{request_id}"
    out: dict[str, Any] = {"status": "unknown", "result": None, "error": None}
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            if "choices" in data and data.get("choices"):
                out["status"] = "completed"
                out["result"] = data
                return out
            if data.get("error"):
                out["status"] = "failed"
                err = data["error"]
                out["error"] = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                return out
            st = data.get("status", "processing")
            out["status"] = st if st in ("queued", "processing", "completed", "failed") else "processing"
            return out
    except urllib.error.HTTPError as e:
        if e.code == 400:
            try:
                err_body = e.read().decode("utf-8")
                err_data = json.loads(err_body)
                detail = err_data.get("detail", {})
                if isinstance(detail, dict):
                    st = detail.get("status", "processing")
                    out["status"] = st if st in ("queued", "processing", "completed", "failed") else "processing"
                    if st == "failed":
                        err = detail.get("error", {})
                        out["error"] = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                    return out
            except Exception:
                pass
        out["status"] = "processing"
        out["error"] = str(e)
        return out
    except Exception as e:
        out["status"] = "unknown"
        out["error"] = str(e)
        return out


def result_to_chat_dict(result: dict, model: str) -> dict:
    """Convert OpenAI completion result to chat server format {ok, text, error, model}."""
    choices = result.get("choices") or []
    if not choices:
        return {"ok": False, "text": "", "error": "No choices", "model": model}
    choice = choices[0]
    msg = choice.get("message") or choice.get("delta") or {}
    content = (msg.get("content") or "").strip()
    return {"ok": True, "text": content, "error": None, "model": model}
