---
name: Log Capture Runbook
description: Guided daily log capture with good/bad examples and topical leading questions based on the user's recent log entries. Similar to the GTD wizard log capture flow.
version: 1.0.0
type: runbook
tags:
  - runbook
  - daily-log
  - capture
  - logging
  - wizard-style
  - reflection
author: GTD System
---

# Log Capture Runbook

A guided runbook for capturing a high-quality daily log entry. It shows what makes a good vs bad log, then asks **topical leading questions** based on the user's **recent log entries** (like the GTD wizard), so prompts feel relevant to what they’ve already been logging.

## Purpose

- Help the user add a single, meaningful log entry (not a generic prompt).
- Teach quality in the moment: good vs bad examples and simple structure tips.
- Use **recent log context** to ask 1–3 leading questions that fit their current themes (meetings, stress, wins, decisions, blockers, etc.).

## Prerequisites

- Access to GTD tools: read today’s log, recent log entries, add daily log entry.
- **API (when available):** `GET /daily_log?date=today`, `GET /daily_logs/recent?limit_entries=15&limit_files=3`, `POST /daily_log` with body `{"entry": "...", "date": "today"}`.

## Runbook Steps

### Step 1: Load Recent Log Context

**Question:** "No input needed — the system loads your recent log to tailor the next questions. Press Enter or n to continue."

**Action:** Before asking anything, get the user’s recent log content so you can tailor questions.

- Call **today’s log:** `GET /daily_log?date=today` (or equivalent: `gtd_read_daily_log(date="today")`). You get the full text of today’s log.
- Optionally call **recent entries across days:** `GET /daily_logs/recent?limit_entries=15&limit_files=3` (or equivalent). You get a list of `{date, line}` for recent timestamped lines.

**What to do with it:**
- Skim for **themes:** meetings, stress/overwhelm, wins/completions, decisions, blockers, energy/mood, gratitude, learning, relationships, next steps.
- If the log is **empty or very short,** lean on “first entry of the day” or inspirational prompts (see Step 3).
- Do **not** repeat the user’s private content back verbatim; use it only to choose which leading questions to ask.

**Next Step:** Proceed to Step 2.

---

### Step 2: Show Good vs Bad Log Examples

**Question:**
Good examples (specific, context, result/learning):
• Shipped auth fix to staging. Result: login works for SSO. Learning: the bug was in token refresh.
• 1:1 with Sam – aligned on Q2 scope. Decision: cut feature X. Why: timeline.
• Energy low after lunch. Tried 10-min walk – helped. Next: block 2–3pm for non-deep work.

Bad examples (avoid):
• Fixed something.
• Had a meeting.
• Made optimizations.
• Day was fine.

Tips: include Result / Why / Next / Learning; be concrete.

**Action:** Briefly show what a strong log entry looks like vs a weak one, and one or two structure tips. Keep this short (user can skim).

**Good log examples (specific, context, outcome/learning):**
- ✅ *"Shipped auth fix to staging. Result: login works for SSO. Learning: the bug was in token refresh, not login."*
- ✅ *"1:1 with Sam – we aligned on Q2 scope. Decision: cut feature X for now. Why: timeline and his team's capacity."*
- ✅ *"Energy low after lunch. Tried a 10-min walk – helped. Next: block 2–3pm for non-deep work when possible."*

**Bad log examples (vague, no context or outcome):**
- ❌ *"Fixed something."*
- ❌ *"Had a meeting."*
- ❌ *"Made optimizations."*
- ❌ *"Day was fine."*

**Quick structure tips (optional to mention):**
- Include **why** or **result:** e.g. "Result: …" or "Why: …".
- For tasks: "Next: …" for what's next; "Learning: …" for what you discovered.
- Be concrete: what you did, with whom, and what changed or what you decided.

**Next Step:** Proceed to Step 3.

---

### Step 3: Ask Topical Leading Questions (Based on Recent Entries)

**Question:**
What would you like to log? Type your answer in a sentence or two.

Ideas if you're stuck:
• What's on your mind right now that you'd like to remember?
• What's one thing from today – big or small – that's worth capturing?
• What progress did you make today, or what's the next step you're thinking about?
• What stood out today – a win, a challenge, or something you learned?
• For a meeting: main takeaway or follow-up? For a decision: what was the main reason (the why)?

**Action:** Ask **1–3** leading questions. Choose them from the lists below based on what you saw in **Step 1**. If the log was empty or you see no strong theme, use the “First entry / general” set.

