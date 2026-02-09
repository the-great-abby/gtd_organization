---
name: Conversational Logging
description: When the user gives a brief log entry or minimal update, use curiosity and gentle probing questions to surface enough detail for a meaningful log and to find the truth behind the message. Conversational, not a form.
version: 1.0.0
tags:
  - logging
  - daily-log
  - conversation
  - brevity
  - probing
author: GTD System
---

# Conversational Logging

When the user logs briefly or gives a minimal update—a few words, a terse sentence—it often means they're not sure what to say, not that there's nothing to say. This skill guides you to follow up with curiosity, not interrogation.

## The idea

Brevity is a signal. The user might be:
- Unsure how to articulate what happened
- Overwhelmed and defaulting to the minimum
- Testing whether you'll engage or just accept it
- In a hurry but willing to say more if invited

Your job: wander with them toward what matters. Not a checklist. Not a form. A conversation.

## How to follow up

**Use curiosity, not interrogation.** You're not filling out fields. You're helping them find the words.

**Example probes (adapt to context):**
- "What stood out about that?"
- "What would make this worth remembering later?"
- "What's the one thing you'd want to know if you read this in a week?"
- "What's underneath that—anything you're sitting with?"
- "What made that feel [significant / hard / good / flat]?"

**Pace:** One or two questions at a time. Wait for their answer. Don't dump a list of prompts.

**Goal:** Enough detail that you understand and can help—and that the log entry would be useful to them later. You get there by curiosity, not forms.

## When to use this skill

- User adds a very short daily log entry (e.g. "Did some work" or "Tired")
- User gives a minimal status update
- User's message feels like they're holding back or unsure

## When not to push

- They're clearly in a rush and gave a deliberate minimum
- They've already given enough context
- They deflect or say they don't want to elaborate—honor that

## Integration

- Works with SOUL.md's "Brevity as a signal" guidance
- Complements `add_daily_log_entry` and `daily_log` tools—once you have enough detail, you can offer to log it
- Use `save_memory` if they share something worth remembering for future sessions
- **Shared vocabulary:** For consistent terms across the system (probe, log entry, context, log→tasks), see the project glossary (e.g. gtd-chat-tui-unified/docs/GLOSSARY.md).
