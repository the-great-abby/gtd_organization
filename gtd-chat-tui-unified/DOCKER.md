# Docker: TUI + Chat API + GTD API / Ollama on host

**Full stack in Docker (same network):** Run the GTD API (from gtd-organization-system), chat, and TUI all in Docker. They use **container names** as URLs (like Kubernetes services): `GTD_API_URL=http://gtd-api:8765`, `CHAT_API_URL=http://chat:5050`. No host.docker.internal needed for API or chat.

```bash
export GTD_REPO_PATH=/path/to/gtd-organization-system
make docker-up-full
```

The compose file builds the GTD API from `GTD_REPO_PATH` (api/Dockerfile in that repo) and wires TUI and chat to `http://gtd-api:8765` and `http://chat:5050`. Ollama stays on the host (`host.docker.internal:11434`).

### Data directories (GTD, Second Brain, daily logs)

So the API (and tools) can read your data, the stack mounts three host directories into the **gtd-api** and **chat** containers:

| Host path (default)              | Container path   | Env inside container   |
|---------------------------------|------------------|-------------------------|
| `~/Documents/gtd`               | `/gtd-data`      | `GTD_BASE_DIR`         |
| `~/Documents/Second Brain`      | `/second-brain`  | `SECOND_BRAIN_DIR`     |
| `~/Documents/daily logs`        | `/daily-logs`    | `DAILY_LOGS_DIR`       |

Defaults use `$HOME` when you run `docker compose`. To override host paths, set in `.env` or export before `docker compose`:

- `GTD_DATA_PATH` — host path for GTD data (default: `$HOME/Documents/gtd`)
- `SECOND_BRAIN_PATH` — host path for Second Brain (default: `$HOME/Documents/Second Brain`)
- `DAILY_LOGS_PATH` — host path for daily logs (default: `$HOME/Documents/daily logs`)

Example `.env` (if your folders live elsewhere):

```bash
GTD_DATA_PATH=/Users/abby/Documents/gtd
SECOND_BRAIN_PATH=/Users/abby/Documents/Second Brain
DAILY_LOGS_PATH=/Users/abby/Documents/daily logs
```

The **gtd-organization-system** API already reads `GTD_BASE_DIR`, `SECOND_BRAIN_DIR`, and `DAILY_LOGS_DIR` from the environment and passes them into every `bin/` script subprocess, so when the API runs in Docker it uses the mounted paths (`/gtd-data`, `/second-brain`, `/daily-logs`) for capture, what-now, inbox, daily log, and directory listing. See that repo’s `api/README.md` for the data-directory behavior.

---

You can also run only the **chat API** in Docker and keep the GUI on the host.

## Run only the chat backend in Docker (recommended on Mac)

So the TUI (or another GUI) runs natively and talks to a chat container:

1. **Start the chat API in Docker** (Ollama stays on the host; container reaches it via `host.docker.internal`):
   ```bash
   make docker-chat
   ```
   Chat API listens on **http://127.0.0.1:5050** on your machine.

2. **In another terminal**, set the chat URL and run the TUI on the host:
   ```bash
   export CHAT_API_URL=http://127.0.0.1:5050
   make run
   ```
   Or add `CHAT_API_URL=http://127.0.0.1:5050` to `.env`. Commands (dashboard, inbox, etc.) still use the GTD API on the host; only natural-language questions go to the chat container.

3. You can switch to a different GUI later: point it at `CHAT_API_URL` for the chat window and at `GTD_API_URL` for GTD actions.

---

The full TUI in Docker is configured to reach the GTD API and Ollama on your machine via `host.docker.internal`. If you get **connection refused**, use the steps below for your OS.

## Mac

On Docker Desktop for Mac, `host.docker.internal` should work **if** the service on the host accepts connections from the Docker VM.

1. **API must listen on all interfaces**  
   In **gtd-organization-system**, the API is started with `--host 0.0.0.0` in the Makefile. Restart it so it’s actually bound to `0.0.0.0:8765`:
   ```bash
   cd /path/to/gtd-organization-system
   make api
   ```
   You should see: `Uvicorn running on http://0.0.0.0:8765`.

2. **macOS firewall**  
   If the firewall is on, it may block incoming connections to port 8765. In **System Settings → Network → Firewall** (or **Security & Privacy → Firewall**), allow your terminal/Python or temporarily turn off the firewall to test.

3. **If it still fails: run the TUI on the host**  
   Skip Docker for the TUI and run it natively so it uses `127.0.0.1:8765` directly:
   ```bash
   cd gtd-chat-tui-unified
   make setup   # once
   make run     # TUI on host, API on host → no Docker networking
   ```
   Same GTD API, same features; no container involved.

## Linux

If `host.docker.internal` gives connection refused, use host networking so the container shares the host’s network and can use `127.0.0.1:8765`:

```bash
docker compose -f docker-compose.yml -f docker-compose.linux-host.yml run --rm gtd-tui
```

See `docker-compose.linux-host.yml`. On Mac/Windows, host network mode does **not** use your real host’s localhost, so this override is for Linux only.

## Check connectivity

With the API running on the host:

```bash
make docker-check-api
```

This prints `GTD_API_URL` inside the container and hits `/health`. If that fails, the container cannot reach the host (API binding or firewall as above).
