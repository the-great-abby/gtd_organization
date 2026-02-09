"""
Chat API server: exposes Ollama completion over HTTP so a GUI (TUI or other) on the host
can use a chat backend running in Docker. Run with:

  python -m service.chat_server

Serves on CHAT_PORT (default 5050). POST /complete with JSON {"prompt": "...", "soul": "name"} returns
{"ok", "text", "error", "model"}. soul is optional (default persona); shared memory is bot_memories.toml.
GET /souls returns list of soul names. GET /health for liveness.

POST /complete-async: submit and return immediately with {request_id}. Poll GET /complete-status/<request_id>
for {status: "queued"|"processing"|"completed"|"failed", result?: {...}}.

When the request queue is empty, a background worker can run a "ponder" cycle (idle-time reflection);
see PONDER_LOOP.md. Set PONDER_INTERVAL_SEC=0 to disable.
"""
from __future__ import annotations

import datetime
import json
import os
import queue
import threading
import time
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

DEFAULT_PORT = 5050

# Ponder: wait this long for a request before considering queue idle (seconds)
PONDER_IDLE_WAIT_SEC = int(os.environ.get("PONDER_IDLE_WAIT_SEC", "60"))
# After a ponder cycle, sleep this long before checking queue again (seconds). 0 = disable ponder.
PONDER_INTERVAL_SEC = int(os.environ.get("PONDER_INTERVAL_SEC", "300"))
# Comma-separated soul names that take turns responding to the ponder (e.g. "hank,brene"). Empty = disabled.
PONDER_RESPONDENT_SOULS = [s.strip() for s in (os.environ.get("PONDER_RESPONDENT_SOULS", "") or "").split(",") if s.strip()]
# Ponder jobs older than this are dropped (we won't catch up). 1 hour.
PONDER_STALE_SEC = int(os.environ.get("PONDER_STALE_SEC", "3600"))
# Max time the HTTP handler waits for the worker to finish a completion (seconds)
COMPLETE_TIMEOUT_SEC = int(os.environ.get("CHAT_COMPLETE_TIMEOUT", "600"))
# Reject prompts longer than this (chars) to avoid blowing context or memory
PROMPT_MAX_CHARS = int(os.environ.get("CHAT_PROMPT_MAX_CHARS", "32000"))

# Priority: 0 = user request (highest), 1 = ponder job (lower). User requests always processed first.
_PRIO_USER = 0
_PRIO_PONDER = 1

# Re-export for tests that patch chat_server._build_ponder_prompt / _ponder_log_shows_repetition
from . import ponder_prompt
_build_ponder_prompt = ponder_prompt.build_ponder_prompt
_ponder_log_shows_repetition = ponder_prompt.ponder_log_shows_repetition


def _queue_state_path() -> Path:
    """Path to persisted queue state (project root). Restored on startup."""
    return Path(__file__).resolve().parent.parent / "queue_state.json"


QUEUE_STATE_ASYNC_MAX = 100  # cap async entries in file so it doesn't grow forever
_queue_state_lock = threading.Lock()


def _load_queue_state() -> None:
    """Restore ponder count, last_ponder_at, and async results from file. Mark in-flight (queued/processing) as failed."""
    path = _queue_state_path()
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return
    ponder = data.get("ponder") or {}
    with _ponder_lock:
        if "count" in ponder:
            _ponder_stats["ponder_count"] = int(ponder["count"])
        if ponder.get("last_ponder_at") is not None:
            _ponder_stats["last_ponder_at"] = float(ponder["last_ponder_at"])
        if ponder.get("ponder_ended_at") is not None:
            _ponder_stats["ponder_ended_at"] = float(ponder["ponder_ended_at"])
    async_data = data.get("async") or {}
    lost_result = {"ok": False, "text": "", "error": "Server restarted", "model": "", "memory_saved": False}
    with _async_lock:
        for rid, entry in async_data.items():
            if not isinstance(entry, dict):
                continue
            st = entry.get("status")
            if st in ("queued", "processing"):
                _async_results[rid] = {"status": "failed", "result": lost_result}
            else:
                _async_results[rid] = {"status": st, "result": entry.get("result")}


