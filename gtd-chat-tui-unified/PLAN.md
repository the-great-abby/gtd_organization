# GTD Chat/TUI Unified — Full Plan

## 1. Vision

**GTD processes (capture, review, process inbox, "what should I do now?", etc.) are built into the chat and TUI as native actions.**

- You do **capture** by typing in the TUI or saying "capture: buy milk" in chat — not by launching a bash wizard.
- **"What should I do now?"** is a command or chat question that returns results in the same interface.
- **Process inbox** and **review** are flows inside the TUI/chat (lists, choices, steps) that call a shared backend.
- **One place** for both conversation (chat) and GTD actions (TUI + chat), with no need for terminal input or separate wizard processes.

## 2. Problem We’re Solving

- **Current**: TUI and chat are launchers. Choosing "Review" or "Capture" runs a **bash wizard** (menus, `read`, prompts). In environments like Cursor’s integrated terminal, **keyboard input often doesn’t reach the child process**, so "Choose:" and "Press Enter" don’t work.
- **Workarounds tried**: Terminal handoff (tcsetpgrp) fails when not session leader; opening wizards in Terminal.app works but splits the experience; auto-advance and TUI-native Review help only partly.
- **Target**: GTD is **built in**. All prompts and choices happen in the TUI or chat; the backend only does work and returns data. No `read` in a child process.

## 3. Architecture

### 3.0 Connection to existing infrastructure (yes, we keep it)

**The plan reuses the existing GTD infrastructure.** The new GTD service is an **adapter** that calls the same scripts, config, and file layout — it does not replace them from scratch.

- **Scripts**: The service **calls** existing `bin/gtd-capture`, `bin/gtd-now`, `bin/gtd-review`, `bin/gtd-process`, `bin/gtd-dashboard`, etc. (via subprocess or by sourcing and invoking their logic). No need to reimplement capture, now, review, or process logic in Python on day one.
- **Config**: Uses the same `GTD_BASE_DIR`, `zsh/.gtd_config`, and any other env/config the current scripts use. Paths and config stay as they are.
- **Files**: Inbox, tasks, projects, areas, and other GTD data stay where they are (same dirs and file formats). The service reads/writes the same files the bash scripts use.
- **Optional later**: Individual operations can be reimplemented in Python for speed or clarity, but the plan does **not** require throwing away the old infrastructure. The service connects to it.

So: **yes, it connects to the old existing infrastructure still.** The new layer sits on top and provides a non-interactive, callable API for the TUI and chat.

### 3.1 Backend: GTD Service (single source of truth)

- **What**: A callable layer (Python preferred) that **wraps or calls** existing GTD scripts and returns **data** (and side effects like writing files). No interactive prompts.
- **Where**: New module(s), e.g. `bin/gtd_service.py` or `mcp/gtd_tools.py`, or a small package under `projects/gtd-chat-tui-unified/` if this becomes its own repo.
- **Examples**:
  - `capture(description: str) -> { ok, path?, error? }` — calls `gtd-capture` or writes to inbox using existing paths.
  - `list_inbox() -> [ { path, title, ... } ]` — reads existing inbox dir/list logic.
  - `what_now() -> { summary, tasks[], habits_due?, ... }` — calls `gtd-now` or dashboard logic, parses output.
  - `review_daily()` / `review_weekly()` — call existing `gtd-review daily` / `weekly` or wizard logic, return output text.
  - `process_item(id, action)` — uses existing process-inbox behavior (move, complete, schedule, etc.).
- **Implementation**: **Start by wrapping existing scripts** (subprocess calls to `gtd-capture`, `gtd-now`, etc., with `capture_output=True` and parsing stdout). Replace with direct logic only where it simplifies or speeds things up.

### 3.2 Frontend 1: TUI (Textual)

