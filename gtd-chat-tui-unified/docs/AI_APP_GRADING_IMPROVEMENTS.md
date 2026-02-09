# If I Were Grading This AI Application — What I’d Improve

Assessment of the GTD chat/TUI system across reliability, safety, observability, UX, and consistency. **Overall: strong design (soul, tools, contextual injection, tests).** These are the improvements that would raise the grade.

---

## 1. **Input and output limits (safety & reliability)**

**Gap:** The chat API accepts `POST /complete` with a `prompt` of any size. No cap on prompt length, and no cap on `save_memory` content length.

**Risk:** A huge prompt can blow context, slow or crash the run, or exhaust memory. The model could try to save a 50KB “memory” and bloat `bot_memories.toml`.

**Improvement:**

- **Prompt:** Reject or truncate `prompt` above a limit (e.g. 16K–32K chars). Return 400 with a clear message.
- **save_memory:** Cap `content` length (e.g. 500–1000 chars) in `ollama_tools.save_memory`; truncate or reject and return a message like "Memory too long; keep it to one short sentence."

**Where:** `chat_server.py` (validate `prompt` length before queueing); `ollama_tools.save_memory` (validate/truncate `content`).

**Implemented:** Prompt limit (default 32K chars, overridable via `CHAT_PROMPT_MAX_CHARS`) in `chat_server.py` for both POST /complete and POST /complete-async; 400 with clear message when over. `save_memory` caps content at 1000 chars (`SAVE_MEMORY_MAX_CHARS`), truncates with "…", and returns "Memory saved (truncated to one short sentence)." when truncated. See `.env.example` for the new env var.

---

## 2. **Structured logging and request ids (observability)**

**Gap:** Logging is mostly `print(..., file=sys.stderr)`. No request ids, no log levels, no easy way to trace one request (e.g. POST /complete) from receipt to response or to correlate with Ollama/GTD calls.

**Improvement:**

- Add a **request id** (e.g. UUID) for each POST /complete and /complete-async; log it at entry and on response/timeout/error; optionally return it in JSON so the client can report it.
- Prefer **structured logging** (e.g. `logging` with a small JSON or key=value format) so you can grep by request_id, level, or endpoint. Even a single `logger.info("complete", extra={"request_id": id, "soul": soul, "prompt_len": len(prompt)})` helps.
- For **ponder**, log one line per cycle with a cycle id or timestamp so you can match ponder_log.toml entries to logs.

**Where:** `chat_server.py` (generate and pass request_id, add logging); optionally a small `service/logger.py` that configures `logging` once.

---

## 3. **Controller path: tools consistency**

**Gap:** When using Ollama Controller, `submit_to_controller` passes `tools=None`. Direct Ollama path uses `tools=ollama_tools.GTD_TOOLS`. If the controller is expected to run tool-calling models, it may need the same tool schema.

**Improvement:**

- If the controller supports tools, pass `GTD_TOOLS` (or the same schema) into the controller submit so behavior matches the direct path.
- If the controller is tool-agnostic and something else runs tools, document that and ensure the “no tools” behavior is intentional (e.g. controller returns plain text only).

**Where:** `ollama.py` → `submit_to_controller` and the controller client.

---

## 4. **Retries and timeouts (reliability)**

**Gap:** GTD API and Ollama calls use timeouts (good), but there’s no retry on transient failures (e.g. connection refused, 502). One blip and the user sees a generic error.

**Improvement:**

- For **GTD API** (api_client, gtd_service): 1–2 retries with backoff for connection errors and 5xx, then surface a clear message (“GTD API unavailable; try again or check GTD_API_URL”).
- For **Ollama** (complete): Optional 1 retry on connection/timeout errors so a brief Ollama restart doesn’t always fail the request.

Keep timeouts as they are; add retries only for clearly transient cases and cap total wait so UX doesn’t degrade.

**Where:** `api_client._get` / `_post` (or a small wrapper); `ollama.complete` call site.

---

## 5. **User-facing error messages (UX)**

**Gap:** Errors often return `str(e)` or a generic “Completion timeout”. Users (and you) benefit from actionable messages.

**Improvement:**

- Map **known cases** to short, actionable messages, e.g.:
  - Timeout → “Request took too long. Try a shorter prompt or check if Ollama is busy.”
  - GTD API unreachable → “Can’t reach GTD API. Is it running? (GTD_API_URL)"
  - Missing prompt → “Please provide a prompt.” (you already do 400 for this)
- Keep a single **generic** fallback for unknown errors and log the full exception server-side (with request_id if you add it).

**Where:** `chat_server.py` (when setting `response_holder["result"]` or sending 504/500); optionally a tiny `service/errors.py` with message mapping.

---

## 6. **Ponder: guardrails and cost**

**Gap:** Ponder runs with full tool access (e.g. get_gtd_context, suggest_tasks_from_daily_log). A buggy or overeager model could call expensive tools every cycle or write many memories.

**Improvement:**