def _save_queue_state() -> None:
    """Persist ponder stats and async results so we can restore after restart."""
    with _queue_state_lock:
        with _ponder_lock:
            ponder = {
                "count": _ponder_stats.get("ponder_count", 0),
                "last_ponder_at": _ponder_stats.get("last_ponder_at"),
                "ponder_ended_at": _ponder_stats.get("ponder_ended_at"),
            }
        with _async_lock:
            async_copy = dict(_async_results)
        if len(async_copy) > QUEUE_STATE_ASYNC_MAX:
            keys = list(async_copy.keys())
            for k in keys[:-QUEUE_STATE_ASYNC_MAX]:
                del async_copy[k]
        data = {"ponder": ponder, "async": async_copy}
        path = _queue_state_path()
        try:
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass


# Ponder stats for verification (worker writes, GET /ponder-status reads)
_ponder_stats: dict = {
    "last_ponder_at": None,
    "ponder_count": 0,
    "is_pondering": False,
    "ponder_started_at": None,
    "ponder_ended_at": None,
}
_ponder_lock = threading.Lock()

# MIQ: messages in queue (user requests pending: in queue + being processed)
_pending_user_count: int = 0
_pending_lock = threading.Lock()

# Ollama Controller: pending requests (event + response_holder) and orphaned (from TOML on restart)
_pending_controller: dict[str, tuple[threading.Event, dict, str]] = {}  # request_id -> (event, response_holder, model)
_pending_controller_orphaned: set[str] = set()
_pending_controller_lock = threading.Lock()
_controller_poller_thread: threading.Thread | None = None
CONTROLLER_POLL_INTERVAL_SEC = int(os.environ.get("CONTROLLER_POLL_INTERVAL", "5"))


def _do_complete(prompt: str, soul_name: str | None, response_holder: dict) -> None:
    """Run completion (controller or direct ollama). Sets response_holder['result'] and event."""
    import sys
    from . import ollama
    prompt = (prompt or "").strip()
    if ollama.use_controller():
        _ensure_controller_poller()
        request_id, immediate = ollama.submit_to_controller(prompt, soul_name)
        if immediate is not None:
            response_holder["result"] = immediate
            response_holder["event"].set()
            return
        if request_id:
            with _pending_controller_lock:
                model = ollama.get_model_for_prompt(prompt)
                _pending_controller[request_id] = (response_holder["event"], response_holder, model)
            _save_pending_request(request_id, soul_name)
            if not response_holder["event"].wait(timeout=COMPLETE_TIMEOUT_SEC):
                with _pending_controller_lock:
                    _pending_controller.pop(request_id, None)
                _remove_pending_request(request_id)
                response_holder["result"] = {"ok": False, "text": "", "error": "Completion timeout (controller)", "model": "", "memory_saved": False}
            response_holder["event"].set()
            return
        response_holder["result"] = {"ok": False, "text": "", "error": "Controller returned no request_id", "model": "", "memory_saved": False}
        response_holder["event"].set()
        return
    try:
        r = ollama.complete(prompt, soul_name=soul_name)
        response_holder["result"] = r
    except Exception as e:
        response_holder["result"] = {"ok": False, "text": "", "error": str(e), "model": "", "memory_saved": False}
    response_holder["event"].set()


def _run_ponder_respondent(ponder_text: str, ponder_count: int) -> tuple[str | None, str | None]:
    """Ask one respondent soul (round-robin) to add an insight. Returns (soul_name, insight) or (None, None)."""
    if not PONDER_RESPONDENT_SOULS or not ponder_text:
        return None, None
    from . import ollama
    from . import ponder_prompt as pp
    souls = PONDER_RESPONDENT_SOULS
    soul = souls[ponder_count % len(souls)]
    excerpt = (ponder_text or "").strip()[:500]
    if len((ponder_text or "").strip()) > 500:
        excerpt += "…"
    prompt = (
        f"The ponder just reflected on the human's context. Here's what it said:\n\n{excerpt}\n\n"
        f"As {soul}, what's one insight or nudge you'd add for the human? One short sentence. "
        "If you have something to surface, end with: Insight to surface: <sentence>"
    )
    try:
        result = ollama.complete(prompt, soul_name=soul, include_gtd_context=False)
        text = (result.get("text") or "").strip()
        if not text:
            return soul, None
        insight = pp.extract_insight_to_surface(text)
        if not insight:
            insight = text.split("\n")[0].strip()[:300] if text else None
        return soul, (insight or None)
    except Exception:
        return soul, None


