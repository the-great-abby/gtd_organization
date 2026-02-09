# Ponder loop: idle-time AI reflection

**Status:** Implemented in `service/chat_server.py`. Use env vars `PONDER_IDLE_WAIT_SEC`, `PONDER_INTERVAL_SEC` (set to 0 to disable). See `.env.example`.

**Verify:** Run the chat API and check (1) stderr for `[ponder] cycle started` / `[ponder] cycle finished` when idle, or (2) `GET /ponder-status` (e.g. `curl http://127.0.0.1:5050/ponder-status`) for `last_ponder_iso`, `ponder_count`, and `ponder_enabled`. The model is told in its system prompt that it can run in the background to reflect when idle, so it can answer "yes" when asked.

**Trigger on demand:** `POST /ponder` starts a ponder cycle immediately (returns 200 right away; ponder runs in background). Or type **ponder** in the TUI when using the chat API.

## Goal

When the chat API has **no user request** in the queue, run a **ponder cycle**: one completion where the model can reflect, optionally call tools (e.g. `get_gtd_context`, `save_memory`), and update shared memory. User requests always take priority; pondering only runs when the queue is empty. This uses idle machine time so the persona can “think” and remember things.

---

## Queue: internal first, RabbitMQ later

### Recommendation: **internal (in-process) queue to start**

- **Single process**: One chat API process, one worker loop, one (or a few) TUI clients. An **in-process queue** (e.g. `asyncio.Queue` or `queue.Queue` with a background thread) is enough.
- **Pros**: No extra services, no network, minimal config. Easy to implement and debug. Fits the current `chat_server` model.
- **Cons**: Queue is in memory only. If the process restarts, pending requests are lost and any in-flight ponder is dropped. For “one backend, one user, TUI + optional ponder” that’s acceptable.

### When **RabbitMQ** (or another external queue) helps

Introduce an external queue when you need one or more of:

- **Durability**: Survive process restarts without losing requests (e.g. persist “ponder” jobs or user requests).
- **Multiple workers**: Run the ponder loop in a **separate** process or container from the HTTP server (scale or isolate CPU-heavy ponder).
- **Multiple producers**: Several services (TUI, web UI, cron, MCP) enqueue to the same backend without sharing the same process.
- **Observability**: Use RabbitMQ’s UI or metrics for queue depth and consumer status.

Until then, an internal queue keeps the system simple and avoids running/configuring RabbitMQ.

### If you add RabbitMQ later

- **Queues**: e.g. `chat.requests` (user completions), optionally `chat.ponder` (trigger ponder cycles on a timer or when idle).
- **Worker**: Same loop semantics: consume from `chat.requests` with a short timeout; on timeout (idle), run one ponder cycle, then sleep (throttle). Ponder results don’t go to any client; only tool side effects (e.g. `save_memory`) matter.
- **Chat API**: Instead of putting work on an in-process queue, publish to RabbitMQ and (if sync HTTP is required) wait for the result via a reply queue or a result store.

---

## Worker loop (internal version)

Single loop in the chat API process:

```
loop:
  1. Try to get next item from request_queue (timeout = IDLE_WAIT, e.g. 60s).
  2. If got a user request:
     - Run ollama.complete(prompt, soul_name=...).
     - Send response back to the client (e.g. via callback or stored result).
     - Go to 1.
  3. If timeout (queue empty):
     - Run one ponder cycle (see below).
     - Sleep PONDER_INTERVAL (e.g. 5–10 minutes).
     - Go to 1.
```

- **Request queue**: In-memory. Each item = (prompt, soul, response_callback or Future). HTTP handler enqueues and waits on the Future; worker completes it when done.
- **Ponder cycle**: One call to `ollama.complete(ponder_prompt, soul_name=default_or_config)` with tools enabled. No response is sent to any HTTP client; only tool calls (e.g. `save_memory`) have side effects. Optionally cap tool rounds (e.g. 1–2) so a ponder doesn’t run forever.

