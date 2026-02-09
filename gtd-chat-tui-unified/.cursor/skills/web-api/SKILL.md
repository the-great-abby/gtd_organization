---
name: web-api
description: GTD Wizard web backend API for the web UI. Use when the user or API needs to interact with the GTD web frontend—capture, inbox, reviews, tasks, projects, advice, habits, suggestions, or queue status. Different from the GTD API (port 8765) and Chat API (port 5050).
---

# GTD Web API

Web backend for the GTD Wizard web UI. Exposes `/api/*` endpoints. Use when interacting with the web frontend or when advice/queue status from the web stack is needed.

**Base URL:** Web backend (e.g. `http://127.0.0.1:8000` or deployed URL). Different from GTD_API_URL (8765) and CHAT_API_URL (5050).

## HTTP Endpoints

### Core
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Root: name, version, status, gtd_base |
| GET | `/api/health` | Health check; gtd_base_exists, gtd_data_base_exists |
| GET | `/api/status` | System status: inbox_count, active_tasks, active_projects, completed_today, advice_results_pending |
| GET | `/api/menu` | Main menu structure (sections, items, routes) |

### Capture & inbox
| Method | Path | Body / Params | Purpose |
|--------|------|---------------|---------|
| POST | `/api/capture` | `{type, description, priority?, project?}` | Capture item to inbox |
| GET | `/api/inbox` | | List inbox items (id, description, type, file) |
| POST | `/api/inbox/{item_id}/process` | `{type, description, priority?}` | Process inbox item |
| DELETE | `/api/inbox/{item_id}` | | Delete inbox item without processing |

### Reviews
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/api/reviews/daily` | `?review_type=` | Get daily review data |
| POST | `/api/reviews/daily` | `DailyReview` body | Submit daily review |

### Daily log
| Method | Path | Body | Purpose |
|--------|------|------|---------|
| POST | `/api/daily-log` | `{entry: "..."}` | Add daily log entry |

### Tasks
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/api/tasks` | `?priority=&status=` | List tasks |
| POST | `/api/tasks` | `TaskCreate` body | Create task |
| POST | `/api/tasks/{task_id}/complete` | | Mark task complete |

### Projects
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/projects` | List projects |

### Habits
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/habits/{habit_name}/complete` | Complete a habit |
| GET | `/api/habits` | List habits |

### Suggestions
| Method | Path | Params / Body | Purpose |
|--------|------|---------------|---------|
| GET | `/api/suggestions` | `?confidence_filter=all\|high\|medium\|low` | Get suggestions |
| POST | `/api/suggestions/{suggestion_id}/create` | | Create task from suggestion |
| POST | `/api/suggestions/{suggestion_id}/dismiss` | | Dismiss suggestion |

### Search
| Method | Path | Body | Purpose |
|--------|------|------|---------|
| POST | `/api/search` | `{query: "..."}` | Web search |

### Advice (personas, Ollama Controller)
| Method | Path | Body / Params | Purpose |
|--------|------|---------------|---------|
| POST | `/api/advice` | `{persona, question, mode?, web_search?, background?}` | Get advice. mode: normal, random, simple, all, daily-log. background=true queues request. |
| GET | `/api/advice/config` | | Advice queue config (pika, rabbitmq_enabled, queue_type) |
| GET | `/api/advice/personas` | | List available personas |
| POST | `/api/advice/notify-ready` | `{request_id, persona, question}` | Notify advice ready (worker callback) |

### Advice results
| Method | Path | Params | Purpose |
|--------|------|--------|---------|
| GET | `/api/advice-results` | `?status_filter=` | List advice results |
| GET | `/api/advice-results/{result_id}` | | Get advice result |
| POST | `/api/advice-results/{result_id}/review` | | Mark as reviewed |
| DELETE | `/api/advice-results/{result_id}` | | Archive/delete advice result |

### Queue status (Ollama Controller)
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/queue-status/{request_id}` | Poll Ollama Controller queue status for request_id |

### Tools & AI
| Method | Path | Body | Purpose |
|--------|------|------|---------|
| POST | `/api/tools/execute` | `{type: "tool_execution", tool_calls: [...], request_id?}` | Execute tools (Ollama Controller callback) |
| GET | `/api/ai-suggestions` | | Get AI suggestions |
| POST | `/api/browser/process` | `BrowserProcessRequest` | Process browser content |

When the API or agent needs to interact with the GTD web UI, advice/queue from the web stack, or tool execution callbacks, use the Web API at the web backend URL.
