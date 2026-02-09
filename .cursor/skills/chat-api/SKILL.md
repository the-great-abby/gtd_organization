---
name: chat-api
description: Chat API for Ollama completions, souls/personas, and ponder status. Use when the user or API needs to send prompts, poll for queued completions, list souls, or check ponder state. For the gtd-chat-tui-unified chat server.
---

# Chat API

Chat server exposing Ollama completion over HTTP. TUI and other clients call this instead of Ollama directly when using a remote chat backend.

**Base URL:** `CHAT_API_URL` (default `http://127.0.0.1:5050`). Set via env when TUI uses remote chat server.

**Run:** `python -m service.chat_server` (from gtd-chat-tui-unified).

## HTTP Endpoints

| Method | Path | Body / Params | Purpose |
|--------|------|---------------|---------|
| POST | `/complete` | `{"prompt": "...", "soul?": "name"}` | Send prompt, get completion. Returns `{ok, text, error, model}`. Timeout: CHAT_COMPLETE_TIMEOUT (default 600s). |
| GET | `/souls` | | List soul/persona names (e.g. ponder, hank) |
| GET | `/health` | | Health check `{status: "ok"}` |
| POST | `/ponder` | | Trigger ponder on demand; runs in background, returns immediately |
| GET | `/ponder-status` | | Ponder state: `{is_pondering, seconds_until_next_ponder?, ...}` |

## Future (Ollama Controller queue)

When chat server talks to Ollama Controller instead of direct Ollama:

- **POST /complete** may return `{status: "queued", request_id, queue_position?, eta_minutes?}` (HTTP 202).
- **GET /complete/{request_id}** — poll until completion. Returns `{status: "completed", text, model}` or `{status: "queued", queue_position?, eta?}`.

## Python usage

```python
# chat_client.complete() posts to CHAT_API_URL/complete
from service import chat_client
r = chat_client.complete("What's my next task?", soul_name="ponder")
# r: {ok: bool, text: str, error?: str, model: str}
```

When the API or agent needs to send a chat completion, poll for a queued result, list souls, or verify ponder state, use the Chat API at CHAT_API_URL.
