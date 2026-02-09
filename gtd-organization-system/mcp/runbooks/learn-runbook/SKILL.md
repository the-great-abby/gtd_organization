---
name: Learn GTD & Organization System Runbook
description: Guided learning for GTD, Second Brain, Zettelkasten, and related topics. Lists topics and delivers short lessons; for full interactive lessons use gtd-learn locally.
version: 1.0.0
type: runbook
tags:
  - runbook
  - learn
  - gtd
  - education
  - topics
  - interactive
author: GTD System
---

# Learn GTD & Organization System Runbook

A runbook to learn core concepts: capture, process, tasks, projects, review, logging, contexts, energy, Second Brain, Zettelkasten, unified system, personas, command-line, and tmux. The API returns topic metadata and short descriptions; for full interactive lessons with Mistress Louiza use `gtd-learn` in your terminal.

## Purpose

- List available learning topics.
- Deliver a short, actionable description for each topic.
- Point users to `gtd-learn` for the full interactive experience (menu, lessons, Q&A).

## Prerequisites

- GTD API available.
- For full lessons: run `gtd-learn` (or `make gtd-learn`) locally when you want the full instructor flow.

## API Usage

- **List topics:** `GET /learn/topics`  
  Returns `topics`: list of topic slugs.
- **Topic lesson/metadata:** `GET /learn/topic/{topic}`  
  Returns short description and topic name. Use this for a quick “what is X?” in the runbook.

## Available Topics (from API)

After calling `GET /learn/topics`, use the returned list. Typical topics include:

- **capture** – Get everything out of your head into the inbox.
- **process** – Clarify what each item is and what to do with it.
- **tasks** – Single next actions with context, energy, priority.
- **projects** – Outcomes that need more than one step.
- **review** – Daily and weekly review to keep the system trusted.
- **logging** – Daily log and reflection.
- **contexts** – Where you are (home, computer, errands) for doing tasks.
- **energy** – Match tasks to your energy level.
- **second-brain** – PKM and reference (Tiago Forte).
- **zettelkasten** – Atomic notes and linking (Sönke Ahrens).
- **unified-system** – GTD + Second Brain + Zettelkasten together.
- **personas** – Advisory voices (David Allen, Cal Newport, etc.).
- **command-line** – gtd-* commands and workflows.
- **tmux** – Session and workspace layout for GTD.

## Interactive Runbook Steps

### Step 1: Choose a Topic

**Action:** Call `GET /learn/topics` and present the list to the user (numbered or by name).

**Question:** "What would you like to learn about? Pick a topic by name or number, or say 'list' to see topics again."

**Wait for Response**

Resolve their answer to a topic slug (e.g. "2" → second topic in the list, or "tasks" → "tasks"). If invalid, show the list again and ask once more.

**Next Step:** Proceed to Step 2.

---

### Step 2: Deliver Short Lesson

**Action:** Call `GET /learn/topic/{topic}`. If the API returns an error (e.g. unknown topic), say "That topic isn’t available." and go back to Step 1.

**Otherwise:** Show the user the returned `text` (short description) and say: "Here’s a quick overview of **{topic}**:"

**Next Step:** Proceed to Step 3.

---

### Step 3: Go Deeper or Another Topic?

**Question:** "Do you want to (1) **go deeper** on this topic with the full interactive lesson (run `gtd-learn` in your terminal), (2) pick **another topic** here, or (3) **finish**?"

**Wait for Response**

- **Go deeper:** Tell them to run `gtd-learn` (or `make gtd-learn`) and choose the same topic for the full Mistress Louiza lesson and Q&A.
- **Another topic:** Go back to Step 1.
- **Finish:** "Good luck putting it into practice." End the runbook.

---

## Summary

1. List topics via `GET /learn/topics`.
2. User picks a topic; get short lesson via `GET /learn/topic/{topic}`.
3. Offer: go deeper with `gtd-learn`, another topic, or finish.

For the full interactive experience (menu, long lessons, Q&A, quizzes), the user should run **gtd-learn** (or **make gtd-learn**) in their terminal.
