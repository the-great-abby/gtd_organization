---
name: gtd-api
description: Run GTD actions via the project's API. Use when the user wants to capture, what now, dashboard, inbox, daily log, tasks, projects, areas, goals, runbooks, skills, search, or system status. Prefer calling the Python API over external shell commands.
---

# GTD API

Use the **in-repo GTD API** to perform actions. Do not run external bash scripts like `gtd-capture` or `gtd-now`; use the Python service or HTTP API instead.

**Base URL:** `GTD_API_URL` (default `http://127.0.0.1:8765`). Set via env or config.

## HTTP Endpoints

### Core GTD
| Method | Path | Body / Params | Purpose |
|--------|------|---------------|---------|
| POST | `/capture` | `{"description": "..."}` | Add to inbox |
| GET | `/what_now` | | Recommended next action |
| GET | `/dashboard` | | Summary (tasks, projects, inbox) |
| GET | `/inbox` | | List inbox items |
| POST | `/inbox/{item_id}/process` | `{"action": "delete\|reference\|someday\|complete\|project\|task", ...}` | Process inbox item |
| GET | `/inbox/process/next` | | Next inbox item + flow steps |

### Review
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/review/steps` | `?review_type=inbox\|daily\|weekly` | Guided review steps metadata |
| POST | `/review/run` | `{"type": "daily\|weekly"}` | Run gtd-review script |

### Daily log
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/daily_log` | `?date=today\|YYYY-MM-DD` | Read daily log |
| GET | `/daily_logs` | | List available log dates (newest first) |
| POST | `/daily_log` | `{"entry": "...", "date?": "today"}` | Add timestamped entry |
| GET | `/daily_logs/search` | `?q=...&limit=20` | Search daily logs |
| GET | `/daily_logs/recent` | `?limit_entries=10&limit_files=5` | Recent entries from latest logs |

### Tasks
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/tasks` | `?status=active\|completed` | List tasks |
| POST | `/tasks` | `{"description": "...", "context?", "project?", "energy?", "priority?"}` | Add task |
| GET | `/tasks/{task_id}` | | View task details |
| POST | `/tasks/{task_id}/complete` | | Mark task complete |
| POST | `/tasks/{task_id}/update` | | Update task (interactive) |

### Projects
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/projects` | `?status=active\|archived` | List projects |
| POST | `/projects` | `{"name": "..."}` | Create project |
| GET | `/projects/{name}` | | View project details |
| POST | `/projects/{name}/tasks` | `{"description": "..."}` | Add task to project |
| POST | `/projects/{name}/archive` | | Archive project |

### Areas
| Method | Path | Body | Purpose |
|--------|------|------|---------|
| GET | `/areas` | | List areas |
| POST | `/areas` | `{"name": "...", "description?": "..."}` | Create area |
| GET | `/areas/{name}` | | View area details |

### Goals
| Method | Path | Body | Purpose |
|--------|------|------|---------|
| GET | `/goals` | `?status=active\|completed` | List goals |
| POST | `/goals` | `{"name": "...", "deadline?", "area?", "description?"}` | Create goal |
| POST | `/goals/{name}/progress` | `{"progress": 0-100, "note?": "..."}` | Update goal progress |

### Check-in
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/checkin/steps` | `?checkin_type=morning\|evening` | Check-in flow steps |
| GET | `/checkin/suggestions` | `?checkin_type=&date=` | Pre-generated suggestions |

### Learn
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/learn/topics` | | List learning topics |
| GET | `/learn/topic/{topic}` | | Short lesson/metadata for topic |

### Search & status
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/search` | `?q=...&scope=all\|inbox\|tasks\|projects\|areas\|reference\|someday&limit=50` | Search GTD system |
| GET | `/status` | | Aggregate counts (inbox, projects, tasks, daily_log_entries_today) |
| GET | `/workers` | | List background workers + status |
| POST | `/workers/{name}/restart` | | Restart worker (deep, vector, task-org, brain-sync, advice) |

### Runbooks & skills
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/runbooks` | List runbook names |
| GET | `/runbooks/{name}` | Runbook SKILL.md content |
| GET | `/runbooks/{name}/steps` | Parsed steps (title, question) for interactive runbook |
| GET | `/skills` | List skill names |
| GET | `/skills/{name}` | Skill SKILL.md content |

### Debug & health
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/health` | | Health check |
| GET | `/debug/data_dirs` | | List data dirs and whether each exists |
| GET | `/debug/ls` | `?path=...` | List directory (path under GTD_BASE_DIR, etc.) |
| GET | `/debug/file` | `?path=...` | Read file content |

## Python usage (gtd-chat-tui-unified)

```python
from service.gtd_api import (
    capture, what_now, dashboard, list_inbox, daily_log, add_daily_log_entry,
    list_runbooks, get_runbook_content, list_skills, get_skill_content,
)
# Or via api_client when GTD_API_URL set:
from service.api_client import (
    api_capture, api_what_now, api_dashboard, api_inbox, api_daily_log, api_add_daily_log_entry,
    api_list_tasks, api_list_projects, api_list_runbooks, api_get_runbook, api_get_runbook_steps,
    api_list_skills, api_get_skill, api_process_inbox_item, api_review_steps,
    api_debug_data_dirs, api_debug_ls, api_debug_file,
)
```

When the user asks to capture, get "what now", check dashboard/inbox, manage tasks/projects, open runbooks/skills, or search the GTD system, use this API from the project root.
