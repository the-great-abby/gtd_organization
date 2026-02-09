# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

**GTD Chat/TUI Unified** is a Getting Things Done (GTD) application that integrates GTD processes (capture, what now, inbox, review) directly into a TUI and chat interface. It wraps existing GTD scripts from `gtd-organization-system` and exposes them via a Python service layer, eliminating the need for separate interactive bash wizards.

**Key principle**: GTD is built-in, not launched. All prompts, lists, and choices happen in the TUI or chat; the backend only does work and returns data.

## Setup & Development Commands

### Installation and Running

```bash
make setup        # Create .venv and install dependencies (textual, ollama)
make run          # Run the TUI (capture + what now + dashboard)
make test         # Quick sanity check (config + service work)
make clean        # Remove .venv and __pycache__
```

### Running Services

```bash
make api-local      # Run local GTD API server (port 8766)
make chat           # Run chat server (port 5050) for in-Docker chat
```

### Docker

```bash
make docker-build   # Build Docker image
make docker-run     # Run TUI in Docker (requires GTD_REPO_PATH)
make docker-chat    # Run chat API in Docker; use TUI on host with CHAT_API_URL
make docker-up      # Run chat + TUI in Docker (GTD API on host)
make docker-up-full # Run full stack in Docker (gtd-api + chat + TUI)
```

### Testing

Tests live in `service/test_*.py`. Run with:
```bash
pytest service/
# or for single file:
pytest service/test_gtd_service.py -v
```

## Architecture

### High-Level Structure

```
┌─────────────────────────────────────────┐
│  TUI (tui/app.py)                       │
│  - Capture input field                  │
│  - What now / dashboard                 │
│  - Inbox / tasks / projects             │
│  - Process inbox flow                   │
│  - Persona/soul switching               │
│  - Chat integration (idle pondering)    │
└────────────────┬────────────────────────┘
                 │
┌────────────────┼────────────────────────┐
│  Service Layer (service/)                │
├────────────────┴────────────────────────┤
│  • gtd_service.py     (GTD operations)  │
│  • api_client.py      (HTTP to API)     │
│  • chat_client.py     (HTTP to chat)    │
│  • gtd_commands.py    (command parsing) │
│  • gtd_api_server.py  (local API)       │
│  • chat_server.py     (chat + ponder)   │
│  • ollama.py          (LLM calls)       │
│  • ollama_tools.py    (tool defs)       │
└────────────────┬────────────────────────┘
                 │
      ┌──────────┴──────────┐
      ▼                     ▼
  GTD API             Ollama
  (gtd-organization-  (LLM for
   system)            advice, chat)
```

### Key Modules

#### `config.py`
Resolves configuration and paths:
- `GTD_REPO_ROOT`: Path to `gtd-organization-system` (default: `../gtd-organization-system` or `~/code/gtd-organization-system`)
- `GTD_API_URL`: HTTP endpoint for GTD API (default: `http://127.0.0.1:8765`); set empty to use bin scripts
- `GTD_BASE_DIR`, `SECOND_BRAIN_DIR`, `DAILY_LOGS_DIR`: Data directories for GTD files
- `OLLAMA_HOST`, `OLLAMA_SIMPLE_MODEL`, `OLLAMA_COMPLEX_MODEL`: LLM settings
- `CHAT_API_URL`: Optional remote chat backend (e.g., Docker)
- `bin_path(name)`: Helper to resolve GTD script paths

**Environment variables**: Set in `.env` or `.env.example` (do not commit `.env`).

#### `service/gtd_service.py`
The core GTD adapter. Wraps or calls `gtd-organization-system` scripts and returns structured data:
- `capture(description)` → `{ok, path, error, output}`
- `what_now()` → `{ok, output, next_actions}`
- `list_inbox()` → `[{path, title, ...}]`
- `list_tasks()`, `list_projects()` → lists from GTD files
- `process_inbox_item(item_path, action)` → Move/complete/schedule inbox item
- `review_daily()`, `review_weekly()` → Review flow with steps
- `daily_log()`, `add_daily_log_entry()` → Daily log management
- `list_runbooks()`, `get_runbook_content()` → Runbook access
- `list_skills()`, `get_skill_content()` → Skill/tool definitions

