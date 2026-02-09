# GTD Chat/TUI Unified — Phased Checklist

Use this as a runnable checklist when implementing the plan in PLAN.md.

---

## Phase 1: Minimal service + TUI Capture and What now

- [ ] Create GTD service module (e.g. `bin/gtd_service.py` or `projects/gtd-chat-tui-unified/service/gtd_service.py`)
  - [ ] `capture(description: str, base_dir: str | None = None) -> dict`
  - [ ] `what_now(base_dir: str | None = None) -> str | dict`
  - [ ] Use `GTD_BASE_DIR` from env or parameter; wrap existing `gtd-capture` / inbox and `gtd-now` or dashboard logic
- [ ] TUI: Add Capture flow
  - [ ] Input or command that sends text to `capture(...)` and shows success/error in TUI (no execv)
- [ ] TUI: Wire “What should I do now?” to service
  - [ ] Call `what_now()` and display result in existing dashboard/compact area or dedicated block
- [ ] Manual test: capture and what-now work entirely in TUI, no bash prompts

---

## Phase 2: Process inbox in TUI

- [ ] Service: `list_inbox(base_dir=...) -> list[dict]`
- [ ] Service: `process_item(item_id, action, **kwargs) -> dict` (or equivalent)
- [ ] TUI: Process inbox screen
  - [ ] List from `list_inbox()`; user selects item and action
  - [ ] Call service to apply action; refresh list
- [ ] Manual test: process inbox without launching bash wizard

---

## Phase 3: Review flows in TUI

- [ ] Service: `review_daily(base_dir=...)`, `review_weekly(base_dir=...)` returning output text or struct
- [ ] TUI: Review screen/steps that call service and show output; navigation (Continue/Back) in TUI only
- [ ] Manual test: daily/weekly review in TUI only

---

## Phase 4: Chat tools (MCP or skills)

- [ ] Expose GTD service as tools (e.g. MCP server or skills)
  - [ ] `gtd_capture`, `gtd_what_now`, `gtd_list_inbox`, `gtd_review_daily` (and others as needed)
- [ ] Configure life_os (or main) persona to use these tools
- [ ] Manual test: “capture …”, “what should I do now?”, “process my inbox” in chat

---

## Phase 5 (optional): Unify further

- [ ] Decide whether to keep “terminal” (open full wizard in Terminal.app) as optional path
- [ ] Document and, if desired, deprecate direct “launch wizard” for core flows

---

*Copy this checklist into your working repo and tick items as you go.*
