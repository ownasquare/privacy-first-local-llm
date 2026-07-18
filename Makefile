.DEFAULT_GOAL := help

UV ?= uv
DOCKER ?= docker
COMPOSE ?= $(DOCKER) compose
CLI := ./bin/local-llm
VERIFIER_IDENTITY := ./bin/verifier-source-sha256
VERIFIER_IMAGE_REPOSITORY := privacy-first-local-llm-verifier
VERIFIER_SOURCE_LABEL := io.local-llm.verifier-source-sha256
BASE := -f compose.yaml

.PHONY: help first-run init doctor privacy cost benchmark open provision-user observe-continue-egress sync lint format test check config \
	bootstrap up up-host up-offline up-nvidia up-amd verify health status logs \
	status-offline logs-offline \
	verify-host verify-offline verify-offline-identity verify-offline-egress down backup restore-check

help: ## Show the supported project commands.
	@awk 'BEGIN {FS = ":.*## "; printf "Privacy-First Local LLM Workbench\n\n"} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

first-run: ## Prepare and start the portable local stack for the first time.
	$(MAKE) init
	$(MAKE) doctor
	$(MAKE) privacy
	$(MAKE) bootstrap
	$(MAKE) up
	$(MAKE) health
	@printf '%s\n' 'Ready. Run make open, then sign in with the local daily-user values stored in .env.'

init: ## Generate an untracked .env with private local credentials.
	$(CLI) init

doctor: ## Check project files and report optional runtime prerequisites.
	$(CLI) doctor

privacy: ## Enforce the static local-only privacy contract.
	$(CLI) privacy --strict

cost: ## Estimate monthly local cost and a user-supplied cloud comparison.
	$(CLI) cost

benchmark: ## Measure a fixed public synthetic workload and estimate active energy.
	$(CLI) benchmark --runs 3 --output-tokens 96 --estimated-active-watts 80 --artifact artifacts/performance-baseline.json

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
	$(COMPOSE) $(BASE) --profile bootstrap up -d --wait --remove-orphans ollama
	$(COMPOSE) $(BASE) --profile bootstrap run --rm --no-deps pull-chat-model
	$(COMPOSE) $(BASE) --profile bootstrap run --rm --no-deps pull-embedding-model

up: init ## Start the portable container-Ollama stack.
	$(COMPOSE) $(BASE) --profile container-ollama up -d --wait --remove-orphans
	$(CLI) provision-models
	$(CLI) provision-user

up-host: init ## Start Open WebUI and Chroma against native host Ollama.
	$(COMPOSE) $(BASE) -f compose.host-ollama.yaml up -d --wait --remove-orphans chroma open-webui
	$(CLI) provision-models
	$(CLI) provision-user

up-offline: init ## Start the cached stack with isolated apps and the fixed loopback relay.
	$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama up -d --wait --pull never --remove-orphans
	$(CLI) provision-models
	$(CLI) provision-user

up-nvidia: init ## Start the stack with NVIDIA GPU access for Ollama.
	$(COMPOSE) $(BASE) -f compose.nvidia.yaml --profile container-ollama up -d --wait --remove-orphans
	$(CLI) provision-models
	$(CLI) provision-user

up-amd: init ## Start the stack with AMD ROCm access for Ollama.
	$(COMPOSE) $(BASE) -f compose.amd.yaml --profile container-ollama up -d --wait --remove-orphans
	$(CLI) provision-models
	$(CLI) provision-user

provision-user: init ## Create or confirm the least-privilege daily Open WebUI account.
	$(CLI) provision-user

observe-continue-egress: ## Record a bounded, content-free Continue traffic observation.
	$(CLI) observe-continue-egress --samples 180 --artifact artifacts/continue-egress.json

verify: init ## Verify container Ollama, Chroma, and Open WebUI components.
	@set -eu; source_sha="$$($(VERIFIER_IDENTITY))"; image="$(VERIFIER_IMAGE_REPOSITORY):source-$$source_sha"; \
		VERIFIER_SOURCE_SHA256="$$source_sha" VERIFIER_IMAGE="$$image" $(COMPOSE) $(BASE) --profile verify run --rm --build verifier

