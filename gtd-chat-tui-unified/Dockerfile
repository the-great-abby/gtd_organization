# GTD Chat/TUI — run in Docker with mounts for project + GTD repo, Ollama on host
FROM python:3.12-slim

WORKDIR /app

# Install deps (no venv needed in container)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code (overridden by mount when using docker-compose)
COPY config.py run_tui.py ./
COPY service ./service
COPY tui ./tui

# Default: run TUI (use -it when running so TUI works)
CMD ["python", "run_tui.py"]
