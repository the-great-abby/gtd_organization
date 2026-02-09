# GTD Organization System Makefile
# This Makefile contains all GTD-related commands and targets

# Configuration
GTD_BASE_DIR ?= $(HOME)/code/gtd-organization-system
GTD_BIN_DIR = $(GTD_BASE_DIR)/bin
GTD_MCP_DIR = $(GTD_BASE_DIR)/mcp
GTD_ZSH_DIR = $(GTD_BASE_DIR)/zsh

# Default variables
QUESTION ?= "Help review my daily log using daily log review runbook."
GTD_REVIEW_CMD ?= "gtd read-daily-log today"
CMD ?=

# Repo venv (make setup-venv). Override: VENV_DIR=my_venv, USE_MCP_VENV=1, REQUIREMENTS=..., ROOT=...
REPO_ROOT ?= $(shell (cd $(dir $(lastword $(MAKEFILE_LIST))) && git rev-parse --show-toplevel 2>/dev/null) || (cd $(dir $(lastword $(MAKEFILE_LIST))) && pwd))
ROOT ?= $(REPO_ROOT)
VENV_DIR ?= .venv
REQUIREMENTS ?= requirements.txt
USE_MCP_VENV ?=
VENV_PYTHON = $(ROOT)/$(VENV_DIR)/bin/python
VENV_PIP = $(ROOT)/$(VENV_DIR)/bin/pip

# GTD System Commands
.PHONY: api-setup api api-status
.PHONY: gtd-wizard gtd-wizard-2col gtd-wizard-fuzzy gtd-wizard-full gtd-capture gtd-process gtd-review gtd-sync gtd-advise gtd-learn gtd-status gtd-diagram
.PHONY: worker-deep-start worker-deep-stop worker-vector-start worker-vector-stop worker-task-org-start worker-task-org-stop worker-brain-sync-start worker-brain-sync-stop worker-status worker-deep-status worker-vector-status worker-task-org-status rabbitmq-status filewatcher-start filewatcher-stop filewatcher-status filewatcher-scan scheduler-start scheduler-stop scheduler-status scheduler-run verify-nodeport diagnose-nodeport vector-db-init-extension vector-db-init-schema
.PHONY: gtd-cli gtd-cli-help gtd-setup-completion gtd-test-tui-bypass gtd-check-ollama gtd-test-priority gtd-ollama-status gtd-ollama-list gtd-tui
.PHONY: advice-worker-start advice-worker-stop advice-worker-status
.PHONY: setup-venv
.PHONY: claude-ask-interactive claude-ask-interactive-debug claude-ask-interactive-force-ollama claude-ask-interactive-force-ollama-8b claude-ask-interactive-force-ollama-3b claude-ask-tui
.PHONY: services-deploy-rabbitmq services-deploy-database services-deploy-all services-start-rabbitmq services-start-database services-start-all

setup-venv: ## Create repo .venv and install requirements (run once)
	@if [ "$(CURDIR)" != "$(ROOT)" ]; then $(MAKE) -C $(ROOT) setup-venv; exit $$?; fi
	@if [ ! -d "$(ROOT)/$(VENV_DIR)" ]; then \
		echo "Creating repo venv at $(ROOT)/$(VENV_DIR)..."; \
		python3 -m venv "$(ROOT)/$(VENV_DIR)" || { echo "❌ Need python3 and venv (e.g. brew install python3)"; exit 1; }; \
	fi
	@echo "Installing/updating dependencies from $(REQUIREMENTS)..."
	@$(VENV_PIP) install -q --upgrade pip
	@$(VENV_PIP) install -r "$(ROOT)/$(REQUIREMENTS)" || { echo "⚠️  Some optional deps may have failed; core TUI deps should be OK."; exit 0; }
gtd-wizard:
	@$(GTD_BASE_DIR)/bin/gtd-wizard

# Wizard with 2-column layout
gtd-wizard-2col:
	@$(GTD_BASE_DIR)/bin/gtd-wizard --columns=2

# Wizard with fuzzy search enabled
gtd-wizard-fuzzy:
	@$(GTD_BASE_DIR)/bin/gtd-wizard --fuzzy