verify-host: init ## Verify Chroma/Open WebUI against native host Ollama.
	@set -eu; source_sha="$$($(VERIFIER_IDENTITY))"; image="$(VERIFIER_IMAGE_REPOSITORY):source-$$source_sha"; \
		VERIFIER_SOURCE_SHA256="$$source_sha" VERIFIER_IMAGE="$$image" $(COMPOSE) $(BASE) -f compose.host-ollama.yaml --profile verify-host run --rm --build verifier-host

verify-offline-egress: init ## Prove the offline app and relay cannot reach a direct Internet IP.
	@set -eu; for service in open-webui offline-loopback-gateway; do \
		$(COMPOSE) $(BASE) -f compose.offline.yaml exec -T "$$service" curl --version >/dev/null 2>&1 || { printf '%s\n' "Offline egress probe unavailable in $$service" >&2; exit 2; }; \
		if $(COMPOSE) $(BASE) -f compose.offline.yaml exec -T "$$service" curl --silent --output /dev/null --connect-timeout 3 --max-time 5 http://1.1.1.1/cdn-cgi/trace >/dev/null 2>&1; then printf '%s\n' "Unexpected outbound access from $$service" >&2; exit 1; fi; \
		printf '%s\n' "[ok] outbound network denied for $$service"; \
	done

verify-offline-identity: ## Require a cached verifier built from the current verifier sources.
	@set -eu; source_sha="$$($(VERIFIER_IDENTITY))"; image="$(VERIFIER_IMAGE_REPOSITORY):source-$$source_sha"; \
		if ! label="$$($(DOCKER) image inspect --format '{{ index .Config.Labels "$(VERIFIER_SOURCE_LABEL)" }}' "$$image" 2>/dev/null)"; then printf '%s\n' 'Source-current cached verifier missing; run make verify while online first.' >&2; exit 2; fi; \
		if [ "$$label" != "$$source_sha" ]; then printf '%s\n' 'Cached verifier source identity mismatch; run make verify while online first.' >&2; exit 2; fi

verify-offline: init verify-offline-identity verify-offline-egress ## Verify a cached stack without egress, pulls, or builds.
	@set -eu; source_sha="$$($(VERIFIER_IDENTITY))"; image="$(VERIFIER_IMAGE_REPOSITORY):source-$$source_sha"; \
		if ! label="$$($(DOCKER) image inspect --format '{{ index .Config.Labels "$(VERIFIER_SOURCE_LABEL)" }}' "$$image" 2>/dev/null)"; then printf '%s\n' 'Source-current cached verifier missing; run make verify while online first.' >&2; exit 2; fi; \
		if [ "$$label" != "$$source_sha" ]; then printf '%s\n' 'Cached verifier source identity mismatch; run make verify while online first.' >&2; exit 2; fi; \
		status=0; VERIFIER_SOURCE_SHA256="$$source_sha" VERIFIER_IMAGE="$$image" $(COMPOSE) $(BASE) -f compose.offline.yaml --profile verify up --no-deps --no-build --pull never --abort-on-container-exit --exit-code-from verifier verifier || status=$$?; \
		VERIFIER_SOURCE_SHA256="$$source_sha" VERIFIER_IMAGE="$$image" $(COMPOSE) $(BASE) -f compose.offline.yaml --profile verify rm -f verifier >/dev/null 2>&1 || true; exit $$status

health: ## Check the loopback Ollama and Open WebUI endpoints.
	$(CLI) health --retries 2

open: health ## Check the interface, then open the Private Workbench home.
	$(CLI) open

status: ## Show normal-mode stack container and health state.
	$(COMPOSE) $(BASE) --profile container-ollama ps

logs: ## Follow normal-mode stack logs (interrupt with Ctrl-C).
	$(COMPOSE) $(BASE) --profile container-ollama logs --follow --tail=200

status-offline: ## Show offline app, model, and loopback-relay state.
	$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama ps

logs-offline: ## Follow offline app, model, and loopback-relay logs.
	$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama logs --follow --tail=200

down: ## Stop the stack while preserving all local data.
	$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama --profile bootstrap --profile verify down --remove-orphans

backup: ## Create a checksummed private data backup (stop writes first).
	$(CLI) backup

restore-check: ## Validate BACKUP=/path/to/archive without extracting it.
	@test -n "$(BACKUP)" || (printf '%s\n' 'Set BACKUP=/path/to/archive.tar.gz' >&2; exit 2)
	$(CLI) restore-check "$(BACKUP)"