def _run_ponder() -> None:
    """Run one ponder cycle: one completion with ponder soul; optionally one respondent soul; no response to any client."""
    import sys
    now = time.time()
    with _ponder_lock:
        _ponder_stats["is_pondering"] = True
        _ponder_stats["ponder_started_at"] = now
        count = _ponder_stats.get("ponder_count", 0) + 1
        _ponder_stats["ponder_count"] = count
        _ponder_stats["last_ponder_at"] = now
        _ponder_stats["last_respondent_soul"] = None
        _ponder_stats["last_respondent_insight"] = None
    print("[ponder] cycle started", file=sys.stderr, flush=True)
    try:
        from . import ollama
        from . import brag_book
        prompt = _build_ponder_prompt(ponder_count=count)
        result = ollama.complete(prompt, soul_name="ponder")
        at_iso = ponder_prompt.now_local_str()
        if result.get("ok") and result.get("text"):
            respondent_soul, respondent_insight = _run_ponder_respondent(result.get("text", ""), count)
            ponder_prompt.append_ponder_log(
                at_iso,
                result.get("text", ""),
                respondent_soul=respondent_soul,
                respondent_insight=respondent_insight,
            )
            if respondent_soul and respondent_insight:
                brag_book.append_win("insight", f"[{respondent_soul}]: {respondent_insight}", at_iso=at_iso)
                with _ponder_lock:
                    _ponder_stats["last_respondent_soul"] = respondent_soul
                    _ponder_stats["last_respondent_insight"] = respondent_insight
        print("[ponder] cycle finished", file=sys.stderr, flush=True)
    except Exception as e:
        print(f"[ponder] cycle error: {e}", file=sys.stderr, flush=True)
    finally:
        with _ponder_lock:
            _ponder_stats["is_pondering"] = False
            _ponder_stats["ponder_ended_at"] = time.time()
        _save_queue_state()


def _get_miq() -> int:
    """Return number of user requests pending (in queue + being processed) + orphaned controller requests."""
    with _pending_lock:
        base = _pending_user_count
    with _pending_controller_lock:
        orphaned = len(_pending_controller_orphaned)
    return base + orphaned


def _pending_requests_path() -> Path:
    """Path to chat_pending_requests.toml (project root)."""
    return Path(__file__).resolve().parent.parent / "chat_pending_requests.toml"


def _load_pending_requests() -> list[dict]:
    """Load pending request entries from TOML."""
    path = _pending_requests_path()
    try:
        if path.exists():
            import tomlkit
            raw = path.read_text(encoding="utf-8")
            doc = tomlkit.loads(raw)
            arr = doc.get("pending")
            if arr is None or not isinstance(arr, list):
                return []
            return [dict(e) if hasattr(e, "items") else e for e in arr]
        return []
    except Exception:
        return []


def _save_pending_request(request_id: str, soul: str | None = None) -> None:
    """Append one pending request to TOML."""
    import tomlkit
    path = _pending_requests_path()
    entries = _load_pending_requests()
    entries.append({
        "request_id": request_id,
        "submitted_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "soul": soul or "default",
    })
    try:
        path.write_text(tomlkit.dumps({"pending": entries}), encoding="utf-8")
    except Exception:
        pass


def _remove_pending_request(request_id: str) -> None:
    """Remove one pending request from TOML."""
    import tomlkit
    path = _pending_requests_path()
    entries = [e for e in _load_pending_requests() if e.get("request_id") != request_id]
    try:
        path.write_text(tomlkit.dumps({"pending": entries}), encoding="utf-8")
    except Exception:
        pass


def _controller_poller_loop() -> None:
    """Background thread: poll Ollama Controller for pending requests, wake workers when ready."""
    import sys
    from . import ollama_controller
    from config import OLLAMA_HOST
    base_url = OLLAMA_HOST or ""
    while True:
        time.sleep(CONTROLLER_POLL_INTERVAL_SEC)
        if not base_url:
            continue
        with _pending_controller_lock:
            active = list(_pending_controller.keys())
            orphaned = list(_pending_controller_orphaned)
        all_ids = list(dict.fromkeys(active + orphaned))
        if not all_ids:
            continue
        for request_id in all_ids:
            try:
                status = ollama_controller.get_status(base_url, request_id)
            except Exception as e:
                if request_id in active:
                    import sys as _sys
                    print(f"[controller-poller] status check error for {request_id[:12]}...: {e}", file=_sys.stderr, flush=True)
                continue
            st = status.get("status", "unknown")
            if st == "completed":
                result_data = status.get("result")
                if result_data:
                    model = "unknown"
                    with _pending_controller_lock:
                        if request_id in _pending_controller:
                            _, response_holder, model = _pending_controller.pop(request_id)
                            r = ollama_controller.result_to_chat_dict(result_data, model)
                            r["memory_saved"] = r.get("memory_saved", False)
                            response_holder["result"] = r
                            response_holder["event"].set()
                        if request_id in _pending_controller_orphaned:
                            _pending_controller_orphaned.discard(request_id)
                    _remove_pending_request(request_id)
            elif st == "failed":
                err = status.get("error", "Unknown error")
                with _pending_controller_lock:
                    if request_id in _pending_controller:
                        _, response_holder, model = _pending_controller.pop(request_id)
                        response_holder["result"] = {"ok": False, "text": "", "error": str(err), "model": model, "memory_saved": False}
                        response_holder["event"].set()
                    if request_id in _pending_controller_orphaned:
                        _pending_controller_orphaned.discard(request_id)
                _remove_pending_request(request_id)