**How to use:**
- Pick questions that **follow naturally** from recent entries (e.g. they logged a meeting → ask about follow-up or outcome; they logged stress → ask about one win or energy).
- You can combine one “theme” question with one “general” question if it fits.
- After the user answers, treat that answer as the **content to log** (or help them turn it into one clear entry in Step 4).

**Theme-based leading questions (choose based on recent log content):**

| If recent entries suggest… | Example leading questions |
|----------------------------|----------------------------|
| **Meetings / conversations** | "What was the main takeaway or follow-up from that? Anything you want to capture so you don’t forget?" |
| **Stress / overwhelm** | "What’s one small win from today, or one thing you’d want future-you to remember about how you got through it?" |
| **Wins / completions** | "What’s the next step that feels most important, or one thing you learned from getting that done?" |
| **Decisions** | "What was the main reason for that decision? Worth writing down so you remember the ‘why’?" |
| **Blockers / stuck** | "What did you try so far, or what’s one next move you’re considering?" |
| **Energy / mood** | "What seemed to help or hurt your energy today? Worth a short note so you can spot patterns?" |
| **Gratitude / positive** | "What made that stand out? One sentence you’d like to keep?" |
| **Learning / insight** | "What would you tell yourself to remember from this?" |
| **Relationships / people** | "Anything you want to follow up on with them, or a moment worth noting?" |

**First entry / empty or sparse log (inspirational, wizard-style):**
- "What’s on your mind right now that you’d like to remember?"
- "What’s one thing from today – big or small – that’s worth capturing?"
- "What progress did you make today, or what’s the next step you’re thinking about?"
- "What stood out today – a win, a challenge, or something you learned?"

**Next Step:** Wait for the user’s response, then proceed to Step 4.

---

### Step 4: Turn Response Into One Log Entry and Add It

**Question:**
Type your log entry below and press Enter. It will be added to today's daily log.

Keep it to one or two clear sentences (what happened, and if relevant: result, why, or next step).

**Action:** Use the user’s answer as the basis for a **single** log entry.

- If their response is already clear and specific, use it as the entry (maybe trim or fix typos).
- If it’s long or vague, suggest a **one- or two-sentence** version that keeps: what happened, and (if relevant) result/why/next/learning.
- Optionally add a short prefix for clarity (e.g. "Reflection:", "Decision:", "Meeting with X –") only when it helps.

**Then:** Call `POST /daily_log` with body `{"entry": "<the formatted entry>", "date": "today"}` (or equivalent: `gtd_add_daily_log_entry(entry="...")`).

**Confirm to the user:** e.g. "Logged: [brief echo of the entry]."

**Next Step:** Proceed to Step 5.

---

### Step 5: Optional Follow-up Suggestion

**Question:**
Runbook complete. Your entry was added to today's log.

Optional next steps: add a follow-up task (e.g. "capture add task …"), log again later, or run "log <text>" anytime to add another entry. Press Enter to close.

**Action:** In one short line, optionally suggest a natural follow-up (only if it fits).

**Examples:**
- "If you want to capture the follow-up task from that meeting, you can say 'add task …' or log it again later."
- "You might also log how that decision turns out once you see the result."
- "If you notice energy patterns over the week, we can look at them in a review."

Do **not** push; one suggestion is enough. Then close the runbook.

---

## Runbook Completion

**Final output should include:**
1. ✅ Recent log context loaded and used to pick questions.
2. ✅ Good vs bad examples (and maybe one structure tip) shown.
3. ✅ 1–3 topical or inspirational leading questions asked.
4. ✅ One clear entry written and added via the API/tool.
5. ✅ Optional one-line follow-up suggestion.

**Success criteria:**
- The user sees what “good” looks like and gets prompts that feel relevant to their recent logging.
- One concrete, addable entry is captured and saved.
- The flow feels like the wizard: guided, example-based, and tailored to recent context.

## Error Handling

- **No API / no recent log:** Skip Step 1; use only “First entry / general” questions and still show good/bad examples.
- **User says "nothing" or "skip":** "No problem. When something’s worth logging, you can run this again or just say 'log …'."
- **Add entry fails:** Tell the user what failed and suggest they retry or add manually (e.g. "log …" or their usual log command).

## Usage

**To use this runbook:**
- "Help me capture a log entry using the runbook."
- "I want to add something to my daily log – use the log capture runbook."
- "Run the log capture runbook so I can log something."

## Integration

- **With Daily Log Update Runbook:** This runbook focuses on **one** guided entry with examples and topical questions; the update runbook is for structuring and adding multiple or pre-decided entries.
- **With Interactive Daily Log Review:** Use this to **capture**; use the review runbook to **reflect** on the day and extract insights.
