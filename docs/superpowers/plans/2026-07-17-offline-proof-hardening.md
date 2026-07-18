# Offline Proof Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make cached offline verification prove working fixed relay upstreams and a verifier image
built from the current verifier sources.

**Architecture:** Gateway health performs bounded JSON HTTP requests through each local relay
listener and validates only HTTP status plus a required field type. A deterministic SHA-256 over
the verifier Dockerfile, locked requirements, and runtime verifier source becomes both the image
tag and an embedded image label; offline verification refuses a missing or mismatched identity.

**Tech Stack:** Python 3 standard library, Docker Compose, Docker image labels, GNU Make, pytest

---

### Task 1: Replace listener-only health with upstream-aware health

**Files:**

- Modify: `src/local_llm_ops/offline_gateway.py`
- Modify: `tests/unit/test_offline_gateway.py`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Write failing upstream-health tests**

Add fake HTTP connections that assert the gateway requests `/health` through relay port `8080`
and `/api/version` through relay port `11434`. Require HTTP 200 plus `status: bool` and
`version: str`, and assert a non-200 response, wrong JSON shape, or oversized body returns false
without writing the body to stdout or stderr.

- [x] **Step 2: Run the focused test and observe failure**

Run: `uv run pytest -q tests/unit/test_offline_gateway.py`

Expected: failure because route health paths and `upstreams_healthy` do not exist.

- [x] **Step 3: Implement bounded status/shape validation**

Extend each immutable route with its health path, required JSON key, and required value type. Use
`http.client.HTTPConnection` against `127.0.0.1:<relay-port>`, read at most 16 KiB plus one byte,
parse JSON in memory, and return only a boolean. Make `--check` call this function and preserve the
fixed-destination command-line contract.

- [ ] **Step 4: Run gateway tests and live health**

Run: `uv run pytest -q tests/unit/test_offline_gateway.py tests/contract/test_compose_contract.py`

Expected: tests pass. Recreate the offline gateway and require its container health plus host
Ollama/Open WebUI health to pass.

### Task 2: Bind cached verifier identity to current inputs

**Files:**

- Create: `src/local_llm_ops/verifier_identity.py`
- Create: `bin/verifier-source-sha256`
- Create: `tests/unit/test_verifier_identity.py`
- Modify: `tests/runtime/Dockerfile`
- Modify: `compose.yaml`
- Modify: `compose.host-ollama.yaml`
- Modify: `Makefile`
- Modify: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Write failing deterministic-identity tests**

Create three temporary verifier inputs, assert repeated hashes match, mutate each input and assert
the hash changes, and assert a missing input raises a redaction-safe identity error.

- [x] **Step 2: Implement framed SHA-256 hashing**

Hash each explicit relative path and its raw bytes with length framing. Print only the resulting
64-character lowercase hexadecimal digest from the standalone helper; never read `.env`, runtime
artifacts, prompt data, or response data.

- [x] **Step 3: Bind build tag and label**

Make normal `verify` and `verify-host` compute the current hash, build
`privacy-first-local-llm-verifier:source-<hash>`, and pass the same value as a Docker build
argument recorded in `io.local-llm.verifier-source-sha256`.

- [x] **Step 4: Fail cached offline verification closed**

Before starting the verifier, compute the current hash, require the deterministic image tag to
exist, inspect only the named label, and require exact equality. Continue using `--no-build` and
`--pull never`; emit only a redacted remediation message on failure.

- [ ] **Step 5: Run source and runtime proof**

Run the focused identity/contract tests, `make check`, build the current deterministic verifier
image, and run `make verify-offline`. Expected: the source-current image passes; a deliberately
wrong expected identity is rejected before container execution.

### Task 3: Document the honest boundary

**Files:**

- Modify: `docs/local-llm/2026-07-17-offline-loopback-gateway.md`

- [x] **Step 1: Record the stronger proof and limitation**

Document upstream HTTP status/shape checks, bounded body handling, deterministic verifier inputs,
tag/label validation, and the distinction between accidental stale-cache prevention and
cryptographic anti-tamper against a privileged local Docker administrator.
