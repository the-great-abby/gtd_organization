---
name: Process Inbox Flow Runbook
description: Guided GTD process-inbox flow. One item at a time: what is it, is it actionable, then delete/reference/someday or turn into task/project. Uses API inbox and process endpoints.
version: 1.0.0
type: runbook
tags:
  - runbook
  - process
  - inbox
  - gtd
  - workflow
  - interactive
author: GTD System
---

# Process Inbox Flow Runbook

A step-by-step flow to process inbox items using the GTD methodology. Use this runbook to clear your inbox one item at a time with clear decisions at each step.

## Purpose

- Process each inbox item with the classic GTD questions: What is it? Is it actionable?
- Route items to: delete, reference, someday/maybe, or into a task/project.
- Use the API to get the next item and apply the chosen action.

## Prerequisites

- GTD API available (e.g. `GTD_API_URL` set or API running).
- Inbox may be empty; the flow handles that.

## API Usage

- **Get next item and flow steps:** `GET /inbox/process/next`  
  Returns `item` (id, filename, preview), `count`, and `flow_steps`.
- **Apply action:** `POST /inbox/{item_id}/process` with body `{"action": "delete"|"reference"|"someday"|"complete"|"project"|"task", ...}`.  
  For "project" include `project_name` (or `project`). For "task" you can include `next_action`, `context`, `energy`, `priority`.

## Interactive Runbook Steps

### Step 1: Get Next Inbox Item

**Action:** Call `GET /inbox/process/next` (or equivalent: get next inbox item and process flow steps).

**If count is 0:**  
Tell the user: "Your inbox is empty. Nothing to process right now." and end the runbook.

**If there is an item:**  
Show the user the **preview** of the item (first ~500 chars) and say: "Here’s the next inbox item. We’ll process it step by step."

**Next Step:** Proceed to Step 2.

---

### Step 2: What Is It?

**Question:** "In one sentence, what is this item? (Brief description.)"

**Wait for Response**

**What to do:** Note their description for context. No API call yet.

**Next Step:** Proceed to Step 3.

---

### Step 3: Is It Actionable?

**Question:** "Is it actionable? That is, do you need to *do* something with it?  
- **Yes** – I need to do something.  
- **No** – It’s reference, trash, or someday/maybe."

**Wait for Response**

**If No (not actionable):** Go to Step 4 (Non-Actionable).  
**If Yes (actionable):** Go to Step 5 (Actionable).

---

### Step 4: Non-Actionable – What To Do?

**Question:** "What should we do with it?  
1) **Delete** (trash)  
2) **Reference** (file for later)  
3) **Someday/Maybe**"

**Wait for Response**

**Action:** Call `POST /inbox/{item_id}/process` with:
- `action: "delete"` or `"reference"` or `"someday"` as chosen.

Then say: "Done. Next inbox item?" and either go back to Step 1 (get next item) or end if they want to stop.

---

### Step 5: Actionable – Under 2 Minutes?

**Question:** "If you did it right now, would it take less than 2 minutes?  
- **Yes** – Do it now, then we’ll mark it done.  
- **No** – We’ll turn it into a task or project."

**Wait for Response**

**If Yes:** Tell them to do it now. Then call `POST /inbox/{item_id}/process` with `action: "complete"` (or move to archive as done). Then go back to Step 1 or end.

**If No:** Proceed to Step 6.

---

### Step 6: Project or Task?

**Question:** "Does it need more than one step (a **project**) or is it a single **task**?  
- **Project** – multiple steps; we’ll create/link a project.  
- **Task** – one next action."

**Wait for Response**

**If Project:**  
Ask for a project name (or choose existing). Call `POST /inbox/{item_id}/process` with `action: "project"` and `project_name` (or `project`). Then go back to Step 1 or end.

**If Task:**  
Proceed to Step 7.

---

### Step 7: Next Action and Context (Task)

**Question:** "What’s the very next physical action? (One sentence.) Optional: context (e.g. computer, home), energy level, or priority if you want to set them."

**Wait for Response**

**Action:** Call `POST /inbox/{item_id}/process` with:
- `action: "task"`
- Optionally `next_action`, `context`, `energy`, `priority` from their answer.

Then say: "Task created. Next inbox item?" and go back to Step 1 or end.

---

## Summary

1. Get next item (`/inbox/process/next`).
2. What is it? (describe)
3. Actionable? Yes → 5; No → 4.
4. Non-actionable: delete | reference | someday → POST process → next item.
5. Under 2 min? Yes → do it + complete → next; No → 6.
6. Project or task? Project → POST process project → next; Task → 7.
7. Next action (+ optional context) → POST process task → next item.

Repeat from Step 1 until inbox is empty or the user stops.