def _ensure_controller_poller() -> None:
    """Start the controller poller thread if using controller."""
    global _controller_poller_thread
    try:
        from . import ollama
        if not ollama.use_controller():
            return
    except Exception:
        return
    if _controller_poller_thread is None or not _controller_poller_thread.is_alive():
        t = threading.Thread(target=_controller_poller_loop, daemon=True)
        t.start()
        _controller_poller_thread = t


def _reconcile_pending_on_startup() -> None:
    """Load orphaned pending requests from TOML on startup."""
    entries = _load_pending_requests()
    with _pending_controller_lock:
        for e in entries:
            rid = e.get("request_id")
            if rid and isinstance(rid, str):
                _pending_controller_orphaned.add(rid)


def get_ponder_status() -> dict:
    """Return ponder state for GET /ponder-status. Includes seconds_until_next_ponder when idle, miq when using chat API."""
    now = time.time()
    with _ponder_lock:
        t = _ponder_stats.get("last_ponder_at")
        started = _ponder_stats.get("ponder_started_at")
        ended = _ponder_stats.get("ponder_ended_at")
        # After a ponder we sleep PONDER_INTERVAL_SEC, then wait up to PONDER_IDLE_WAIT_SEC for a request
        secs_until_next: int | None = None
        if not _ponder_stats.get("is_pondering") and ended is not None and PONDER_INTERVAL_SEC > 0:
            elapsed = now - ended
            secs_until_next = max(0, int(PONDER_INTERVAL_SEC - elapsed))
            if secs_until_next == 0:
                # In the window where we're waiting for queue empty (up to IDLE_WAIT)
                secs_until_next = 0
        last_ponder_iso = None
        if t is not None:
            try:
                last_ponder_iso = datetime.datetime.fromtimestamp(float(t), tz=datetime.timezone.utc).isoformat().replace("+00:00", "Z")
            except (TypeError, ValueError, OSError):
                pass
        status = {
            "last_ponder_at": t,
            "last_ponder_iso": last_ponder_iso,
            "ponder_count": _ponder_stats.get("ponder_count", 0),
            "is_pondering": _ponder_stats.get("is_pondering", False),
            "ponder_started_at": started,
            "ponder_ended_at": ended,
            "seconds_until_next_ponder": secs_until_next,
            "ponder_interval_sec": PONDER_INTERVAL_SEC,
            "ponder_idle_wait_sec": PONDER_IDLE_WAIT_SEC,
            "ponder_enabled": PONDER_INTERVAL_SEC > 0,
        }
        status["miq"] = _get_miq()
        recent = ponder_prompt.load_ponder_log()
        if recent:
            last = recent[-1]
            status["latest_ponder"] = {
                "at": last.get("at", ""),
                "text": (last.get("text") or "").strip(),
                "insight": (last.get("insight") or "").strip() or None,
                "respondent_soul": (last.get("respondent_soul") or "").strip() or None,
                "respondent_insight": (last.get("respondent_insight") or "").strip() or None,
            }
            # So TUI gets respondent from log when present
            if last.get("respondent_soul") or last.get("respondent_insight"):
                status["respondent_soul"] = (last.get("respondent_soul") or "").strip() or None
                status["respondent_insight"] = (last.get("respondent_insight") or "").strip() or None
            else:
                status["respondent_soul"] = _ponder_stats.get("last_respondent_soul")
                status["respondent_insight"] = _ponder_stats.get("last_respondent_insight")
        else:
            status["latest_ponder"] = None
            status["respondent_soul"] = _ponder_stats.get("last_respondent_soul")
            status["respondent_insight"] = _ponder_stats.get("last_respondent_insight")
        return status