---

## Ponder prompt and tools

- **Prompt**: The base prompt gives permission to daydream and to use `get_gtd_context` / `save_memory`. The server injects a **rotating seed** (e.g. "What unexpected connection might exist between two of today's tasks?") so each ponder explores a different angle. The server then **appends a “Recent ponders” section** (last N entries from `ponder_log.toml`) so the model sees what it already explored and can build on it or switch focus instead of repeating. It also adds an **explicit anti-repetition instruction** (do not repeat the same theme or opening; if recent ponders already explored tension/liminal space/“spaces between”, answer the seed in a different way). When the last few log entries show the same theme (e.g. same opening or metaphor cluster), the server adds a **stronger nudge** (e.g. do not start with “I'm sitting here” or revisit that theme this round).
- **Ponder log** (`ponder_log.toml`, project root, same dir as `bot_memories.toml`): After each ponder cycle the server appends a short summary of the model’s reply (timestamp + first ~300 chars). The next ponder’s prompt includes these entries so the model knows what it already daydreamed about; the server uses them both to list “recent ponders” and to detect repetition and inject a stronger “change course” instruction when needed.
- **Tools**: Same as normal completion: `get_gtd_context`, `save_memory`, and any other GTD tools. The model can also add lasting insights via `save_memory` (stored in `bot_memories.toml`), so both “what I pondered” (log) and “what I learned” (memories) are available.
- **Soul**: Use the **ponder soul** (`souls/ponder.md`) for reflection—a creative, associative persona that aims for variety and avoids repeating the same theme. If `souls/ponder.md` is missing, the model still gets the seeds and tools but no persona.
- **Bounded**: One completion + limited tool rounds so each ponder cycle has a fixed max cost.

---

## Throttling (env)

- **PONDER_IDLE_WAIT_SEC** (default 60): How long the worker waits for a user request before considering the queue idle and running a ponder.
- **PONDER_INTERVAL_SEC** (default 300): Sleep **after** each ponder cycle (seconds). Set to **0** to disable the ponder loop. Adjust for battery/heat (e.g. 600 when on battery).

**When does the next ponder run?** After a ponder finishes, the worker sleeps for **PONDER_INTERVAL_SEC** (default 5 min), then waits up to **PONDER_IDLE_WAIT_SEC** (60 s) for a user request. If the queue is still empty, it runs the next ponder. So the **minimum time between ponders** is about 5 min + 0–60 s. To see cycling more often (e.g. for testing), set `PONDER_INTERVAL_SEC=60` so the next ponder runs about 1–2 minutes after the previous one.

**GET /ponder-status** returns `seconds_until_next_ponder` (countdown until the worker wakes from sleep and may run the next ponder) and `ponder_ended_at` so you can confirm the cycle is scheduled.

- Optional: Only run ponder when on AC power or when “idle” for more than N minutes (not yet implemented).

---

## Where it plugs in

- **Service**: `service/chat_server.py` (or a new `service/chat_worker.py` that the server uses).
- **Current**: HTTP handler calls `ollama.complete()` synchronously and returns. Replace with: enqueue (prompt, soul, future), block until future has result (or timeout), then return result.
- **Worker**: A background thread or asyncio task runs the loop above. On startup, start the worker; each POST /complete enqueues and waits on its future; worker processes queue or runs ponder when idle.

---

## Summary

| Topic            | Choice / note                                                |
|------------------|--------------------------------------------------------------|
| Queue            | Start **internal** (in-process); add RabbitMQ if you need durability, multiple workers, or multiple producers. |
| Worker           | One loop: “process next request else one ponder + sleep”.   |
| Ponder           | One completion with a short reflection prompt + tools; no response to client. |
| Throttling       | Wait IDLE_WAIT for work; after ponder, sleep PONDER_INTERVAL. |

This gives you a clear path to implement the ponder loop with minimal moving parts, and a known upgrade path to RabbitMQ if you need it later.
