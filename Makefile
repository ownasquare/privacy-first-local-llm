.DEFAULT_GOAL := help

UV ?= uv
COMPOSE ?= docker compose
CLI := ./bin/local-llm
BASE := -f compose.yaml

.PHONY: help init doctor privacy cost sync lint format test check config \
	bootstrap up up-host up-offline up-nvidia up-amd verify health status logs \
	verify-host down backup restore-check

help: ## Show the supported project commands.
	@awk 'BEGIN {FS = ":.*## "; printf "Privacy-First Local LLM Workbench\n\n"} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

init: ## Generate an untracked .env with private local credentials.
	$(CLI) init

doctor: ## Check project files and report optional runtime prerequisites.
	$(CLI) doctor

privacy: ## Enforce the static local-only privacy contract.
	$(CLI) privacy --strict

cost: ## Estimate monthly local cost and a user-supplied cloud comparison.
	$(CLI) cost

sync: ## Install the locked development dependencies with uv.
	$(UV) sync --frozen --group dev

lint: ## Run source lint and formatting checks.
	$(UV) run ruff check src tests
	$(UV) run ruff format --check src tests

format: ## Apply the project formatter to Python sources and tests.
	$(UV) run ruff check --fix src tests
	$(UV) run ruff format src tests

test: ## Run unit and configuration contract tests.
	$(UV) run pytest -q

check: lint test privacy ## Run every source-level completion check.

config: init ## Render and validate the base Compose configuration.
	$(COMPOSE) $(BASE) --profile container-ollama config --quiet

bootstrap: init ## Start Ollama and download the configured local models.
	$(COMPOSE) $(BASE) --profile bootstrap up -d --wait ollama
	$(COMPOSE) $(BASE) --profile bootstrap run --rm --no-deps pull-chat-model
	$(COMPOSE) $(BASE) --profile bootstrap run --rm --no-deps pull-embedding-model

up: init ## Start the portable container-Ollama stack.
	$(COMPOSE) $(BASE) --profile container-ollama up -d --wait

up-host: init ## Start Open WebUI and Chroma against native host Ollama.
	$(COMPOSE) $(BASE) -f compose.host-ollama.yaml up -d --wait chroma open-webui

up-offline: init ## Start the cached stack with container egress disabled.
	$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama up -d --wait --pull never

up-nvidia: init ## Start the stack with NVIDIA GPU access for Ollama.
	$(COMPOSE) $(BASE) -f compose.nvidia.yaml --profile container-ollama up -d --wait

up-amd: init ## Start the stack with AMD ROCm access for Ollama.
	$(COMPOSE) $(BASE) -f compose.amd.yaml --profile container-ollama up -d --wait

verify: init ## Verify container Ollama, Chroma, and Open WebUI components.
	$(COMPOSE) $(BASE) --profile verify run --rm --build verifier

verify-host: init ## Verify Chroma/Open WebUI against native host Ollama.
	$(COMPOSE) $(BASE) -f compose.host-ollama.yaml --profile verify-host run --rm --build verifier-host

health: ## Check the loopback Ollama and Open WebUI endpoints.
	$(CLI) health --retries 2

status: ## Show stack container and health state.
	$(COMPOSE) $(BASE) --profile container-ollama ps

logs: ## Follow stack logs (interrupt with Ctrl-C).
	$(COMPOSE) $(BASE) --profile container-ollama logs --follow --tail=200

down: ## Stop the stack while preserving all local data.
	$(COMPOSE) $(BASE) --profile container-ollama --profile bootstrap --profile verify down

backup: ## Create a checksummed private data backup (stop writes first).
	$(CLI) backup

restore-check: ## Validate BACKUP=/path/to/archive without extracting it.
	@test -n "$(BACKUP)" || (printf '%s\n' 'Set BACKUP=/path/to/archive.tar.gz' >&2; exit 2)
	$(CLI) restore-check "$(BACKUP)"