def _worker(request_queue: queue.PriorityQueue) -> None:
    """Background thread: process user requests from queue; when idle, queue ponder job. User requests (prio 0) always take priority over ponder (prio 1)."""
    import sys
    global _pending_user_count
    while True:
        try:
            try:
                prio, payload = request_queue.get(timeout=PONDER_IDLE_WAIT_SEC)
            except queue.Empty:
                if PONDER_INTERVAL_SEC <= 0:
                    continue
                # Queue was empty for 60s. Before adding ponder job, check if a user request just arrived.
                try:
                    prio, payload = request_queue.get_nowait()
                except queue.Empty:
                    prio, payload = None, None
                if prio is not None and prio == _PRIO_USER:
                    if len(payload) == 4:
                        prompt, soul_name, response_holder, request_id = payload
                    else:
                        prompt, soul_name, response_holder = payload
                        request_id = None
                    _do_complete(prompt, soul_name, response_holder)
                    if request_id is not None:
                        r = response_holder.get("result")
                        with _async_lock:
                            _async_results[request_id] = {
                                "status": "completed" if r and r.get("ok") else "failed",
                                "result": r,
                            }
                        _save_queue_state()
                    with _pending_lock:
                        _pending_user_count = max(0, _pending_user_count - 1)
                    continue
                # Really idle—queue a ponder job (prio 1; user requests stay ahead).
                request_queue.put((_PRIO_PONDER, (time.time(),)))
                continue
            # Got an item
            if prio == _PRIO_PONDER:
                (queued_at,) = payload
                age = time.time() - queued_at
                if age > PONDER_STALE_SEC:
                    continue  # Drop stale ponder job—we won't catch up
                print("[ponder] running ponder cycle (from queue)", file=sys.stderr, flush=True)
                _run_ponder()
                print(f"[ponder] sleeping {PONDER_INTERVAL_SEC}s before next check", file=sys.stderr, flush=True)
                time.sleep(PONDER_INTERVAL_SEC)
                continue
            if len(payload) == 4:
                prompt, soul_name, response_holder, request_id = payload
            else:
                prompt, soul_name, response_holder = payload
                request_id = None
            _do_complete(prompt, soul_name, response_holder)
            if request_id is not None:
                r = response_holder.get("result")
                with _async_lock:
                    _async_results[request_id] = {
                        "status": "completed" if r and r.get("ok") else "failed",
                        "result": r,
                    }
                _save_queue_state()
            with _pending_lock:
                _pending_user_count = max(0, _pending_user_count - 1)
        except Exception as e:
            print(f"[ponder] worker loop error (continuing): {e}", file=sys.stderr, flush=True)


# Module-level queue and worker; started from main().
_request_queue: queue.PriorityQueue | None = None
_worker_thread: threading.Thread | None = None

# Async completion: request_id -> {status, result}. Status: queued, processing, completed, failed.
_async_results: dict[str, dict] = {}
_async_lock = threading.Lock()


def _ensure_worker() -> queue.PriorityQueue:
    """Start the worker thread and return the request queue (for use by handler)."""
    global _request_queue, _worker_thread
    if _request_queue is None:
        _request_queue = queue.PriorityQueue()
        _worker_thread = threading.Thread(target=_worker, args=(_request_queue,), daemon=True)
        _worker_thread.start()
    return _request_queue


class ChatAPIHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, body: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        try:
            self.wfile.write(json.dumps(body).encode())
        except (BrokenPipeError, ConnectionResetError):
            pass  # client disconnected before we finished; nothing to do

    def _read_json_body(self) -> dict | None:
        content_length = int(self.headers.get("Content-Length", 0))
        if not content_length:
            return None
        raw = self.rfile.read(content_length)
        try:
            return json.loads(raw.decode())
        except Exception:
            return None

    def log_message(self, format: str, *args) -> None:
        pass  # quiet by default

    def do_GET(self) -> None:
        if self.path.rstrip("/") == "/health":
            self._send_json(200, {"status": "ok"})
            return
        if self.path.rstrip("/") == "/ponder-status":
            try:
                status = get_ponder_status()
            except Exception as e:
                import sys
                print(f"[ponder-status] error: {e}", file=sys.stderr, flush=True)
                status = {"ok": False, "error": str(e), "is_pondering": False}
            self._send_json(200, status)
            return
        if self.path.rstrip("/") == "/souls":
            try:
                from . import ollama
                self._send_json(200, {"souls": ollama.list_souls()})
            except Exception as e:
                self._send_json(500, {"souls": [], "error": str(e)})
            return
        if self.path.startswith("/complete-status/"):
            req_id = self.path.split("/", 2)[-1].rstrip("/")
            if req_id:
                with _async_lock:
                    entry = _async_results.get(req_id)
                if entry is None:
                    self._send_json(404, {"status": "not_found", "error": "Unknown request_id"})
                    return
                self._send_json(200, {"status": entry["status"], "result": entry.get("result")})
                return
        self.send_error(404)

    def do_POST(self) -> None:
        global _pending_user_count
        if self.path.rstrip("/") == "/ponder":
            # Trigger ponder on demand; runs in background, returns immediately
            with _ponder_lock:
                if _ponder_stats.get("is_pondering"):
                    self._send_json(200, {"ok": True, "message": "Already pondering"})
                    return
            t = threading.Thread(target=_run_ponder, daemon=True)
            t.start()
            self._send_json(200, {"ok": True, "message": "Ponder started"})
            return
        if self.path.rstrip("/") == "/complete-async":
            body = self._read_json_body()
            prompt = (body or {}).get("prompt") if isinstance(body, dict) else None
            if prompt is None or not isinstance(prompt, str):
                self._send_json(400, {"error": "Missing or invalid 'prompt'"})
                return
            if len(prompt) > PROMPT_MAX_CHARS:
                self._send_json(400, {"error": f"Prompt too long (max {PROMPT_MAX_CHARS} characters). Shorten your message and try again."})
                return
            soul = (body or {}).get("soul") if isinstance(body, dict) else None
            soul_name = str(soul).strip() or None if soul is not None and soul != "" else None
            request_id = str(uuid.uuid4())
            response_holder: dict = {"result": None, "event": threading.Event()}
            with _async_lock:
                _async_results[request_id] = {"status": "queued", "result": None}
            _save_queue_state()
            req_queue = _ensure_worker()
            with _pending_lock:
                _pending_user_count += 1
            req_queue.put((_PRIO_USER, (prompt, soul_name, response_holder, request_id)))
            self._send_json(202, {"request_id": request_id})
            return
        if self.path.rstrip("/") != "/complete":
            self.send_error(404)
            return
        body = self._read_json_body()
        prompt = (body or {}).get("prompt") if isinstance(body, dict) else None
        if prompt is None or not isinstance(prompt, str):
            self._send_json(400, {"ok": False, "text": "", "error": "Missing or invalid 'prompt'", "model": ""})
            return
        if len(prompt) > PROMPT_MAX_CHARS:
            self._send_json(400, {"ok": False, "text": "", "error": f"Prompt too long (max {PROMPT_MAX_CHARS} characters). Shorten your message and try again.", "model": ""})
            return
        soul = (body or {}).get("soul") if isinstance(body, dict) else None
        if soul is not None and soul != "":
            soul_name = str(soul).strip() or None
        else:
            soul_name = None
        req_queue = _ensure_worker()
        response_holder: dict = {"result": None, "event": threading.Event()}
        with _pending_lock:
            _pending_user_count += 1
        req_queue.put((_PRIO_USER, (prompt, soul_name, response_holder)))
        if not response_holder["event"].wait(timeout=COMPLETE_TIMEOUT_SEC):
            self._send_json(504, {"ok": False, "text": "", "error": "Completion timeout", "model": ""})
            return
        r = response_holder.get("result")
        if r is None:
            self._send_json(500, {"ok": False, "text": "", "error": "No result from worker", "model": ""})
            return
        self._send_json(200, r)


def main() -> None:
    port = int(os.environ.get("CHAT_PORT", str(DEFAULT_PORT)))
    _reconcile_pending_on_startup()
    _load_queue_state()
    _ensure_worker()
    _ensure_controller_poller()
    server = HTTPServer(("0.0.0.0", port), ChatAPIHandler)
    ponder_note = f", ponder every {PONDER_INTERVAL_SEC}s when idle (GET /ponder-status to verify)" if PONDER_INTERVAL_SEC > 0 else ""
    print(f"Chat API at http://0.0.0.0:{port} (POST /complete, POST /complete-async, GET /complete-status/<id>, GET /health){ponder_note}")
    server.serve_forever()


if __name__ == "__main__":
    main()
