# Open WebUI Model Provisioning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Automatically create the private, administrator-owned Open WebUI workspace record required to chat with the configured local Ollama model while keeping admin access-control bypass disabled.

**Architecture:** Add a dependency-free, loopback-only Open WebUI API client that signs in with the private `.env` administrator credentials, checks only the configured `CHAT_MODEL`, and creates an active same-ID private model record when it is missing. Expose it through the existing redaction-safe CLI and invoke it after every successful Compose startup.

**Tech Stack:** Python 3.11 standard library, Open WebUI v0.10.2 REST API, GNU Make, pytest.

---

### Task 1: Define the provisioning behavior with focused tests

**Files:**
- Create: `tests/unit/test_webui.py`
- Modify: `tests/unit/test_cli.py`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Test creation of an active private same-ID record**

Add a fake HTTP transport that captures requests and prove the client sends the sign-in request, performs an exact model lookup, and posts this minimal model record:

```python
{
    "id": "qwen3:4b",
    "base_model_id": None,
    "name": "qwen3:4b",
    "meta": {
        "managed_by": "privacy-first-local-llm",
        "capabilities": {
            "file_upload": True,
            "file_context": True,
            "citations": True,
            "status_updates": True,
            "vision": False,
            "web_search": False,
            "image_generation": False,
            "code_interpreter": False,
            "terminal": False,
            "builtin_tools": False,
            "usage": False,
        },
    },
    "params": {"think": False, "max_tokens": 512},
    "access_grants": [],
    "is_active": True,
}
```

- [x] **Step 2: Test idempotence and fail-closed behavior**

Prove an existing compliant active record triggers no mutation, an owned native record missing the managed defaults is updated without losing other parameters, metadata, or unrelated capability keys, a non-loopback URL is rejected before credentials are sent, a non-admin session is rejected, and HTTP response bodies or credentials never appear in raised errors.

- [x] **Step 3: Test CLI and startup integration contracts**

Prove the CLI reads only `CHAT_MODEL`, emits only status counts, and every supported `make up*` target runs `bin/local-llm provision-models` after Compose reports healthy.

- [x] **Step 4: Run the focused tests and confirm they fail before implementation**

Run:

```bash
uv run pytest -q tests/unit/test_webui.py tests/unit/test_cli.py tests/contract/test_compose_contract.py
```

Expected: failures identify the missing API client, CLI command, and startup calls.

### Task 2: Implement the loopback-only Open WebUI client

**Files:**
- Create: `src/local_llm_ops/webui.py`

- [x] **Step 1: Add bounded, sanitized JSON request handling**

Use `urllib.request`, cap accepted JSON responses at 1 MiB, require HTTP loopback URLs, and convert transport, HTTP, and schema failures into fixed messages that never include headers, request data, response bodies, or exception reasons.

- [x] **Step 2: Add sign-in and model lookup**

Read only the sign-in `token`, account ID, and `role`, require `role == "admin"`, then query `/api/v1/models/model?id=...` for the exact configured ID and retain only fields required to verify ownership, privacy, active state, and managed parameters.

- [x] **Step 3: Add idempotent model creation**

Post the private active record to `/api/v1/models/create` when absent, with `think: false` so Qwen3 returns visible content, `max_tokens: 512` as the bounded default, and an explicit privacy/RAG capability profile that enables local file context/citations while disabling built-in tools, remote, execution, and usage features. Reconcile an owned managed native-model record through `/api/v1/models/model/update` when these defaults are missing, preserve unrelated capability keys, remove obsolete project-managed compatibility overrides, validate only the required response fields, and recover a concurrent create race by repeating the exact lookup.

### Task 3: Wire the CLI and automatic startup path

**Files:**
- Modify: `src/local_llm_ops/cli.py`
- Modify: `Makefile`

- [x] **Step 1: Add `provision-models`**

Load `WEBUI_ADMIN_EMAIL`, `WEBUI_ADMIN_PASSWORD`, `BIND_ADDRESS`, `WEBUI_PORT`, and `CHAT_MODEL` from the existing deterministic dotenv loader. Report only created/updated/existing counts.

- [x] **Step 2: Invoke provisioning after healthy startup**

Append `$(CLI) provision-models` after the successful Compose `up -d --wait` line in `up`, `up-host`, `up-offline`, `up-nvidia`, and `up-amd`.

- [x] **Step 3: Run focused tests**

Run:

```bash
uv run pytest -q tests/unit/test_webui.py tests/unit/test_cli.py tests/contract/test_compose_contract.py
```

Expected: all focused tests pass.

### Task 4: Document and validate the completed local change

**Files:**
- Modify: `docs/local-llm/QUICKSTART.md`
- Modify: `docs/local-llm/OPERATIONS.md`
- Create: `docs/local-llm/2026-07-17-webui-model-provisioning.md`

- [x] **Step 1: Document startup behavior and failure recovery**

Explain that startup performs a local authenticated provisioning call, keeps `BYPASS_ADMIN_ACCESS_CONTROL=False`, creates only `CHAT_MODEL`, never exposes credentials, and fails clearly if the `.env` admin password is stale or the configured record is inactive.

- [x] **Step 2: Run the full source gate**

Run:

```bash
make check
```

Expected: lint, formatting, unit/contract tests, and strict privacy audit all pass.

- [x] **Step 3: Exercise the live idempotent path**

Run `bin/local-llm provision-models` twice against the healthy loopback WebUI and confirm the first invocation creates or reconciles at most one record while the second reports the record already present, without logging credentials, tokens, or raw responses.