**Pattern**: Uses `api_client.py` if `GTD_API_URL` is set; otherwise calls bin scripts via subprocess. Prefer API (faster, safer).

#### `service/api_client.py`
HTTP client to the GTD API. Wraps API calls with error handling.
- Calls `/capture`, `/what-now`, `/inbox`, `/tasks`, `/process`, etc. on the GTD API.
- Falls back gracefully if the API is unavailable.

#### `service/chat_server.py`
HTTP server for chat + pondering. Runs on port 5050 by default.
- `POST /complete` → Ollama completion with tools (capture, get_gtd_context, save_memory)
- `GET /souls` → List available personas
- `GET /health` → Liveness check
- **Ponder cycle**: When idle (no requests), runs background reflection using `PONDER_SEEDS` and saves to `ponder_log.toml`.

**Key env vars**:
- `PONDER_IDLE_WAIT_SEC` (60): Wait before considering queue idle
- `PONDER_INTERVAL_SEC` (300): Interval between ponder cycles; 0 = disable

#### `service/ollama.py`
Low-level Ollama integration:
- `call_ollama(model, prompt, tools, soul_name)` → Returns completion text and tool calls
- `Tool` dataclass for tool definitions
- Handles streaming, JSON parsing, and tool use

#### `tui/app.py`
The TUI application (Textual). Features:
- **Input field at bottom**: Type captures, commands, or chat
- **What now block**: Shows next actions, refreshable with `r`
- **Command dispatch**: Recognizes GTD commands (capture, what now, inbox, dashboard, advice, souls, etc.)
- **Persona/soul switching**: `souls` lists available personas; `soul <n>` or `soul <name>` to switch
- **Advice**: `advice <question>` asks the current persona; `advice @<n> <question>` picks a persona for one query
- **Unknown commands**: Sent to Ollama (or remote chat API) for completion
- **Skills and runbooks**: Browse with `skills` and `runbooks`; open with `skill <n>` and `runbook <n>`
- **Help and commands**: `help` or `commands` shows full list; `debug` commands for troubleshooting

**Shortcuts**:
- `Tab`: Command/word completion
- `↑↓`: Command history
- `r`: Refresh what now
- `q` or Ctrl+C: Quit

## Configuration & Environment

### `.env` and `.env.example`

The project uses a `.env` file for local configuration. `.env.example` documents all options. Common variables:

```bash
# GTD Backend
GTD_ORGANIZATION_SYSTEM_REPO=/path/to/gtd-organization-system  # default: ../gtd-organization-system
GTD_API_URL=http://127.0.0.1:8765                              # default: set; empty to use bin scripts
GTD_BASE_DIR=$HOME/Documents/gtd                               # GTD data directory
SECOND_BRAIN_DIR=$HOME/Documents/Second Brain                  # Notes directory
DAILY_LOGS_DIR=$HOME/Documents/daily logs                      # Daily log directory

# Chat & LLM
CHAT_API_URL=                                                  # Optional: remote chat backend (Docker)
OLLAMA_HOST=http://127.0.0.1:11434                             # Ollama server
OLLAMA_SIMPLE_MODEL=gemma3:1b                                  # Quick model for completions
OLLAMA_COMPLEX_MODEL=ministral-3:8b                            # Better model for advice/complex tasks
OLLAMA_GTD_CONTEXT_MAX_CHARS=2000                              # Preload GTD context in prompts

# Chat Server
PONDER_IDLE_WAIT_SEC=60                                        # Idle wait before ponder cycle
PONDER_INTERVAL_SEC=300                                        # Interval between ponders (0 = disabled)
CHAT_COMPLETE_TIMEOUT=600                                      # Timeout for /complete (10 min default)
```

