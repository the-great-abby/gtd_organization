"""
Ollama integration: auto-select model by query complexity.
Simple queries → OLLAMA_SIMPLE_MODEL (e.g. gemma3:1b).
More complex → OLLAMA_COMPLEX_MODEL (e.g. ministral-3:8b).
GTD tools are callable via the gtd-api skill: skill content is injected only when the message
is GTD-related, so the system prompt stays lean. Model can call get_gtd_context when it needs
current tasks/inbox/log. Loads SOUL.md from project root when present.
"""
import os
import re
from pathlib import Path

from config import (
    OLLAMA_HOST,
    OLLAMA_SIMPLE_MODEL,
    OLLAMA_COMPLEX_MODEL,
    OLLAMA_GTD_CONTEXT_MAX_CHARS,
)


def use_ollama() -> bool:
    return bool(OLLAMA_HOST)


def _souls_root() -> Path:
    """Project root (souls/ and SOUL.md live here). Use SOULS_ROOT in Docker so chat container finds /app."""
    env_root = os.environ.get("SOULS_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parent.parent


def list_souls() -> list[str]:
    """List available soul names: 'default' if SOUL.md exists, plus stems of souls/*.md. Shared memory is bot_memories.toml."""
    root = _souls_root()
    names: list[str] = []
    if (root / "SOUL.md").is_file():
        names.append("default")
    souls_dir = root / "souls"
    if souls_dir.is_dir():
        for p in sorted(souls_dir.glob("*.md")):
            stem = p.stem
            if stem and stem.lower() != "readme" and stem not in names:
                names.append(stem)
    return names


def get_soul_content(soul_name: str | None = None) -> str:
    """Load persona (soul) content. None or 'default' → SOUL.md; else souls/<name>.md. Shared memory is separate (bot_memories.toml)."""
    root = _souls_root()
    if not soul_name or soul_name == "default":
        path = root / "SOUL.md"
    else:
        # Filename-safe: only use stem if someone passes a path
        name = Path(soul_name).stem
        path = root / "souls" / f"{name}.md"
    try:
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    except Exception:
        pass
    return ""


_MEMORIES_MAX_ENTRIES = 50
_MEMORIES_MAX_CHARS = 2000


def _get_memories_context() -> str:
    """Load recent bot memories from bot_memories.toml; format for system prompt (capped size)."""
    try:
        from . import ollama_tools
        data = ollama_tools._load_memories_data()
        if not data:
            return ""
        entries = data[-_MEMORIES_MAX_ENTRIES:]
        lines = []
        for e in entries:
            if isinstance(e, dict) and e.get("content"):
                lines.append("- " + (e.get("content") or "").strip())
            elif isinstance(e, str):
                lines.append("- " + e.strip())
        if not lines:
            return ""
        block = "\n".join(lines)
        if len(block) > _MEMORIES_MAX_CHARS:
            block = block[:_MEMORIES_MAX_CHARS].rsplit("\n", 1)[0] + "\n…"
        return "Things you've learned (use when relevant):\n\n" + block
    except Exception:
        return ""


# Keywords that suggest the user is asking for a GTD action (inject gtd-api skill when present)
_GTD_INTENT_PATTERNS = re.compile(
    r"\b(capture|what\s+now|dashboard|inbox|daily\s+log|what\s+should\s+i\s+do|"
    r"add\s+to\s+inbox|my\s+tasks|my\s+inbox|today\'?s\s+log)\b",
    re.IGNORECASE,
)

# User is asking for advice/review about their daily log — pre-inject log content so model can respond
_DAILY_LOG_ADVICE_PATTERNS = re.compile(
    r"\b(advice|review|thoughts?|opinion|reflect|analyze|what\s+do\s+you\s+think|"
    r"feedback|suggestions?)\b.*\b(daily\s+log|today\'?s\s+log|my\s+log|log\s+content)\b|"
    r"\b(daily\s+log|today\'?s\s+log|my\s+log)\b.*\b(advice|review|thoughts?|opinion|reflect|"
    r"analyze|feedback|suggestions?|what\s+now|how\s+am\s+i)\b",
    re.IGNORECASE | re.DOTALL,
)


def _get_injected_skill_blocks(prompt: str) -> list[str]:
    """Return skill blocks to prepend when relevant (GTD, daily log for advice, conversational-logging)."""
    blocks: list[str] = []
    if not (prompt or "").strip():
        return blocks
    try:
        from .tui_skills import get_tui_skill_content, get_skill_content
        # Pre-inject today's daily log when user asks for advice/review about it
        if _DAILY_LOG_ADVICE_PATTERNS.search(prompt):
            from . import gtd_service
            r = gtd_service.daily_log("today")
            if r.get("ok") and r.get("text"):
                log_text = (r.get("text", "") or "").strip()
                if log_text:
                    max_log = 2000
                    if len(log_text) > max_log:
                        log_text = log_text[:max_log].rstrip() + "\n… (truncated)"
                    blocks.append(f"[Today's daily log — use this to give grounded advice]\n\n{log_text}")
                else:
                    blocks.append("[Today's daily log is empty. Acknowledge that and offer to help with capturing or planning.]")
            else:
                blocks.append("[Daily log unavailable. Mention that and suggest checking the log command or GTD API.]")
        if _GTD_INTENT_PATTERNS.search(prompt):
            r = get_tui_skill_content("gtd-api")
            if r.get("ok") and r.get("text"):
                ref = (r["text"] or "").strip()
                if len(ref) > 4000:
                    ref = ref[:4000] + "\n\n… (truncated)"
                blocks.append(f"[GTD reference — use these tools when relevant]\n\n{ref}")
        # Brief message AND not an explicit GTD command: inject conversational-logging for probing follow-ups.
        # If they said "capture buy milk" or "what now", they know what they want—no probing needed.
        t = prompt.strip()
        is_brief = len(t) <= 150 or len(t.split()) <= 25
        is_explicit_gtd = _GTD_INTENT_PATTERNS.search(prompt) is not None
        if is_brief and not is_explicit_gtd:
            r = get_skill_content("conversational-logging")
            if r.get("ok") and r.get("text"):
                ref = (r["text"] or "").strip()
                if len(ref) > 2000:
                    ref = ref[:2000] + "\n\n… (truncated)"
                blocks.append(f"[When the user gives a brief log/update — follow up with curious probing questions]\n\n{ref}")
    except Exception:
        pass
    return blocks


def _maybe_inject_gtd_skill(prompt: str) -> str:
    """If the user message looks GTD-related, prepend the gtd-api skill content so tools are used via skill, not system prompt."""
    blocks = _get_injected_skill_blocks(prompt)
    if not blocks:
        return prompt
    return "\n\n---\n\n".join(blocks) + "\n\n---\n[User]\n" + prompt


# Keywords that suggest a more complex / analytical query
_COMPLEX_PATTERNS = re.compile(
    r"\b(explain|why|how\s+does|analyze|compare|summarize|list\s+all|"
    r"what\s+are\s+the|describe|outline|steps?\s+to|plan|strategy)\b",
    re.IGNORECASE,
)


def _is_simple_query(text: str) -> bool:
    """Heuristic: short, single-sentence, no complex keywords → use simple model."""
    t = (text or "").strip()
    if not t:
        return True
    # Multiple sentences (., !, ?) → complex
    if t.count(".") + t.count("!") + t.count("?") > 1:
        return False
    # Long input → complex
    if len(t) > 120:
        return False
    words = len(t.split())
    if words > 15:
        return False
    # Complex keywords → complex
    if _COMPLEX_PATTERNS.search(t):
        return False
    return True


def get_model_for_prompt(prompt: str) -> str:
    """Return model name (OLLAMA_SIMPLE_MODEL or OLLAMA_COMPLEX_MODEL) based on content."""
    return OLLAMA_SIMPLE_MODEL if _is_simple_query(prompt) else OLLAMA_COMPLEX_MODEL


def use_controller() -> bool:
    """True if OLLAMA_HOST points to Ollama Controller (port 31080)."""
    from . import ollama_controller
    return ollama_controller.is_controller_url(OLLAMA_HOST)


def _build_messages_for_controller(prompt: str, soul_name: str | None) -> tuple[list[dict], str]:
    """Build OpenAI-format messages and model for controller submit. Returns (messages, model)."""
    from . import ollama_tools
    model = OLLAMA_COMPLEX_MODEL
    system_parts = []
    soul = get_soul_content(soul_name)
    if soul:
        system_parts.append(soul)
    memories = _get_memories_context()
    if memories:
        system_parts.append(memories)
    system_parts.append(
        "GTD tools are available: get_gtd_context, add_daily_log_entry, capture, what_now, dashboard, inbox, daily_log, suggest_tasks_from_daily_log, save_memory. "
        "Call get_gtd_context when you need current tasks/inbox/log. Use add_daily_log_entry when they want to log; capture for inbox. suggest_tasks_from_daily_log processes the log to suggest or create tasks. "
        "When the user shares a preference, fact, or context, save it with save_memory for future sessions. "
        "When the system is idle, you sometimes run in the background (ponder): you may reflect and update memories (save_memory). You can mention this if they ask. "
        "Use the tool that fits; don't list tools. Prefer one clear action and a short reply."
    )
    user_content = _maybe_inject_gtd_skill(prompt)
    messages = [{"role": "system", "content": "\n\n".join(system_parts)}, {"role": "user", "content": user_content}]
    return messages, model


def submit_to_controller(prompt: str, soul_name: str | None = None) -> tuple[str | None, dict | None]:
    """
    Submit to Ollama Controller. Returns (request_id, None) if queued,
    or (None, result_dict) if immediate. result_dict has ok, text, error, model, memory_saved.
    """
    from . import ollama_controller
    if not OLLAMA_HOST:
        return (None, {"ok": False, "text": "", "error": "OLLAMA_HOST not set", "model": "", "memory_saved": False})
    messages, model = _build_messages_for_controller(prompt, soul_name)
    # Submit without tools for now; controller handles completion.
    request_id, result = ollama_controller.submit(OLLAMA_HOST, messages, model, tools=None)
    if result is not None:
        result["memory_saved"] = result.get("memory_saved", False)
    return (request_id, result)


def _trunc(s: str, max_len: int, suffix: str = "…") -> str:
    s = (s or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - len(suffix)].rstrip() + suffix


def get_gtd_context(max_chars: int | None = None) -> str:
    """
    Fetch current GTD state (what now, dashboard, inbox, today's log) and return
    a single string suitable for the system message. Keeps total length <= max_chars.
    """
    if max_chars is None:
        max_chars = OLLAMA_GTD_CONTEXT_MAX_CHARS
    if max_chars <= 0:
        return ""
    try:
        from . import gtd_service
    except ImportError:
        return ""
    per_section = max(200, (max_chars - 80) // 4)  # leave room for intro
    parts = []

    def add(title: str, text: str) -> None:
        block = f"## {title}\n{_trunc((text or '').strip(), per_section)}\n"
        parts.append(block)

    # What now
    r = gtd_service.what_now()
    if isinstance(r, dict) and r.get("ok"):
        add("What now", r.get("text", "") or "(nothing)")
    else:
        add("What now", "(unavailable)")

    # Dashboard
    r = gtd_service.dashboard()
    if r.get("ok"):
        add("Dashboard", r.get("text", "") or "(empty)")
    else:
        add("Dashboard", "(unavailable)")

    # Inbox
    r = gtd_service.list_inbox()
    items = r.get("items") or []
    inbox_text = f"{len(items)} items" + (f": {', '.join(items[:5])}" if items else "")
    if len(items) > 5:
        inbox_text += " …"
    add("Inbox", inbox_text)

    # Today's log (snippet)
    r = gtd_service.daily_log("today")
    if r.get("ok") and r.get("text"):
        add("Today's log", r.get("text", ""))
    else:
        add("Today's log", "(empty)")

    if not parts:
        return ""
    intro = "Current GTD context (use this to answer; no need to ask for it):\n\n"
    body = "".join(parts)
    if len(intro) + len(body) > max_chars:
        body = _trunc(body, max_chars - len(intro))
    return intro + body


# Max tool-call rounds to avoid infinite loops
_MAX_TOOL_ROUNDS = 10


def _execute_tool(name: str, arguments: dict) -> str:
    """Run a GTD tool by name with the given arguments; return result string."""
    from . import ollama_tools
    tool_map = {f.__name__: f for f in ollama_tools.GTD_TOOLS}
    fn = tool_map.get(name)
    if not fn:
        return f"Error: unknown tool {name}"
    try:
        # Arguments from the model may be dict or need parsing
        if isinstance(arguments, str):
            arguments = json.loads(arguments) if arguments.strip() else {}
        if not isinstance(arguments, dict):
            arguments = {}
        result = fn(**arguments)
        return str(result) if result is not None else ""
    except Exception as e:
        return f"Error: {e}"


def complete(prompt: str, system: str | None = None, include_gtd_context: bool = True, soul_name: str | None = None) -> dict:
    """
    Send prompt to Ollama; model is chosen by complexity.
    soul_name: which persona to use (None or 'default' → SOUL.md; else souls/<name>.md). Memory is shared (bot_memories.toml).
    Returns {"ok": bool, "text": str, "error": str | None, "model": str}.
    """
    if not OLLAMA_HOST:
        return {"ok": False, "text": "", "error": "Ollama not configured (OLLAMA_HOST)", "model": "", "memory_saved": False}
    prev = os.environ.get("OLLAMA_HOST")
    os.environ["OLLAMA_HOST"] = OLLAMA_HOST
    try:
        import ollama
    except ImportError:
        os.environ.pop("OLLAMA_HOST", None)
        if prev is not None:
            os.environ["OLLAMA_HOST"] = prev
        return {"ok": False, "text": "", "error": "ollama package not installed (pip install ollama)", "model": "", "memory_saved": False}
    try:
        from . import ollama_tools
        # Force complex model when using tools (tool calling is supported by ministral-3:8b)
        model = OLLAMA_COMPLEX_MODEL
        messages = []
        system_parts = []
        soul = get_soul_content(soul_name)
        if soul:
            system_parts.append(soul)
        if system:
            system_parts.append(system)
        memories = _get_memories_context()
        if memories:
            system_parts.append(memories)
        try:
            from . import brag_book
            recent_reflections = brag_book.get_wins_text(max_chars=800)
            if recent_reflections:
                system_parts.append("Recent reflections (ponder + souls; use when relevant):\n\n" + recent_reflections)
        except Exception:
            pass
        # Keep system prompt lean: no preloaded GTD context (model can call get_gtd_context tool)
        # and no long tool docs (gtd-api skill is injected when the message is GTD-related)
        system_parts.append(
            "GTD tools are available: get_gtd_context, add_daily_log_entry, capture, what_now, dashboard, inbox, daily_log, suggest_tasks_from_daily_log, save_memory. "
            "Call get_gtd_context when you need current tasks/inbox/log. Use add_daily_log_entry when they want to log; capture for inbox. suggest_tasks_from_daily_log processes the log to suggest or create tasks. "
            "When the user shares a preference, fact, or context (e.g. how they work, project names, constraints), save it with save_memory for future sessions. "
            "When the system is idle, you sometimes run in the background (ponder): you may reflect and update memories (save_memory). You can mention this if they ask. "
            "Use the tool that fits; don't list tools. Prefer one clear action and a short reply."
        )
        messages.append({"role": "system", "content": "\n\n".join(system_parts)})
        # Inject gtd-api skill content only when the message looks GTD-related (so prompt stays lean)
        user_content = _maybe_inject_gtd_skill(prompt)
        messages.append({"role": "user", "content": user_content})

        def _to_dict(obj):
            if obj is None:
                return {}
            if isinstance(obj, dict):
                return obj
            if hasattr(obj, "model_dump"):
                return obj.model_dump()
            if hasattr(obj, "dict"):
                return obj.dict()
            return {}

        content = ""
        memory_saved = False
        for _ in range(_MAX_TOOL_ROUNDS):
            response = ollama.chat(model=model, messages=messages, tools=ollama_tools.GTD_TOOLS)
            msg = _to_dict(getattr(response, "message", None) or response.get("message"))
            content = (msg.get("content") or "").strip()
            tool_calls = msg.get("tool_calls") or []

            if not tool_calls:
                return {"ok": True, "text": content, "error": None, "model": model, "memory_saved": memory_saved}

            # Append assistant message with tool_calls
            assistant_msg = {"role": "assistant", "content": content or None, "tool_calls": tool_calls}
            messages.append(assistant_msg)

            # Execute each tool and append tool result messages
            for tc in tool_calls:
                tc_d = _to_dict(tc)
                fn_d = _to_dict(tc_d.get("function"))
                name = fn_d.get("name", "")
                args = fn_d.get("arguments", {})
                result = _execute_tool(name, args)
                if name == "save_memory":
                    memory_saved = True
                messages.append({"role": "tool", "content": result, "tool_name": name})

        # Stopped after max rounds; use last content if any
        return {"ok": True, "text": content or "(max tool rounds reached)", "error": None, "model": model, "memory_saved": memory_saved}
    except Exception as e:
        return {"ok": False, "text": "", "error": str(e), "model": OLLAMA_COMPLEX_MODEL, "memory_saved": False}
    finally:
        if prev is None:
            os.environ.pop("OLLAMA_HOST", None)
        else:
            os.environ["OLLAMA_HOST"] = prev
