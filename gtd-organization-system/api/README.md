# GTD Organization System API

HTTP API for the GTD system: capture, what now, inbox, runbooks, daily log, tasks, projects.  
Clients (TUI, MCP, chat, scripts) call this instead of wrapping `bin/` scripts directly.

## Run

```bash
cd api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8765
```

Default: **http://127.0.0.1:8765**. `--host 0.0.0.0` lets the TUI in Docker reach the API via `host.docker.internal:8765`.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/capture` | Body: `{"description": "buy milk"}` — add to inbox |
| GET | `/what_now` | What should I do now? |
| GET | `/dashboard` | Command-center summary |
| GET | `/inbox` | List inbox items |
| POST | `/inbox/{item_id}/process` | Process item: body `{"action":"complete"\|"delete"\|"reference"\|"someday"\|"project"\|"task", ...}`. item_id: 1-based index or filename |
| GET | `/review/steps?review_type=daily` | Guided review steps (inbox, daily, weekly) |
| GET | `/daily_log?date=today` | Daily log (date=today or YYYY-MM-DD) |
| GET | `/daily_logs` | List available daily log dates (YYYY-MM-DD), newest first |
| POST | `/daily_log` | Add daily log entry (body: `entry`, `date?` default today) |
| GET | `/daily_logs/search?q=&limit=` | Search daily logs for pattern; returns `{date, snippet}` |
| GET | `/daily_logs/recent?limit_entries=&limit_files=` | Recent timestamped entries from latest log files |
| POST | `/daily_log/process` | Process daily log with AI: body `{"date": "today", "mode": "review" \| "create_high_confidence"}` — extract task suggestions; create_high_confidence creates tasks for high-confidence suggestions |
| GET | `/tasks?status=active` | List tasks (status=active\|completed) |
| POST | `/tasks` | Add task (body: `description`, `context?`, `project?`, `energy?`, `priority?`) |
| GET | `/tasks/{task_id}` | View task details |
| POST | `/tasks/{task_id}/complete` | Mark task complete |
| POST | `/tasks/{task_id}/update` | Update task (interactive script) |
| GET | `/projects?status=active` | List projects |
| POST | `/projects` | Create project (body: `name`) |
| GET | `/projects/{name}` | View project details |
| POST | `/projects/{name}/tasks` | Add task to project (body: `description`) |
| POST | `/projects/{name}/archive` | Archive project |
| GET | `/inbox/process/next` | Next inbox item to process + process-inbox flow steps (for runbook) |
| GET | `/areas` | List areas of responsibility |
| POST | `/areas` | Create area (body: `name`, `description?`) |
| GET | `/areas/{name}` | View area details |
| GET | `/goals` | List goals (`?status=active\|completed`) |
| POST | `/goals` | Create goal (body: `name`, `deadline?`, `area?`, `description?`) |
| POST | `/goals/{name}/progress` | Update goal progress (body: `progress` 0-100, `note?`) |
| GET | `/checkin/steps` | Morning or evening check-in steps (`?checkin_type=morning\|evening`) |
| GET | `/checkin/suggestions` | Pre-generated check-in suggestions if available (`?checkin_type=&date=`) |
| GET | `/learn/topics` | List learning topics |
| GET | `/learn/topic/{topic}` | Short lesson/metadata for a topic |
| POST | `/review/run` | Run gtd-review (body: `type`: daily\|weekly) — returns script output |
| GET | `/search?q=&scope=&limit=` | Search GTD system (keyword/grep; scope: all\|inbox\|tasks\|projects\|areas\|reference\|someday) |
| GET | `/search/semantic?q=&content_type=&limit=&threshold=` | Search by vector similarity (content_type: daily_logs\|tasks\|projects\|none; threshold 0–1) |
| GET | `/status` | System status: inbox_count, projects_count, tasks_count, daily_log_entries_today |
| GET | `/workers` | List background workers + status (make worker-status) |
| POST | `/workers/{name}/restart` | Restart worker (name: deep\|vector\|task-org\|brain-sync\|advice) |
| GET | `/runbooks` | List runbook names |
| GET | `/runbooks/{name}` | Runbook SKILL.md content |
| GET | `/runbooks/{name}/steps` | Parsed steps (title, question) for interactive runbook |
| GET | `/skills` | List skill names |
| GET | `/skills/{name}` | Skill SKILL.md content |
| GET | `/advice-results?unreviewed_only=` | List advice results (from advice worker); unreviewed_only=true shows only those awaiting review |
| GET | `/advice-results/{result_id}` | Get one advice result (full question + answer) |
| POST | `/advice-results/{result_id}/review` | Mark an advice result as reviewed |
| GET | `/health` | Health check |

## Examples (curl)

Base URL: `http://127.0.0.1:8765` (or `http://gtd-api:8765` from Docker).