- **Role**: Primary UI for structured GTD (lists, forms, buttons). Calls the GTD service; never launches a wizard for "Choose:" or "Press Enter".
- **Flows**:
  - **Capture**: Input field in TUI → `service.capture(text)` → show success/error in same screen.
  - **What should I do now?**: Button/command → `service.what_now()` → show result in TUI (we already have dashboard/compact output; wire it to the service).
  - **Process inbox**: TUI gets `list_inbox()`, displays items; user picks and chooses action (complete/schedule/project) → `service.process_item(...)`.
  - **Review**: TUI shows daily/weekly steps or checklist; each step calls the service and displays output in the TUI.
- **No**: `os.execv` to bash for interactive wizards. Optional: keep "terminal" command to open full bash wizard in Terminal.app for power users.

### 3.3 Frontend 2: Chat (e.g. Claude Ask TUI, life_os)

- **Role**: Conversational GTD. User says "capture: buy milk" or "what should I do now?"; the model uses **tools** that call the same GTD service.
- **Mechanism**: MCP tools or skills that map to `capture`, `what_now`, `list_inbox`, `review_daily`, etc. Life OS (or main persona) uses these so GTD is **built into the chat**.
- **Result**: Same backend as TUI; no separate wizard process; all interaction in one chat/TUI surface.

### 3.4 Diagram (logical)

```
┌─────────────────────────────────────────────────────────────┐
│  User                                                        │
└─────────────────────────────────────────────────────────────┘
         │                              │
         ▼                              ▼
┌─────────────────┐            ┌─────────────────┐
│  TUI (Textual)  │            │  Chat (life_os)  │
│  - Capture      │            │  - "capture X"   │
│  - What now     │            │  - "what now?"   │
│  - Process      │            │  - "process inbox│
│  - Review       │            │  - tools/skills  │
└────────┬────────┘            └────────┬────────┘
         │                              │
         └──────────────┬───────────────┘
                        ▼
         ┌──────────────────────────────┐
         │  GTD Service (Python/API)   │
         │  capture, what_now,          │
         │  list_inbox, review_*,        │
         │  process_item, ...            │
         └──────────────┬───────────────┘
                        │
         ┌──────────────┴───────────────┐
         ▼                              ▼
  Existing scripts/              Files (inbox,
  (gtd-capture, gtd-now,          tasks, projects,
   gtd-review, ...)                config)
```

## 4. Phased Implementation

### Phase 1: Minimal service + TUI Capture and What now

- Add a **GTD service** module with:
  - `capture(description)` — wrap or call `gtd-capture` / inbox write; return success/error.
  - `what_now()` — call existing logic (e.g. `gtd-now` or dashboard) and return text or simple struct.
- **TUI**:
  - **Capture**: Dedicated input (or command) that calls `capture(text)` and shows result in TUI.
  - **What now**: Already partially there (dashboard); wire to `what_now()` and show in TUI.
- **Deliverable**: User can capture and see "what now" entirely inside the TUI; no bash read.

### Phase 2: Process inbox in TUI

- Service: `list_inbox()`, `process_item(id, action)` (or equivalent).
- TUI: Screen that lists inbox items from `list_inbox()`; user selects item and action (complete, schedule, move to project, etc.); TUI calls service and refreshes list.
- **Deliverable**: Process inbox without launching the bash process inbox wizard.

### Phase 3: Review flows in TUI

- Service: `review_daily()`, `review_weekly()` (and optionally more) returning output text or step-by-step data.
- TUI: Review "screen" or steps that call these and display output; "Continue" / "Back" in TUI only.
- **Deliverable**: Daily/weekly review usable entirely in TUI.

### Phase 4: Chat tools (MCP or skills)

- Expose the same service (or a thin HTTP/API layer) as **tools** the chat can call: e.g. `gtd_capture`, `gtd_what_now`, `gtd_list_inbox`, `gtd_review_daily`.
- Life OS (or main) persona is configured to use these tools so "capture …", "what should I do now?", "process my inbox" work in chat.
- **Deliverable**: GTD built into the chat as first-class actions.

