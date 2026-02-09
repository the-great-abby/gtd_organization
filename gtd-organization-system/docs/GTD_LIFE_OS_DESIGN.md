# GTD as a Life OS – Design

**Goal**: Make the GTD tools feel like a **life OS** in the terminal: one place that orients you, shows your day, and lets you act—via commands or the TUI—without feeling like “a bunch of separate tools.”

---

## What You Have Today

- **CLI**: `gtd` / `gtd-cli` with many subcommands (`gtd capture`, `gtd now`, `gtd review`, etc.).
- **TUI**: `gtd-wizard-tui` – menu of wizard options + status panel (dashboard) on the right.
- **Pieces**: `gtd-dashboard`, `gtd-now`, `gtd-welcome`, `gtd-morning-context`, etc.

So the **parts** of a life OS exist; the **glue and default experience** are what’s missing.

---

## The Gap (Why It Doesn’t Feel Like a Life OS Yet)

1. **No single “home”**
   - `gtd` with no args → usage text. You don’t land in “your day.”
   - TUI opens to a **long menu**. The status panel shows dashboard content, but the primary focus is “pick a tool,” not “here’s your context.”

2. **Context isn’t first**
   - A life OS should answer: *What’s going on? What should I do? What’s due?*
   - Right now you have to know to run `gtd-dashboard`, `gtd-now`, or open the TUI and look at the side panel.

3. **Entry points are scattered**
   - “Home” could be dashboard, `gtd-now`, or welcome. They’re separate commands; there’s no single default.

4. **TUI = menu-first, not day-first**
   - Ideal: land on “today” (greeting + focus + quick actions), then “full menu” as one option.
   - Current: land on full menu, with dashboard as a side panel.

---

## Proposals

### 1. `gtd` with no args = Home (implemented)

- **Behavior**: Running `gtd` with no arguments shows a **home** view instead of usage.
- **Content**: Use the existing dashboard in compact form (inbox, tasks, projects, date/time, maybe 1–2 lines of “what now”) so you’re oriented immediately.
- **Subcommands unchanged**: `gtd capture "x"`, `gtd now`, etc. still go through `gtd-cli`.

So:
- `gtd` → home (compact dashboard).
- `gtd <cmd> ...` → same as today (`gtd-cli <cmd> ...`).

### 2. TUI: Home as default screen ✅ (implemented)

- **Landing**: First screen = “Today” (time-aware greeting + dashboard stats + quick actions), not the full menu.
- **Quick actions**: Capture, Process inbox, What now?, Review, and **Full menu** to open the full wizard menu.
- **Shortcuts**: `m` = Full menu, `h` = Home, `r` = Refresh current view.

### 3. Time-aware greeting ✅ (implemented)

- Greeting uses time of day (morning / afternoon / evening) and user name from `GTD_USER_NAME` (env or `.gtd_config`):
  - Morning (5–12): “Good morning, Abby.”
  - Afternoon (12–17): “Good afternoon, Abby.”
  - Evening: “Good evening, Abby.”
- Shown on the TUI home screen; CLI home can add this later if desired.

### 4. Unified `gtd` semantics (optional)

- `gtd` → home.
- `gtd tui` → open TUI (so `gtd` is the single entry command).
- `gtd now`, `gtd capture`, etc. → already consistent.

No need to rename existing scripts; just route `gtd tui` to `gtd-wizard-tui`.

---

## Summary

| Change | Purpose | Status |
|--------|--------|--------|
| **`gtd` no-args = home** | One command to “open” the life OS and see your day. | ✅ |
| **TUI home screen** | Land in “today” + quick actions, menu as secondary. | ✅ |
| **Time-aware greeting** | Makes the system feel context-aware. | ✅ |
| **`gtd tui`** | Single entry command for both CLI and TUI. | ✅ |

Quick action keys (e.g. C/N/R for Capture/Now/Review) were left out for now; you can add them later if you want.

---

## Chat with the system

### `gtd chat` ✅

- Runs **Claude Ask TUI** with the **Life OS** persona: the AI responds as your GTD life OS (concise, terminal-style, suggests commands like `gtd now`, `gtd capture`, etc.).
- **Usage**: `gtd chat` or `gtd chat "what should I do?"`.

### Command bar in TUI ✅

- On the **home screen** there is a **command bar** at the bottom.
- Type a short command and press Enter (terminal-style):
  - **now** / **what now** → What should I do now?
  - **review** → Review (daily/weekly)
  - **process** / **inbox** → Process inbox
  - **capture** → Capture to inbox
  - **menu** / **m** → Full menu
- Unknown input shows a hint: *Try: now, review, process, capture, menu*.
