# Advice Worker Deprecation

The wizard personas have been migrated to souls in `souls/`. The TUI uses the **chat API** (or Ollama directly) for `advice <question>`, and the **ponder loop** handles idle-time reflection. Together, they replace the separate advice worker.

## What changed

1. **Personas → souls**  
   All wizard personas (hank, david, cal, james, etc.) are now soul files in `gtd-chat-tui-unified/souls/`. Use `advice @hank <question>` or `soul hank` then `advice <question>`.

2. **Chat API handles advice**  
   `advice <question>` sends to POST /complete with a soul; it uses shared memory (`bot_memories.toml`), GTD tools, and `save_memory`.

3. **Ponder handles reflection**  
   When the queue is idle, the ponder cycle runs; it uses `souls/ponder.md` and can call `save_memory`.

## Removing the advice worker

To fully remove the advice worker (`gtd_advice_worker.py`):

### 1. Wizard (gtd-wizard-tools.sh)

- **"Get Advice"** (option 11): Change from queueing to RabbitMQ/advice_queue to calling the chat API instead.
- Call `POST {CHAT_API_URL}/complete` with `{"prompt": question, "soul": persona}`.
- If CHAT_API_URL is unset, fall back to `gtd-advise` or a prompt to use the TUI.

### 2. Web backend

- **POST /api/advice** with `background=true`: Either call the chat API synchronously (may be slow) or remove background mode and require foreground only.
- Optionally redirect the web UI to use the TUI for advice.

### 3. Cleanup

- Stop and remove references to `gtd_advice_worker.py`.
- Remove RabbitMQ queue `gtd_advice` usage for advice.
- Update Makefile targets: `advice-worker-start`, `advice-worker-stop`.
- Update `gtd_api.py` WORKER_MAKE_TARGETS to drop `"advice"`.

## Benefits

- One advice path: chat API + souls + memories.
- No duplicate persona definitions.
- Ponder provides reflection without a separate worker.
- Souls can use `save_memory` and shared memories.
