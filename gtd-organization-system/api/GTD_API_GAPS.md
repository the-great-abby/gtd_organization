# GTD API vs gtd-wizard / bin — what’s in the API and what’s still missing

## Currently in the API

| Area | Endpoints | Notes |
|------|-----------|--------|
| **Capture** | `POST /capture` | gtd-capture |
| **What now** | `GET /what_now` | gtd-now |
| **Dashboard** | `GET /dashboard` | gtd-dashboard |
| **Inbox** | `GET /inbox`, `POST /inbox/{id}/process`, `GET /inbox/process/next` | list, process per item, next item + flow steps |
| **Daily log** | `GET /daily_log?date=`, `GET /daily_logs` | view, list dates |
| **Tasks** | `GET /tasks?status=` | list only |
| **Projects** | `GET /projects?status=` | list only |
| **Areas** | `GET /areas`, `POST /areas`, `GET /areas/{name}` | list, create, view |
| **Goals** | `GET /goals`, `POST /goals`, `POST /goals/{name}/progress` | list, create, update progress |
| **Review** | `GET /review/steps?review_type=` | metadata (inbox/daily/weekly steps) |
| **Check-in** | `GET /checkin/steps`, `GET /checkin/suggestions` | morning/evening steps + suggestion file |
| **Learn** | `GET /learn/topics`, `GET /learn/topic/{topic}` | topic list + short description |
| **Runbooks & skills** | `GET /runbooks`, `GET /runbooks/{name}`, `GET /runbooks/{name}/steps`, `GET /skills`, `GET /skills/{name}` | mcp/runbooks, mcp/skills |
| **Debug** | `GET /debug/data_dirs`, `GET /debug/ls`, `GET /debug/file` | data dir listing and file read |
| **Health** | `GET /health` | health check |

---

## Still missing — high value

### 1. **Add daily log entry**
- **Wizard:** Option 9 “Log to Daily Log” / `addInfoToDailyLog "..."`.
- **Gap:** No `POST /daily_log` with `{"entry": "...", "date": "today"|"YYYY-MM-DD"}`. TUI expects this and gets 404.
- **Add:** `POST /daily_log`; append timestamped line to `DAILY_LOGS_DIR/YYYY-MM-DD.md`.

### 2. **Task: add, complete, update, view**
- **Wizard:** Option 3 “Manage Tasks” — add, list, complete, update, link to project.
- **Bin:** `gtd-task add`, `complete <id>`, `update <id>`, `view <id>`.
- **Gap:** API only has `GET /tasks` (list).
- **Add:** `POST /tasks`, `POST /tasks/{id}/complete`, `PATCH /tasks/{id}` or `POST /tasks/{id}/update`, `GET /tasks/{id}`.

### 3. **Project: create, view, add-task, archive**
- **Wizard:** Option 4 “Manage Projects” — create, list, view, add task, update status, archive.
- **Bin:** `gtd-project create`, `view <name>`, `add-task <name> <desc>`, `archive <name>`.
- **Gap:** API only has `GET /projects` (list).
- **Add:** `POST /projects`, `GET /projects/{name}`, `POST /projects/{name}/tasks`, `POST /projects/{name}/archive`.

### 4. **Search daily logs**
- **Bin:** `gtd-log search <pattern>`.
- **Gap:** No search.
- **Add:** `GET /daily_logs/search?q=...&limit=10` (grep in DAILY_LOGS_DIR, return date + snippet).

---

## Still missing — medium value

### 5. **Run review (daily/weekly)**
- **Wizard:** Option 5 “Review (Daily/Weekly)”.
- **Bin:** `gtd-review daily`, `gtd-review weekly` (interactive).
- **Gap:** Only review *steps* metadata. No “run” that executes the script.
- **Add (optional):** `POST /review/run` body `{"type": "daily"|"weekly"}` → run `gtd-review` and return output (or session id if stateful later).

### 6. **Search GTD system**
- **Wizard:** Option 10 “Search GTD System” (and Second Brain).
- **Bin:** `gtd-search`.
- **Gap:** No general search.
- **Add:** `GET /search?q=...&scope=tasks|projects|inbox|all` (grep/ripgrep over GTD dirs, return matches).

### 7. **Advice / personas**
- **Wizard:** Option 7 “Get Advice from Personas” (random, specific, all, review daily log).
- **Bin:** `gtd-advise <persona> "question"` (LLM).
- **Gap:** None in API; usually handled by chat/LLM layer.
- **Add (optional):** `POST /advise` body `{"persona", "question"}` that shells out to `gtd-advise`; consider rate-limit and API key.

### 8. **System status (aggregate)**
- **Wizard:** Option 11 “System Status” — inbox count, active projects, active tasks, today’s log entries.
- **Gap:** Clients can call `/inbox`, `/projects`, `/tasks`, `/daily_log` and derive counts; no single “status” endpoint.
- **Add (optional):** `GET /status` → `{ inbox_count, projects_count, tasks_count, daily_log_entries_today }` for one round-trip.

### 9. **Daily log recent entries**
- **Bin:** `gtd-log recent [limit]` — recent entries across last N logs.
- **Gap:** No equivalent.
- **Add (optional):** `GET /daily_logs/recent?limit=5`.

---

## Still missing — areas (extra operations)

- **Bin:** `gtd-area add-task`, `add-project`, `add-note`, `review`, `review-all`, `archive`, `update`.
- **Gap:** API has list/create/view only.
- **Add (optional):** `POST /areas/{name}/tasks`, `POST /areas/{name}/review`, `POST /areas/{name}/archive`, etc., if you want parity with the bin.

---

## Still missing — wizard-only / other systems

| Wizard / bin | Purpose | Note |
|--------------|---------|------|
| **Capture types** | Task, idea, reference, link, call, email, general note, Zettelkasten note | API has single “capture”; wizard branches by type. Could add `type` to `POST /capture` or separate endpoints. |
| **Second Brain sync** | Option 6 — full/projects/areas/references | `gtd-brain-sync`; different system. Keep separate or add `POST /sync/second-brain?scope=...`. |
| **Zettelkasten** | Option 22 — atomic notes, link, PARA, process | Separate workflow; could add `/zettelkasten` or leave to wizard. |
| **Gamification / Habitica** | Option 28 — dashboard, achievements, streaks, Habitica sync | `gtd-gamify`, `gtd-habitica`; optional `GET /gamify/status`, etc. |
| **Learn Kubernetes/CKA** | Option 12 — study plan, progress | Niche; could add `/learn/cka` or leave to wizard. |
| **gtd-notify** | Notifications | OS/notification concern; usually not an API. |

---

## Suggested order to add next

1. **POST /daily_log** (add entry) — unblocks TUI, matches addInfoToDailyLog.
2. **Task mutations** — POST /tasks, POST /tasks/{id}/complete, GET /tasks/{id} (and optionally update).
3. **Project mutations** — POST /projects, GET /projects/{name}, POST /projects/{name}/tasks, POST /projects/{name}/archive.
4. **GET /daily_logs/search?q=** — search daily logs.
5. **GET /status** — aggregate counts (optional).
6. **GET /search?q=** — general GTD search (optional).
7. **POST /review/run** — run gtd-review daily/weekly (optional).
8. **POST /advise** — gtd-advise (optional, LLM/rate-limit).