- **Tool rounds:** Cap tool calls per ponder cycle (e.g. 1–2 rounds), similar to `_MAX_TOOL_ROUNDS` for chat, so a ponder can’t spin.
- **Optional:** Disallow or rate-limit high-impact tools in ponder (e.g. no `suggest_tasks_from_daily_log(mode="create_high_confidence")` from ponder, or only allow “review”).
- **Observability:** Log ponder cycle duration and whether tools were called, so you can spot runaway cost.

**Where:** Ponder execution path (e.g. where `ollama.complete` is called for ponder); tool execution can check a “ponder” vs “user” context if you pass it through.

---

## 7. **Health and readiness (operations)**

**Gap:** `/health` is a simple liveness check. There’s no readiness check that verifies “I can actually serve a request” (e.g. Ollama reachable, GTD API reachable if configured).

**Improvement:**

- Add a **readiness** endpoint (e.g. GET /ready) that:
  - Pings Ollama (e.g. list models or a tiny request) and optionally GTD API GET /health if GTD_API_URL is set.
  - Returns 200 if both are OK, 503 if not, with a small JSON body (e.g. `{"ollama": "ok", "gtd_api": "ok"}`).
- Use this in Docker or k8s so the container is only marked ready when dependencies are up.

**Where:** `chat_server.py` (new handler for /ready); optionally call from a separate thread/cache with a short TTL so /ready doesn’t block.

---

## 8. **Tests: integration and failure paths**

**Gap:** Unit tests cover service logic and prompts well. There’s little coverage for “one full POST /complete with a mock Ollama” or “GTD API down → user sees clear error”.

**Improvement:**

- Add a few **integration-style** tests: e.g. start the HTTP server in a thread, POST /complete with a mock or test Ollama, assert 200 and response shape (or 504 when Ollama is slow).
- Add a test that **simulates GTD API unreachable** and asserts the error message is acceptable and doesn’t leak stack traces.
- Optionally test **prompt too long** → 400 once you add the limit.

**Where:** New `service/test_chat_server_integration.py` or extend `test_chat_server.py` with an “integration” section; keep mocks so tests stay fast and hermetic where possible.

---

## 9. **Documentation and runbooks**

**Gap:** Docs are good (README, DOCKER, PONDER_LOOP, CONVERSATIONAL_LOGGING, etc.). What’s missing is a short “ops” view: what to check when chat is slow, when ponder doesn’t run, or when the TUI shows “GTD API” errors.

**Improvement:**

- Add a short **TROUBLESHOOTING.md** or a section in README/DOCKER: e.g. “Chat slow or timeout” → check Ollama model and COMPLETE_TIMEOUT; “GTD commands fail” → check GTD_API_URL and that gtd-api is up; “Ponder not running” → PONDER_INTERVAL_SEC, queue state, and logs.
- Document **env vars** that affect behavior (CHAT_PORT, COMPLETE_TIMEOUT, PONDER_INTERVAL_SEC, GTD_API_URL) in one place (e.g. .env.example plus a table in README).

**Where:** New `docs/TROUBLESHOOTING.md` or a subsection in README; align .env.example and README.

---

## 10. **Security (auth and exposure)**

**Gap:** The chat server binds to 0.0.0.0 and has no auth. For a personal/local TUI that’s often acceptable, but if the same server is ever exposed (e.g. on a shared network or for mobile access), anyone could hit it.

**Improvement:**

- **Document** that the chat API has no authentication and is intended for local or trusted network use; if exposed, use a reverse proxy with auth or a simple API key check.
- **Optional:** Support an optional API key (e.g. CHAT_API_KEY); if set, require a header `X-API-Key` or `Authorization: Bearer <key>` and return 401 otherwise. Keeps local use simple (no env set = no auth) while allowing locked-down deployment.

**Where:** README or DOCKER.md (recommendations); `chat_server.py` (optional key check in the handler).

---

## Priority overview

| Priority | Item | Effort | Impact |
|----------|------|--------|--------|
| High | 1. Prompt + save_memory limits | Low | Prevents abuse and runaway context/cost |
| High | 2. Request id + structured logging | Medium | Debugging and support |
| Medium | 3. Controller tools consistency | Low | Correct behavior when using controller |
| Medium | 4. Retries for GTD API / Ollama | Low–Medium | Fewer spurious failures |
| Medium | 5. User-facing error messages | Low | Better UX |
| Medium | 6. Ponder tool caps / guardrails | Low | Cost and safety |
| Medium | 7. Readiness endpoint | Low | Smoother deployment |
| Lower | 8. Integration tests | Medium | Confidence on deploy |
| Lower | 9. Troubleshooting doc | Low | Ops and onboarding |
| Lower | 10. Auth / exposure doc (and optional key) | Low | Clarity and optional hardening |

Doing **1 (limits)** and **2 (request id + logging)** would already make the app feel more production-ready. The rest can be phased in as you rely on the system more or expose it beyond localhost.