### Docker Configuration

Docker support via `docker-compose.yml`:
- **env_file: .env** passes variables from `.env` into containers
- `OLLAMA_HOST` defaults to `host.docker.internal:11434` when running in Docker
- GTD API can run on host or in container (see `make docker-up-full`)
- Mount `GTD_BASE_DIR`, `SECOND_BRAIN_DIR`, `DAILY_LOGS_DIR` so APIs can read files

See `DOCKER.md` for detailed Docker troubleshooting (especially on Mac).

## Cursor Rules & Development Practices

Located in `.cursor/rules/`:

### 1. **TDD and Docs Sync** (`tdd-and-docs-sync.mdc`)
- Add or update tests when adding/changing behavior
- Keep documentation in sync: if behavior changes, update README, PLAN, `.env.example`, etc.
- Tests live in `service/test_*.py` and run via `pytest`

### 2. **Numbered Lists** (`numbered-lists.mdc`)
- Display lists as numbered (1-based): `1. item`, `2. item`, …
- Support selection by number in commands: `advice @<n> <question>`, `runbook 2`, `skill <n>`
- Store the displayed list so number lookups work

### 3. **Docker .env Pass-Through** (`docker-env-pass-through.mdc`)
- Use `env_file: .env` in `docker-compose.yml` so variables flow through automatically
- Only override in `environment:` when necessary (e.g., container-specific paths)
- Document new vars in `.env.example`

## Data Flow & Command Execution

### TUI Command Flow

1. User types command in input field (e.g., `capture buy milk` or `what now`)
2. TUI parses the command via `gtd_commands.py`
3. If recognized GTD command: call `service.<function>()` directly (e.g., `service.capture()`)
4. If unknown: send to Ollama (or remote chat API) for completion
5. Result displayed in chat/log area (or new view)

### Chat/Ollama Flow

1. User asks a question or types a command in chat
2. TUI sends to `chat_client.py` or `chat_server.py` (if Ollama is local)
3. Ollama model responds; if the model calls a tool (e.g., `capture`, `get_gtd_context`):
   - `ollama_tools.py` defines tool schemas
   - Model response includes tool calls; TUI/server executes them
   - Results fed back to Ollama to refine the response
4. Final text shown to user

## Important Notes

### API vs. Scripts

- **Prefer API**: If `GTD_API_URL` is set, `gtd_service.py` uses the API (faster, safer). Otherwise falls back to bin scripts via subprocess.
- **Script wrapping**: Early in development, functions call `bin/gtd-capture`, `bin/gtd-now`, etc. over subprocess. Later, logic can be reimplemented in Python if needed.
- **No reimplementation**: The plan does **not** require reimplementing all GTD logic from scratch. Adapt and wrap existing infrastructure.

### Personas / Souls

- Personas are Python classes or YAML/JSON definitions in `souls/` directory
- `life_os` is the default persona (typically a multimodal assistant)
- Each persona has its own memory/context (stored in `bot_memories.toml`)
- TUI can switch personas with `soul <name>` or `soul <n>` (numbered from `souls` list)

### Memory & Ponder

- **Memory**: Personas can save context to `bot_memories.toml` via `save_memory` tool
- **Ponder**: Chat server runs idle-time reflection cycles using `PONDER_SEEDS`; log in `ponder_log.toml`
- Both mechanisms are optional and controlled by env vars

### Testing

- Tests in `service/test_*.py`
- `config.py` must locate GTD repo and key bin scripts (`gtd-capture`, `gtd-now`)
- Sanity test: `make test` checks config and runs a quick service call
- Full test: `pytest service/` (requires GTD repo + API or scripts available)

## File Structure (Non-Exhaustive)

