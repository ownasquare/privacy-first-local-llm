# Qwen3 Instruct Default Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the thinking-only `qwen3:4b` default with the explicit non-thinking `qwen3:4b-instruct-2507-q4_K_M` artifact while preserving privacy controls, rollback state, and honest validation boundaries.

**Architecture:** Keep the existing Ollama/Open WebUI/Chroma topology and model-provisioning client. Change only the selected chat-model identity, make the runtime verifier reject structured or tagged reasoning output, pull and lock the new artifact through the supported online lifecycle, and create the new same-ID private Open WebUI record. Preserve the old model and historical acceptance evidence for rollback; require fresh browser/RAG acceptance for the new identity.

**Tech Stack:** Ollama 0.32.1, Open WebUI v0.10.2, Docker Compose, Python 3.11, pytest, YAML/Markdown configuration.

---

### Task 1: Lock the new default contract

**Files:**
- Modify: `.env.example`
- Modify: `compose.yaml`
- Modify: `compose.host-ollama.yaml`
- Modify: `.continue/config.yaml.example`
- Modify: `tests/runtime/verify_stack.py`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Change every active default surface**

Set the tracked default and Compose/verifier fallbacks to:

```text
qwen3:4b-instruct-2507-q4_K_M
```

Keep synthetic unit fixtures that merely prove arbitrary-tag parsing unchanged; they do not define the product default.

- [x] **Step 2: Make the direct verifier reject reasoning output**

Send top-level `"think": False` to Ollama, require a non-empty marker response, and fail without logging response text when either `message.thinking` is non-empty or content contains `<think>`/`<thinking>` tags. Record only `"reasoning_output": "absent"` in the redacted artifact.

- [x] **Step 3: Tighten the contract test**

Assert the exact instruct tag in `.env.example` and the bootstrap service, and assert the verifier contains the top-level false control plus redacted reasoning checks.

- [x] **Step 4: Run focused source checks**

Run:

```bash
uv run pytest -q tests/contract/test_compose_contract.py tests/unit/test_cli.py tests/unit/test_webui.py tests/unit/test_privacy.py
uv run ruff check src tests
uv run ruff format --check src tests
```

Expected: all selected tests and both Ruff checks pass.

### Task 2: Transition safely from offline to online and pull the artifact

**Files:**
- Modify without printing: `.env`
- Modify after readback: `config/models.lock.yaml`

- [x] **Step 1: Update the protected live selection**

Replace only the existing `CHAT_MODEL` line in `.env`; do not read or print the file or any other values.

- [x] **Step 2: Leave offline mode through the project lifecycle**

Run `make down`, then confirm no project containers or stale loopback gateway remain. Do not remove volumes, model blobs, or unrelated resources.

- [x] **Step 3: Pull through supported online bootstrap**

Run `make bootstrap`. Allow the explicit instruct artifact and already-selected embedding artifact to complete without interruption.

- [x] **Step 4: Read back immutable identity**

Query the local Ollama tags endpoint with a bounded redaction-safe selector that prints only the selected model name, full digest, exact byte size, and capabilities. Update `config/models.lock.yaml` from that real readback; keep the old thinking artifact cached but no longer selected.

### Task 3: Start online, provision, and prove direct non-thinking output

**Files:**
- Runtime state only; no persistent data deletion
- Generated ignored artifact: `artifacts/runtime-verification.json`

- [x] **Step 1: Start the online stack**

Run `make up`. Require all three application services healthy and automatic model provisioning to create the new private same-ID record.

- [x] **Step 2: Verify the private record**

Read only the new record's ID, active/private/native status, managed parameter defaults, and capability profile. Do not print credentials, account IDs, tokens, or raw API bodies.

- [x] **Step 3: Run the direct selected-result proof**

Run `make verify`. Require the redacted verifier artifact to name the instruct tag and report `reasoning_output=absent`; do not print prompt or response content.

- [x] **Step 4: Confirm rollback preservation and runtime mode**

### Task 3A: Harden provisioning and close stale browser routing

**Files:**
- Modify: `src/local_llm_ops/webui.py`
- Modify: `src/local_llm_ops/cli.py`
- Modify: `compose.yaml`
- Modify: `tests/unit/test_webui.py`
- Modify: `tests/unit/test_cli.py`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Make capabilities authoritative and failures redaction-safe**

Replace capabilities with the exact allowlist; validate bearer-token shape and length; sanitize
request-construction, opener, protocol, HTTP, JSON, and size failures.

- [x] **Step 2: Require exact post-mutation readback**

After every create/update, GET and validate the full private administrator-owned native managed
record before reporting success.

- [x] **Step 3: Retire stale project rows and enforce effective routing**

Discover native and paginated custom rows, soft-disable only stale rows carrying the project
marker after ownership/privacy checks, set the current default, and require authenticated refreshed
catalog inclusion/exclusion. Preserve every Ollama blob.

- [x] **Step 4: Validate focused and live behavior**

Run focused tests, re-provision the live row, confirm the stale row inactive, selected row active,
default/catalog routing current, and both selected/rollback blobs cached.

Read the Ollama inventory and confirm both `359d7dd4bcda` (old thinking artifact) and the new instruct artifact remain cached. Confirm the running Compose configuration is online rather than the offline gateway override.

### Task 4: Update current-truth documentation without rewriting history

**Files:**
- Modify: `README.md`
- Modify: `docs/local-llm/ARCHITECTURE.md`
- Modify: `docs/local-llm/MODEL-INVENTORY.md`
- Modify: `docs/local-llm/QUICKSTART.md`
- Modify: `docs/local-llm/TESTING.md`
- Modify: `docs/local-llm/TROUBLESHOOTING.md`
- Modify: `docs/local-llm/PRIVACY-THREAT-MODEL.md`
- Modify: `docs/local-llm/2026-07-17-build-completion.md`
- Modify: `docs/local-llm/2026-07-17-online-browser-acceptance.md`
- Modify: `docs/local-llm/2026-07-17-webui-model-provisioning.md`
- Create: `docs/local-llm/decisions/0004-qwen3-instruct-default.md`
- Create: `docs/local-llm/2026-07-17-qwen3-instruct-migration.md`

- [x] **Step 1: Update current default and inventory claims**

Use the exact tag, observed full digest, exact size, and non-thinking rationale. Explain that the old artifact remains a rollback cache and is not the selected default.

- [x] **Step 2: Preserve prior browser evidence**

Keep all original `qwen3:4b` acceptance facts, but label them as historical evidence for digest
`359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. State that direct component
proof for the instruct artifact does not close browser chat/RAG/citation/injection/deletion
revalidation.

- [x] **Step 3: Record the decision and completion evidence**

Document the thinking-only alias diagnosis, cost/UX tradeoff, live identity/readback, private record, tests, runtime mode, rollback boundary, and remaining browser validation.

### Task 5: Run the final gate

**Files:**
- No additional intended edits

- [x] **Step 1: Run the complete source gate**

Run `make check` and require Ruff, the complete pytest suite, and strict privacy validation to pass.

- [x] **Step 2: Validate configuration and whitespace**

Run `make config` and `git diff --check`. Confirm no handoff file was modified and no commit was created.

- [x] **Step 3: Report exact boundary**

Report online runtime mode, service health, new/old model identities, private-row readiness, direct no-reasoning result, source-gate counts, and pending browser/RAG revalidation.
