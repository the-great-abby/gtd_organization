# GTD Chat/TUI Unified — Makefile
# Run `make` or `make help` to see targets.

.PHONY: help setup run tui test clean api-local docker-build docker-run docker-chat docker-up docker-up-full chat docker-check-api

VENV := .venv
PY    := $(VENV)/bin/python
PIP   := $(VENV)/bin/pip

# Path to gtd-organization-system: prefer sibling repo (e.g. under gtd_system parent), else ~/code/gtd-organization-system
GTD_REPO_PATH ?= $(shell (cd "$(CURDIR)/../gtd-organization-system" 2>/dev/null && pwd) || echo "$(HOME)/code/gtd-organization-system")
export GTD_REPO_PATH

# -----------------------------------------------------------------------------
# Default: show help
# -----------------------------------------------------------------------------
help:
	@echo "GTD Chat/TUI Unified — targets:"
	@echo ""
	@echo "  make setup    Create .venv and install dependencies"
	@echo "  make run      Run the GTD TUI (Capture + What now)"
	@echo "  make tui      Same as run"
	@echo "  make api-local  Run local GTD API server (port 8766); set GTD_API_URL=http://127.0.0.1:8766"
	@echo "  make test     Quick sanity check (config + service)"
	@echo "  make test-unit  Run unit tests (service layer)"
	@echo "  make clean   Remove .venv and __pycache__"
	@echo "  make docker-build  Build Docker image"
	@echo "  make docker-run    Run TUI in Docker (mounts + Ollama at host.docker.internal:11434)"
	@echo "  make docker-chat   Run chat API in Docker only; use TUI on host with CHAT_API_URL=http://127.0.0.1:5050"
	@echo "  make docker-up     Run chat + TUI in Docker (GTD API on host)"
	@echo "  make docker-up-full  Run gtd-api + chat + TUI all in Docker (same network, container names)"
	@echo ""
	@echo "First time:  make setup && make run"
	@echo "Docker:      make docker-build / docker-run (GTD_REPO_PATH auto-set to sibling or ~/code/gtd-organization-system)"

# -----------------------------------------------------------------------------
# Setup: venv + pip install
# -----------------------------------------------------------------------------
setup:
	@echo "Creating venv..."
	python3 -m venv $(VENV)
	@echo "Installing dependencies..."
	$(PIP) install -r requirements.txt
	@echo "Done. Run: make run"

docker-down:
	docker compose down

# -----------------------------------------------------------------------------
# Run the TUI (requires setup first)
# -----------------------------------------------------------------------------
run: $(PY)
	$(PY) run_tui.py

tui: run

# -----------------------------------------------------------------------------
# Local GTD API server (no external bash; TUI/skills call this API)
# -----------------------------------------------------------------------------
api-local: $(PY)
	$(PY) -m service.gtd_api_server

# -----------------------------------------------------------------------------
# Test: config and service work (no TUI); unit tests for service layer
# -----------------------------------------------------------------------------
test: $(PY)
	$(PY) -c "\
from config import GTD_REPO_ROOT, bin_path; \
assert bin_path('gtd-capture').exists(), 'gtd-capture not found'; \
assert bin_path('gtd-now').exists(), 'gtd-now not found'; \
from service import capture, what_now; \
r = what_now(); \
assert isinstance(r, dict) and r.get('ok'), f'what_now failed: {r}'; \
print('OK: config and service')"

# Run all unit tests (service/*_test*.py and test_*.py) with unittest/pytest
test-unit: $(PY)
	$(PY) -m pytest service/ -v --tb=short -q 2>/dev/null || $(PY) -m unittest discover -s service -p "test_*.py" -v

# -----------------------------------------------------------------------------
# Clean
# -----------------------------------------------------------------------------
clean:
	rm -rf $(VENV)
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned. Run: make setup"

# -----------------------------------------------------------------------------
# Docker: run TUI with mounts and Ollama on host (host.docker.internal:11434)
# -----------------------------------------------------------------------------
docker-build:
	docker compose build

docker-run:
	@echo "Run with: docker compose run --rm gtd-tui"
	@echo "GTD_REPO_PATH=$(GTD_REPO_PATH)"
	docker compose run --rm gtd-tui

#	@echo "Run local GTD API server (port 8766); set GTD_API_URL=http://127.0.0.1:8766"
docker-api:
	docker compose up -d gtd-api

# Run only the chat API in Docker (Ollama on host). Then run TUI on host with CHAT_API_URL=http://127.0.0.1:5050
docker-chat:
	@echo "Chat API in Docker on port 5050. On host set CHAT_API_URL=http://127.0.0.1:5050 and run: make run"
	docker compose up chat

# Run chat + TUI in Docker (GTD API still on host). Start chat in background then run TUI.
docker-up:
	@echo "Starting chat in background; then run TUI (TUI uses http://chat:5050, GTD API on host)..."
	docker compose up -d chat
	docker compose run --rm gtd-tui

# Run full stack in Docker: gtd-api + chat + TUI (all use container names: gtd-api:8765, chat:5050)
# gtd-tui depends_on gtd-api with condition: service_healthy, so the TUI only starts after the API is up.
docker-up-full:
	@echo "Starting gtd-api + chat in background; then run TUI (waits for API to be healthy)..."
	docker compose up -d gtd-api chat
	docker compose run --rm gtd-tui

# Chat API on host (for local dev or when not using Docker for chat)
chat: $(PY)
	$(PY) -m service.chat_server

# Check that the container can reach the GTD API on the host (run "make api" in gtd-organization-system first)
docker-check-api:
	@echo "Checking GTD_API_URL and connectivity from inside a container..."
	docker compose run --rm -T gtd-tui python -c "\
import os; url = os.environ.get('GTD_API_URL', ''); print('GTD_API_URL:', url); \
import urllib.request; r = urllib.request.urlopen(url.rstrip('/') + '/health', timeout=5); print('Health:', r.read().decode())"

# -----------------------------------------------------------------------------
# Ensure venv exists (used by run/test)
# -----------------------------------------------------------------------------
$(PY):
	@echo "Run 'make setup' first."
	@exit 1