```
.
├── Makefile                   # Build/run/test targets
├── .env.example               # Configuration template
├── docker-compose.yml         # Docker services (TUI, chat, GTD API)
├── Dockerfile                 # TUI Docker image
├── config.py                  # Path + env resolution
├── run_tui.py                 # Entry point: runs TUI
├── tui/
│   ├── __init__.py
│   └── app.py                 # Textual TUI app (main UI)
├── service/
│   ├── __init__.py            # Exports public functions
│   ├── gtd_service.py         # GTD adapter (core logic)
│   ├── api_client.py          # HTTP client to GTD API
│   ├── chat_client.py         # HTTP client to chat server
│   ├── gtd_commands.py        # Command parsing & routing
│   ├── gtd_api_server.py      # Local GTD API (optional)
│   ├── chat_server.py         # Chat + ponder HTTP server
│   ├── ollama.py              # Ollama integration
│   ├── ollama_tools.py        # Tool definitions for Ollama
│   ├── tui_skills.py          # Skill/runbook browsing
│   ├── test_gtd_service.py    # Tests for gtd_service
│   └── test_chat_server.py    # Tests for chat_server
├── souls/                     # Persona definitions
├── .cursor/rules/             # Cursor IDE rules (TDD, numbered lists, Docker)
├── PLAN.md                    # Vision & architecture
├── PHASES.md                  # Implementation phases
├── CONTEXT.md                 # Why this plan exists
├── DOCKER.md                  # Docker troubleshooting
├── PONDER_LOOP.md             # Ponder cycle design
├── README.md                  # User guide
└── ponder_log.toml            # Log of idle-time pondering (generated)
```

## Common Development Tasks

### Adding a New GTD Command

1. **Define the function** in `service/gtd_service.py` (e.g., `def my_command() -> dict`)
2. **Add entry** to `GTD_COMMANDS` in `service/gtd_commands.py` (primary name, handler, help text, aliases)
3. **Wire in TUI** in `tui/app.py` `_handle_command()` to call and display result
4. **Test**: Create `test_*` in `service/test_gtd_service.py` or test the command manually
5. **Update docs**: Add to `.env.example` if config is needed; update help text in PLAN.md or README

### Running a Single Test

```bash
pytest service/test_gtd_service.py::test_capture_success -v
```

### Debugging Configuration Issues

```bash
make test         # Quick check that config and service work
python -c "from config import *; print(f'GTD_REPO_ROOT={GTD_REPO_ROOT}, GTD_API_URL={GTD_API_URL}')"
```

### Using Remote Chat Backend (Docker)

1. Start chat server in Docker: `make docker-chat`
2. Set on host: `export CHAT_API_URL=http://127.0.0.1:5050`
3. Run TUI: `make run`
4. TUI will use remote chat server instead of local Ollama

### Adding a Cursor Rule

1. Create `.mdc` file in `.cursor/rules/`
2. Include YAML front matter with `description` and `globs` (file patterns)
3. Document the rule and examples in Markdown

## Key Design Decisions

1. **No interactive bash in the TUI**: All prompts and choices are in the TUI or chat; the backend only returns data.
2. **Adapter pattern**: GTD service wraps existing scripts; no need to reimplement from scratch.
3. **API-first**: When `GTD_API_URL` is set, use HTTP; otherwise fall back to subprocess.
4. **Single source of truth**: `GTD_COMMANDS` registry is the primary command list; TUI help and dispatching both use it.
5. **Numbered lists**: Commands can reference list items by number (e.g., `soul 2`, `advice @3`), making the TUI more discoverability-friendly.
6. **Ponder as idle work**: The chat server performs reflection when idle; results logged separately so the user can review them later.

## References

- **PLAN.md**: Full vision, architecture, and phases
- **PHASES.md**: Implementation checklist
- **CONTEXT.md**: Why this project exists and what was tried
- **README.md**: User guide and quick start
- **DOCKER.md**: Docker setup and troubleshooting
- **PONDER_LOOP.md**: Idle-time reflection design
