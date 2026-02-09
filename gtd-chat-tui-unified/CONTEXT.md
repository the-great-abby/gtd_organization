# Context: Why This Plan Exists

Short background so a new directory or contributor knows **why** we're doing this and **what we already tried**.

## The Problem

- The GTD system has a **TUI** (Textual) and **chat** (e.g. life_os). Both currently **launch bash wizards** for core flows (Review, Capture, Process, What now).
- In **Cursor’s integrated terminal** (and similar environments), **keyboard input often doesn’t reach the child process**. So when the TUI does `os.execv("/bin/bash", [script])`, the user sees "Choose:" or "Press Enter to continue..." but typing does nothing — the child never receives input.
- That makes the TUI feel broken in the very environment many people use (IDE terminal).

## What We Tried (Before This Plan)

1. **Read from `/dev/tty`** in bash `gtd_pause` — still no input in Cursor.
2. **GTD_TUI_CHILD + 5s auto-advance** — "Press Enter" auto-advances so you’re not stuck, but "Choose:" (typing a number) still doesn’t work.
3. **Restart TUI with same Python** (`_python_exe()`) — fixed "No module named textual" when returning from wizard; didn’t fix input.
4. **Terminal handoff (tcsetpgrp)** — give the wizard subprocess the terminal foreground so it receives keys; when run from `make gtd-tui` we’re not the session leader, so we can’t give the terminal back → TUI got **suspended (SIGTTIN)**. Disabled handoff unless we’re session leader.
5. **Open wizard in Terminal.app** — input works there, but it **breaks the flow** (separate window, context switch). User said they didn’t want that.
6. **TUI-native Review only** — we added a Review sub-screen in the TUI (choices in TUI, run commands via subprocess, show output in TUI). That fixes Review in Cursor but doesn’t fix Capture, Process, What now, or other wizards. User then asked for the **real** redesign: **GTD built into the chat/TUI**, not "launch wizard" at all.

## The Direction We Chose

- **GTD processes as built-in to chat and TUI**: one **backend** (GTD service) that does capture, what now, list inbox, review, process; **TUI and chat** call that backend and show results. No "Choose:" or "Press Enter" in a child process — all interaction in the same app.
- This directory exports that **plan** so a new directory (or repo) can implement it without re-deriving the architecture or context.

## One-Line Summary

**We can’t reliably get terminal input to child processes in Cursor; so we stop relying on it and make GTD native to the TUI and chat via a single backend.**
