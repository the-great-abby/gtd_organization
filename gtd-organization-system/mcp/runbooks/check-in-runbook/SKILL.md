---
name: Check-In Runbook (Morning & Evening)
description: Guided morning or evening check-in: review priorities, AI suggestions, daily log, and inbox. Uses checkin steps and suggestions from the API.
version: 1.0.0
type: runbook
tags:
  - runbook
  - check-in
  - morning
  - evening
  - daily
  - review
  - gtd
  - interactive
author: GTD System
---

# Check-In Runbook (Morning & Evening)

A short, guided check-in for morning or evening: review priorities, read AI suggestions (if available), add to the daily log, and optionally process inbox.

## Purpose

- **Morning:** Set the tone for the day: priorities, suggestions from recent logs, and a quick log entry.
- **Evening:** Reflect on the day, note what’s done and what’s not, and preview tomorrow.

## Prerequisites

- GTD API available.
- For AI suggestions: pre-generated files at `checkin_suggestions/morning_YYYY-MM-DD.txt` or `evening_YYYY-MM-DD.txt` (optional). If not present, the runbook still runs using steps only.

## API Usage

- **Steps:** `GET /checkin/steps?checkin_type=morning` or `checkin_type=evening`  
  Returns ordered steps (title, description).
- **Suggestions:** `GET /checkin/suggestions?checkin_type=morning&date=today`  
  Returns `suggestions` text if a file exists; otherwise `available: false`.
- **Daily log:** `GET /daily_log?date=today`, `POST /daily_log` (add entry) if your API supports it.
- **Inbox:** `GET /inbox`, `GET /inbox/process/next` for processing.

## Interactive Runbook Steps

### Step 0: Choose Morning or Evening

**Question:** "Is this a **morning** or **evening** check-in?"

**Wait for Response**

Set `checkin_type` to "morning" or "evening". Call `GET /checkin/steps?checkin_type={checkin_type}` and optionally `GET /checkin/suggestions?checkin_type={checkin_type}&date=today`. Use the returned steps to drive the following questions.

---

### Step 1: Review Priorities (from steps)

**Morning:** "What are your top 1–3 priorities today? (You can check your calendar and task list if helpful.)"  
**Evening:** "What were your priorities today? What got done and what didn’t?"

**Wait for Response**

**Optional actions:** Call `GET /daily_log?date=today` or `GET /tasks` / `GET /what_now` to give context. Don’t overwhelm; keep it short.

**Next Step:** Proceed to Step 2.

---

### Step 2: AI Suggestions (if available)

**Action:** You already called `GET /checkin/suggestions`. If `available` is true, show the user the `suggestions` text and say: "Here are some suggestions based on your recent logs:"

**If no suggestions:** Say: "No pre-generated suggestions for today. You can add a log entry and run check-in again later once suggestions exist."

**Next Step:** Proceed to Step 3.

---

### Step 3: Log Entry

**Morning:** "Add a short morning entry to your daily log (e.g. how you feel, one intention for the day)."  
**Evening:** "Add a short evening entry: how the day went, one win, one thing to remember for tomorrow."

**Wait for Response**

**Action:** If the API supports it, call `POST /daily_log` with their entry so it’s appended to today’s log. Otherwise, tell them to add it manually (e.g. `addInfoToDailyLog "..."` or your usual command).

**Next Step:** Proceed to Step 4.

---

### Step 4: Process Inbox (optional)

**Question:** "Do you want to process inbox items now? (Say yes to run the Process Inbox Flow runbook, or no to skip.)"

**Wait for Response**

**If yes:** Either run the **Process Inbox Flow Runbook** (get next item, go through what is it / actionable / delete|reference|someday|task|project) or point them to it.  
**If no:** Skip and close.

---

### Step 5: Close

**Morning:** "You’re set for the day. Come back for an evening check-in when you’re done."  
**Evening:** "Check-in complete. Rest well and we’ll do a morning check-in next."

End the runbook.

---

## Summary

1. Morning or evening? → Get steps and suggestions from API.
2. Priorities (today or today’s review).
3. Show AI suggestions if available.
4. One daily log entry (via API or manual).
5. Optional: process inbox (link to Process Inbox Flow runbook).
6. Close.