### Phase 5 (optional): Unify further

- Shared session/context between TUI and chat (e.g. same "life OS" session).
- Optional: deprecate or hide "launch wizard" paths in favor of TUI/chat-native flows.

## 5. API Sketch (GTD Service)

```python
# Conceptual; actual names and signatures can vary.

def capture(description: str, base_dir: str | None = None) -> dict:
    """Add item to inbox. Returns { "ok": bool, "path": str | None, "error": str | None }."""
    ...

def list_inbox(base_dir: str | None = None) -> list[dict]:
    """List inbox items. Returns [ { "path", "title", "id"?, ... } ]."""
    ...

def what_now(base_dir: str | None = None) -> dict | str:
    """Get "what should I do now?" content. Returns text or structured summary."""
    ...

def review_daily(base_dir: str | None = None) -> dict | str:
    """Run daily review logic; return output text or structured result."""
    ...

def review_weekly(base_dir: str | None = None) -> dict | str:
    """Run weekly review logic; return output text or structured result."""
    ...

def process_item(item_id: str, action: str, **kwargs) -> dict:
    """Apply action to an inbox item (e.g. complete, schedule, project)."""
    ...
```

- All functions take an optional `base_dir` (GTD_BASE_DIR) so they work in any environment.
- Return types can start as plain text for simplicity and evolve to structs.

## 6. Current State (Context for Implementation)

- **TUI**: `bin/gtd-wizard-tui.py` (Textual). Has home, menu, **TUI-native Review sub-screen** (choices in TUI, run commands via subprocess, show output in TUI). Other menu items still **execute_menu_item** → execv to bash wizard (so "Choose:" can fail in Cursor).
- **Chat**: `bin/claude-ask-tui`, life_os persona; MCP/skills in `mcp/`. No GTD-specific tools yet that mirror the planned service.
- **Bash**: `bin/gtd-capture`, `bin/gtd-now`, `bin/gtd-review`, `bin/gtd-process`, `bin/gtd-wizard`, many `gtd-wizard-*.sh` scripts. These are the current "backend"; the plan is to call them from the service (or reimplement) and never rely on their interactive prompts in the primary UX.
- **Config**: `zsh/.gtd_config`, `GTD_BASE_DIR`; paths in `bin/` and scripts assume dotfiles layout.

## 7. Where to Put New Code (if in this repo)

- **GTD service**: e.g. `bin/gtd_service.py` or `mcp/gtd_tools.py` (if MCP-first). Alternatively under `projects/gtd-chat-tui-unified/service/` if this plan is developed in that directory first.
- **TUI changes**: `bin/gtd-wizard-tui.py` — add screens that call the service instead of execv for capture, what now, process, review.
- **Chat tools**: New MCP tools or skills under `mcp/` that call the GTD service (or the same Python API).

## 8. Success Criteria

- User can **capture** from the TUI and from chat without launching a wizard.
- User can get **"what should I do now?"** in the TUI and in chat without terminal input.
- User can **process inbox** and run **review** (at least daily/weekly) from the TUI (and optionally chat) without "Choose:" or "Press Enter" in a child process.
- One **backend** (GTD service) used by both TUI and chat; no duplicate logic for core flows.

## 9. References (in this repo)

- TUI: `bin/gtd-wizard-tui.py`
- Chat / life_os: `bin/claude-ask-tui`, persona and MCP config
- GTD scripts: `bin/gtd-capture`, `bin/gtd-now`, `bin/gtd-review`, `bin/gtd-process`, `bin/gtd-dashboard`, `bin/gtd-common.sh`
- Review wizard (current): `bin/gtd-wizard-outputs.sh` (`review_wizard`), TUI-native Review in `gtd-wizard-tui.py` (Review sub-screen)

---

*Exported so a new directory can pick up and run with this idea. Last updated with plan as of the export.*
