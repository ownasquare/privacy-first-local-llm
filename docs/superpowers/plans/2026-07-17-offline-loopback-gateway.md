# Offline Loopback Gateway Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore loopback access to cached offline Open WebUI and Ollama without giving either
application container an egress-capable network.

**Architecture:** The offline Compose override removes the application ports and adds a small
Python standard-library TCP relay built from the already-cached Open WebUI image. The relay is the
only dual-homed service: it joins the internal model network and a host-ingress bridge whose IP
masquerading is disabled, and it can forward only the two source-pinned upstreams.

**Tech Stack:** Docker Compose, Python 3 standard library, pytest, PyYAML, GNU Make

---

### Task 1: Lock the topology contract in tests

**Files:**

- Modify: `tests/contract/test_compose_contract.py`
- Create: `tests/unit/test_offline_gateway.py`

- [x] **Step 1: Add a failing Compose contract test**

Assert that offline application ports are reset, the relay publishes only loopback WebUI/Ollama
ports, the relay uses the Open WebUI image with pulls disabled, only the relay joins
`loopback-ingress`, and that bridge has `com.docker.network.bridge.enable_ip_masquerade: "false"`.

- [x] **Step 2: Add a failing fixed-destination unit test**

Import the relay definitions and assert that the only routes are `open-webui:8080` and
`ollama:11434`, and that listener health checks connect only to the corresponding local ports.

- [x] **Step 3: Run the focused tests and observe failure**

Run: `uv run pytest -q tests/contract/test_compose_contract.py tests/unit/test_offline_gateway.py`

Expected: failure because the gateway module and Compose service do not exist yet.

### Task 2: Implement the fixed-destination relay and offline topology

**Files:**

- Create: `src/local_llm_ops/offline_gateway.py`
- Modify: `compose.offline.yaml`

- [x] **Step 1: Implement the relay**

Define immutable route objects in source, start two asyncio TCP listeners, copy bytes in both
directions without logging request or response data, expose only a fixed `--check` mode, and reject
all other arguments.

- [x] **Step 2: Wire the offline-only gateway**

Reset ports on `open-webui` and `ollama`, run the relay from the pinned Open WebUI image with
`pull_policy: never`, hard-code host publication to `127.0.0.1`, apply a 64-process limit, and
dual-home only the relay. Set the host-ingress bridge's masquerade option to false while treating
live egress denial, rather than absence of a route, as the runtime proof.

- [x] **Step 3: Run focused tests**

Run: `uv run pytest -q tests/contract/test_compose_contract.py tests/unit/test_offline_gateway.py`

Expected: all focused tests pass.

### Task 3: Integrate operator verification and cleanup

**Files:**

- Modify: `Makefile`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Add bounded app and gateway egress probes**

Add `verify-offline-egress` to require failed direct-IP HTTP probes from both `open-webui` and the
gateway, and make `verify-offline` run that check before its cached component verifier.

- [x] **Step 2: Include the offline override in cleanup**

Make the normal `down` target resolve the offline override and remove orphans so the gateway and
its project network cannot survive cleanup.

- [x] **Step 3: Validate Compose and runtime behavior**

Run the resolved offline Compose check, `make up-offline`, host loopback health checks,
`make verify-offline-egress`, `make verify-offline`, and `make down`. Confirm both the application
and relay egress probes fail closed and project gateway resources are removed.

### Task 4: Record the proof boundary

**Files:**

- Create: `docs/local-llm/2026-07-17-offline-loopback-gateway.md`

- [x] **Step 1: Document topology, threat boundary, and validation**

Record that fixed upstreams and disabled bridge masquerading preserve loopback access while the
application services remain on internal networks. Separate source/Compose proof from live Colima
runtime and egress-denial proof.

- [x] **Step 2: Run source gates**

Run: `uv run ruff check src tests && uv run ruff format --check src tests && uv run pytest -q`

Expected: lint, format, and all tests pass.
