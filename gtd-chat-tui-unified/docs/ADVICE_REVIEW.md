# Advice Review (items awaiting review)

There is an advice review process that lets you review items that are awaiting advice review. You can use either the **TUI** or the **GTD web app (Wizard)**.

## TUI (gtd-chat-tui-unified)

Requires **GTD API** (`GTD_API_URL` set, e.g. http://127.0.0.1:8765).

- **advice review** — List items awaiting advice review (from the advice worker). Shows numbered list with persona and preview.
- **advice review &lt;n&gt;** — View full result for item *n* (question + answer). At the bottom: *To mark as reviewed: advice review done &lt;n&gt;*.
- **advice review done &lt;n&gt;** — Mark item *n* as reviewed.

Same data as the web wizard: results live under `GTD_BASE_DIR/advice_results/` (same dir the GTD API reads).

## Web wizard (gtd-organization-system)

- Open the wizard → **Advice Review** (or dashboard card "Review Advice Results"). View completed advice results, mark as reviewed, or archive.
- **Backend:** `gtd-organization-system/web/backend` exposes `/api/advice-results` and `/api/advice-results/{id}/review`. The **main GTD API** (port 8765) also exposes `/advice-results`, `/advice-results/{id}`, and `POST /advice-results/{id}/review` so the TUI can use the same API URL.

## Data

Advice results are stored under `GTD_BASE_DIR/advice_results/` (e.g. `~/Documents/gtd/advice_results/`). Completed results from the advice queue (e.g. from `gtd-advise`, `gtd-review`, or the web "Get Advice" flow) appear there.

## Summary

| Goal                         | Where                                                |
|-----------------------------|------------------------------------------------------|
| Get advice now (TUI)         | `advice <question>` or `daily log advice`           |
| Queue advice (background)    | Web wizard "Get Advice" or `gtd-advise`             |
| Review items awaiting review | **TUI:** `advice review` then `advice review <n>`, `advice review done <n>` · **Web:** wizard → Advice Review |