**Capture:**
```bash
curl -X POST http://127.0.0.1:8765/capture -H "Content-Type: application/json" -d '{"description": "buy milk"}'
```

**Daily log — add entry:**
```bash
curl -X POST http://127.0.0.1:8765/daily_log -H "Content-Type: application/json" -d '{"entry": "Finished morning review"}'
curl -X POST http://127.0.0.1:8765/daily_log -H "Content-Type: application/json" -d '{"entry": "Backdated note", "date": "2026-02-06"}'
```

**Daily log — search and recent:**
```bash
curl "http://127.0.0.1:8765/daily_logs/search?q=goal&limit=10"
curl "http://127.0.0.1:8765/daily_logs/recent?limit_entries=5&limit_files=3"
```

**Tasks:**
```bash
curl -X POST http://127.0.0.1:8765/tasks -H "Content-Type: application/json" -d '{"description": "Fix bug", "context": "computer", "priority": "urgent_important"}'
curl "http://127.0.0.1:8765/tasks/20240101120000-task"
curl -X POST http://127.0.0.1:8765/tasks/20240101120000-task/complete
```

**Projects:**
```bash
curl -X POST http://127.0.0.1:8765/projects -H "Content-Type: application/json" -d '{"name": "Website Redesign"}'
curl "http://127.0.0.1:8765/projects/website-redesign"
curl -X POST http://127.0.0.1:8765/projects/website-redesign/tasks -H "Content-Type: application/json" -d '{"description": "Design homepage"}'
curl -X POST http://127.0.0.1:8765/projects/website-redesign/archive
```

**Goals:**
```bash
curl -X POST http://127.0.0.1:8765/goals -H "Content-Type: application/json" -d '{"name": "Master Kubernetes", "deadline": "2025-06-30", "area": "work-career"}'
curl -X POST http://127.0.0.1:8765/goals/Master%20Kubernetes/progress -H "Content-Type: application/json" -d '{"progress": 60, "note": "Completed CKA prep"}'
```

**Semantic search (vector DB):**
```bash
curl "http://127.0.0.1:8765/search/semantic?q=productivity+and+focus&limit=5&threshold=0.7"
curl "http://127.0.0.1:8765/search/semantic?q=blocked+task&content_type=tasks&limit=10"
```

**Advice results (from advice worker; list/view/mark reviewed):**
```bash
curl "http://127.0.0.1:8765/advice-results?unreviewed_only=true"
curl "http://127.0.0.1:8765/advice-results/advice_20260208_120000_12345"
curl -X POST http://127.0.0.1:8765/advice-results/advice_20260208_120000_12345/review
```

**Review, search, status, workers:**
```bash
curl -X POST http://127.0.0.1:8765/review/run -H "Content-Type: application/json" -d '{"type": "daily"}'
curl "http://127.0.0.1:8765/search?q=priority&scope=tasks&limit=20"
curl "http://127.0.0.1:8765/status"
curl "http://127.0.0.1:8765/workers"
curl -X POST http://127.0.0.1:8765/workers/deep/restart
```

## Data directories (GTD, Second Brain, daily logs)

The API reads these roots from the environment so they work when run in Docker or with data elsewhere:

| Env var | Default (local) | Purpose |
|---------|------------------|---------|
| `GTD_BASE_DIR` | `~/Documents/gtd` | GTD data (inbox, tasks, projects) |
| `SECOND_BRAIN_DIR` | `~/Documents/Second Brain` | Second Brain / PKM notes |
| `DAILY_LOGS_DIR` | `~/Documents/daily logs` | Daily logs |

- All `bin/` script subprocesses get these in their environment (so `gtd-capture`, `gtd-now`, `gtd-log`, etc. see the same paths).
- **Directory listing**: `GET /debug/ls?path=...` lists files/dirs under a path that must be under one of these roots (e.g. `/gtd-data`, `/second-brain`, `/daily-logs` in Docker).
- **File content**: `GET /debug/file?path=...` returns the contents of a file under a data root.
- **Debug**: `GET /debug/data_dirs` returns the configured dirs and whether each exists (useful to verify Docker mounts).

When the API runs in Docker (e.g. from gtd-chat-tui-unified’s `docker-compose`), the compose file mounts host dirs and sets `GTD_BASE_DIR=/gtd-data`, `SECOND_BRAIN_DIR=/second-brain`, `DAILY_LOGS_DIR=/daily-logs` so the API and all subprocesses use the mounted data.

## Using from gtd-chat-tui-unified

Set `GTD_API_URL` (e.g. `http://127.0.0.1:8765`) and run the API in gtd-organization-system. The TUI can call this API instead of subprocess to bin scripts.

## Testing

From the **gtd-organization-system repo root**, run `make test` to run all Python unit tests (including API backend tests in `tests/test_gtd_api.py`). Tests use mocks and do not require a running API server.
