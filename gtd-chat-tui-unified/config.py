"""Resolve path to gtd-organization-system (scripts and config)."""
import os
from pathlib import Path

# TUI uses GTD API by default. Set GTD_API_URL= (empty) to use bin script wrappers instead.
_DEFAULT_API_URL = "http://127.0.0.1:8765"
GTD_API_URL = os.environ.get("GTD_API_URL", _DEFAULT_API_URL).strip().rstrip("/") or None

# Repo containing bin/gtd-capture, bin/gtd-now, zsh/.gtd_config
def get_gtd_repo_root() -> Path:
    env = os.environ.get("GTD_ORGANIZATION_SYSTEM_REPO")
    if env:
        return Path(env).resolve()
    # Default: sibling of this project
    this = Path(__file__).resolve().parent
    sibling = this.parent / "gtd-organization-system"
    if sibling.is_dir():
        return sibling
    return Path(os.path.expanduser("~/code/gtd-organization-system"))

GTD_REPO_ROOT = get_gtd_repo_root()

# Data dirs (used by API / tools; mount these in Docker so the API can read them)
# GTD data: inbox, tasks, projects (default ~/Documents/gtd)
GTD_BASE_DIR = os.environ.get("GTD_BASE_DIR", "").strip() or str(Path.home() / "Documents" / "gtd")
# Second Brain / PKM notes (default ~/Documents/Second Brain)
SECOND_BRAIN_DIR = os.environ.get("SECOND_BRAIN_DIR", "").strip() or str(Path.home() / "Documents" / "Second Brain")
# Daily logs (default ~/Documents/daily logs)
DAILY_LOGS_DIR = os.environ.get("DAILY_LOGS_DIR", "").strip() or str(Path.home() / "Documents" / "daily logs")

# Ollama: optional LLM for unknown commands. Set OLLAMA_HOST= to disable.
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").strip().rstrip("/") or None
OLLAMA_SIMPLE_MODEL = os.environ.get("OLLAMA_SIMPLE_MODEL", "gemma3:1b").strip() or "gemma3:1b"
OLLAMA_COMPLEX_MODEL = os.environ.get("OLLAMA_COMPLEX_MODEL", "ministral-3:8b").strip() or "ministral-3:8b"
# Max chars of preloaded GTD context in each request (what now, dashboard, inbox, daily log). 0 = no preload.
OLLAMA_GTD_CONTEXT_MAX_CHARS = int(os.environ.get("OLLAMA_GTD_CONTEXT_MAX_CHARS", "2000") or "0")

# Optional: when set, the TUI sends unknown-command prompts to this HTTP API instead of calling Ollama in-process.
# Use when the chat backend runs in Docker and the TUI (or another GUI) runs on the host.
CHAT_API_URL = os.environ.get("CHAT_API_URL", "").strip().rstrip("/") or None
# Timeout in seconds for POST /complete (advice, unknown commands). Default 600 (10 min) so quality/large models can finish.
_CHAT_TIMEOUT_DEFAULT = "600"
CHAT_COMPLETE_TIMEOUT = int(os.environ.get("CHAT_COMPLETE_TIMEOUT", _CHAT_TIMEOUT_DEFAULT) or _CHAT_TIMEOUT_DEFAULT)


def bin_path(name: str) -> Path:
    return GTD_REPO_ROOT / "bin" / name