# Wizard with both 2-column layout and fuzzy search
gtd-wizard-full:
	@$(GTD_BASE_DIR)/bin/gtd-wizard --columns=2 --fuzzy

# Quick capture
gtd-capture:
	@echo "📥 Quick Capture"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@read -p "What do you want to capture? " item && \
		gtd-capture "$$item" || echo "❌ Capture failed"

# Process inbox
gtd-process:
	@gtd-process

# Review
gtd-review:
	@echo "📋 GTD Review"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo "1) Daily review"
	@echo "2) Weekly review"
	@echo "3) Monthly review"
	@echo "4) Quarterly review"
	@echo "5) Yearly review"
	@echo ""
gtd-sync:
	@gtd-brain-sync

# Get advice
gtd-advise:
	@echo "🤖 Get Advice"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@read -p "What do you need advice about? " question && \
		gtd-advise --random "$$question" || echo "❌ Advice failed"

# Learn GTD
gtd-learn:
	@gtd-learn

# System status
gtd-status:
	@echo "📊 GTD System Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
gtd-diagram:
	@echo "🎨 Diagram Generator"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@echo "1) Mindmap"
	@echo "2) Flowchart"
	@echo "3) List diagrams"
	@echo ""
worker-deep-start:
	@echo "Starting Deep Analysis Worker..."
	@if pgrep -f "gtd_deep_analysis_worker.py" >/dev/null; then \
worker-deep-stop:
	@echo "Stopping Deep Analysis Worker..."
	@if pgrep -f "gtd_deep_analysis_worker.py" >/dev/null; then \
		pkill -f "gtd_deep_analysis_worker.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_deep_analysis_worker.py" >/dev/null; then \
			echo "✅ Worker stopped"; \
		else \
			pkill -9 -f "gtd_deep_analysis_worker.py"; \
			echo "✅ Worker force stopped"; \
		fi; \
	else \
		echo "ℹ️  Worker not running"; \
	fi

worker-vector-start:
	@echo "Starting Vectorization Worker..."
	@if pgrep -f "gtd_vector_worker.py" >/dev/null; then \
worker-vector-stop:
	@echo "Stopping Vectorization Worker..."
	@if pgrep -f "gtd_vector_worker.py" >/dev/null; then \
		pkill -f "gtd_vector_worker.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_vector_worker.py" >/dev/null; then \
			echo "✅ Worker stopped"; \
		else \
			pkill -9 -f "gtd_vector_worker.py"; \
			echo "✅ Worker force stopped"; \
		fi; \
	else \
		echo "ℹ️  Worker not running"; \
	fi

worker-task-org-start:
	@echo "Starting Task Organization Worker..."
	@if pgrep -f "gtd_task_organize_worker.py" >/dev/null; then \
worker-task-org-stop:
	@echo "Stopping Task Organization Worker..."
	@if pgrep -f "gtd_task_organize_worker.py" >/dev/null; then \
		pkill -f "gtd_task_organize_worker.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_task_organize_worker.py" >/dev/null; then \
			echo "✅ Worker stopped"; \
		else \
			pkill -9 -f "gtd_task_organize_worker.py"; \
			echo "✅ Worker force stopped"; \
		fi; \
	else \
		echo "ℹ️  Worker not running"; \
	fi

worker-brain-sync-start:
	@echo "Starting Second Brain Sync Worker..."
	@if pgrep -f "gtd_second_brain_sync_worker.py" >/dev/null; then \
worker-brain-sync-stop:
	@echo "Stopping Second Brain Sync Worker..."
	@if pgrep -f "gtd_second_brain_sync_worker.py" >/dev/null; then \
		pkill -f "gtd_second_brain_sync_worker.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_second_brain_sync_worker.py" >/dev/null; then \
			echo "✅ Worker stopped"; \
		else \
			pkill -9 -f "gtd_second_brain_sync_worker.py"; \
			echo "✅ Worker force stopped"; \
		fi; \
	else \
		echo "ℹ️  Worker not running"; \
	fi

worker-status:
	@echo "📊 Background Worker Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
filewatcher-start:
	@echo "Starting Vector Filewatcher..."
	@if pgrep -f "gtd_vector_filewatcher.py" >/dev/null; then \
filewatcher-stop:
	@echo "Stopping Vector Filewatcher..."
	@if pgrep -f "gtd_vector_filewatcher.py" >/dev/null; then \
		pkill -f "gtd_vector_filewatcher.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_vector_filewatcher.py" >/dev/null; then \
			echo "✅ Filewatcher stopped"; \
		else \
			pkill -9 -f "gtd_vector_filewatcher.py"; \
			echo "✅ Filewatcher force stopped"; \
		fi; \
	else \
		echo "ℹ️  Filewatcher not running"; \
	fi

filewatcher-status:
	@echo "📁 Vector Filewatcher Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@if pgrep -f "gtd_vector_filewatcher.py" >/dev/null; then \
		pid=$$(pgrep -f "gtd_vector_filewatcher.py"); \
filewatcher-scan:
	@echo "🔍 Scanning existing files and queueing for vectorization..."
	@echo ""
	@$(GTD_BASE_DIR)/bin/gtd-vector-scan-existing

scheduler-start:
	@echo "Starting Deep Analysis Scheduler Daemon..."
	@$(GTD_BASE_DIR)/bin/gtd-deep-analysis-scheduler-daemon start

scheduler-stop:
	@echo "Stopping Deep Analysis Scheduler Daemon..."
	@$(GTD_BASE_DIR)/bin/gtd-deep-analysis-scheduler-daemon stop

scheduler-status:
	@$(GTD_BASE_DIR)/bin/gtd-deep-analysis-scheduler-daemon status

scheduler-run:
	@echo "Running deep analysis scheduler (one-time check)..."
	@$(GTD_BASE_DIR)/bin/gtd-deep-analysis-scheduler

# Convenience targets (aliases for worker-status)
worker-deep-status:
	@echo "📊 Deep Analysis Worker Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@if pgrep -f "gtd_deep_analysis_worker.py" >/dev/null; then \
		pid=$$(pgrep -f "gtd_deep_analysis_worker.py"); \
worker-vector-status:
	@echo "📊 Vectorization Worker Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@if pgrep -f "gtd_vector_worker.py" >/dev/null; then \
		pid=$$(pgrep -f "gtd_vector_worker.py"); \
worker-task-org-status:
	@echo "📊 Task Organization Worker Status"
	@echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
	@echo ""
	@if pgrep -f "gtd_task_organize_worker.py" >/dev/null; then \
		pid=$$(pgrep -f "gtd_task_organize_worker.py"); \
rabbitmq-status:
	@$(GTD_BASE_DIR)/bin/gtd-rabbitmq-status

verify-nodeport: ## Verify NodePort services are configured correctly
	@bash $(GTD_BASE_DIR)/bin/verify-nodeport

diagnose-nodeport: ## Diagnose NodePort connectivity issues
	@bash $(GTD_BASE_DIR)/bin/diagnose-nodeport

vector-db-init-extension: ## Create pgvector extension (requires postgres superuser)
	@bash $(GTD_BASE_DIR)/bin/gtd-create-pgvector-extension

vector-db-init-schema: ## Initialize vector database schema (after extension is created)
	@$(GTD_BASE_DIR)/bin/gtd-vector-db-status init

# Advice Worker Management
claude-ask-interactive-force-ollama: ## Ask Claude interactively with Ollama ONLY mode (forces all requests to Ollama)
	@echo "Asking Claude interactively (TUI) - Ollama ONLY mode..."
claude-ask-interactive-force-ollama-8b: ## Ask Claude interactively with Ollama ONLY mode (8b model, better for tools)
	@echo "Asking Claude interactively (TUI) - Ollama ONLY with 8b model..."
claude-ask-interactive-force-ollama-3b: ## Ask Claude interactively with Ollama ONLY mode (3b model, limited tool support)
	@echo "Asking Claude interactively (TUI) - Ollama ONLY with 3b model (may struggle with tools)..."
claude-ask-interactive: ## Ask Claude interactively (hybrid mode, tool calls hidden)
	@echo "Asking Claude interactively (TUI) - Hybrid mode..."
claude-ask-interactive-debug: ## Ask Claude interactively with Debug mode (shows tool calls)
	@echo "Asking Claude interactively (TUI) - Debug mode..."
claude-ask-tui:
	@echo "Starting Claude Ask TUI..."
gtd-cli: ## Run GTD CLI (bypasses LLM, direct tool execution)
	@$(GTD_BASE_DIR)/bin/gtd-cli $(CMD)

gtd-cli-help: ## Show GTD CLI help and available commands
	@echo "🚀 GTD CLI - Direct command execution (no LLM needed!)"
	@echo ""
	@$(GTD_BASE_DIR)/bin/gtd-cli --list
	@echo ""
gtd-setup-completion: ## Setup tab completion for GTD CLI
	@echo "Setting up GTD CLI tab completion..."
	@echo "source $(GTD_BASE_DIR)/zsh/functions/_gtd_cli_complete.zsh" >> ~/.zshrc
gtd-test-tui-bypass: ## Test GTD CLI bypass in TUI (interactive demo)
	@$(GTD_BASE_DIR)/bin/test-gtd-tui

test: ## Run Python unit tests (tests/test_*.py)
	@cd $(ROOT) && python3 -m pytest tests/ -v --tb=short -q 2>/dev/null || python3 -m unittest discover -s tests -p "test_*.py" -v

gtd-check-ollama: ## Check Ollama process health and connections
gtd-test-priority: ## Test priority queue system (Priority 5 vs 10)
gtd-ollama-status: ## Check status of Ollama async requests  
	@$(GTD_BASE_DIR)/bin/gtd-ollama-async-status $(ID)

gtd-ollama-list: ## List all active Ollama requests
	@$(GTD_BASE_DIR)/bin/gtd-ollama-async-status --list

gtd-tui:
	@echo "Starting GTD TUI..."
	cd $(GTD_BASE_DIR)/mcp && source venv/bin/activate && venv/bin/python ~/code/gtd-organization-system/bin/gtd-wizard-tui.py

advice-worker-start: ## Start advice worker daemon (set GTD_ADVICE_WORKER_COUNT=N for multiple workers)
	@echo "Starting advice worker(s)..."
advice-worker-stop: ## Stop advice worker daemon
	@echo "Stopping Advice Worker..."
	@if pgrep -f "gtd_advice_worker.py" >/dev/null; then \
		pkill -f "gtd_advice_worker.py"; \
		sleep 1; \
		if ! pgrep -f "gtd_advice_worker.py" >/dev/null; then \
			echo "✅ Worker stopped"; \
		else \
			pkill -9 -f "gtd_advice_worker.py"; \
			echo "✅ Worker force stopped"; \
		fi; \
	else \
		echo "ℹ️  Worker not running"; \
	fi

advice-worker-status: ## Check advice worker status
	@if pgrep -f "gtd_advice_worker.py" >/dev/null; then \
		COUNT=$$(pgrep -f 'gtd_advice_worker.py' | wc -l | tr -d ' '); \
		PIDS=$$(pgrep -f 'gtd_advice_worker.py' | tr '\n' ' '); \
services-deploy-rabbitmq: ## Deploy RabbitMQ to Kubernetes
	@echo "🐰 Deploying RabbitMQ to Kubernetes..."
	@cd $(HOME)/code/external_services/rabbitmq && make setup

services-deploy-database: ## Deploy PostgreSQL database to Kubernetes
	@echo "🗄️  Deploying PostgreSQL database to Kubernetes..."
	@cd $(HOME)/code/external_services/database && make start

services-deploy-all: services-deploy-rabbitmq services-deploy-database ## Deploy all external services

services-start-rabbitmq: services-deploy-rabbitmq ## Alias for deploy
services-start-database: services-deploy-database ## Alias for deploy
services-start-all: services-deploy-all ## Alias for deploy-all

api-setup:
	@echo "Setting up API..."
	@cd $(GTD_BASE_DIR)/api && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
	@echo "API setup"

api:
	@echo "Starting API..."
	@cd $(GTD_BASE_DIR)/api && source .venv/bin/activate && uvicorn main:app --reload --host 0.0.0.0 --port 8765
	@echo "API started"


api-status:
	@echo "API status..."
	@curl http://localhost:8765/health
	@echo "API status"

