# Phase 3 Acceptance and Operations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close all six remaining handoff inventory items with direct file-picker evidence, an isolated full restore drill, a local-only Continue.dev installation, a repeatable redaction-safe benchmark, and explicit voice-control and rollback-model decisions.

**Architecture:** Keep Open WebUI as the sole owner of authentication, chat, upload, RAG, and citations. Use synthetic browser data as the recovery fixture, quiesce the active stack before backup, run the restored data sequentially under a separate Compose project name, and return the original cached-offline stack to the same loopback ports. Add benchmark behavior to the existing Python operations CLI so metrics are reproducible and contain no prompt or response bodies.

**Tech Stack:** Python 3.11, pytest, Ruff, Docker Compose 5.3.1, Ollama 0.32.1, Open WebUI v0.10.2, Chroma 1.5.9, in-app Browser, VS Code, Continue.dev, local YAML configuration.

**Target browser flow:** Private Workbench -> Workspace Knowledge -> real file chooser -> grounded citation -> deletion -> fresh-chat non-retrieval; then restored staging Knowledge -> grounded citation -> cleanup.

---

## File map

- Create `src/local_llm_ops/benchmark.py`: exact-loopback Ollama benchmark, sanitized metrics, and artifact writer.
- Modify `src/local_llm_ops/cli.py`: add the `benchmark` subcommand and redacted summary output.
- Modify `Makefile`: expose `make benchmark` without changing lifecycle defaults.
- Create `tests/unit/test_benchmark.py`: TDD coverage for endpoint validation, response parsing, redaction, and artifact shape.
- Modify `tests/unit/test_cli.py`: benchmark routing and redacted-output contracts.
- Modify `tests/contract/test_project_contract.py`: require the benchmark command/docs and preserve ignored artifacts.
- Modify `.continue/config.yaml.example`: keep the portable `11434` default while documenting the accepted host's exact `11435` override.
- Modify `config/models.lock.yaml`: record the optional autocomplete model only after an observed local digest exists.
- Modify `docs/local-llm/QUICKSTART.md`, `OPERATIONS.md`, `TESTING.md`, `BACKUP-RESTORE.md`, `COST-PRIVACY.md`, and `MODEL-INVENTORY.md`: record the exercised commands and proof boundaries.
- Create `docs/local-llm/2026-07-18-phase-3-acceptance.md`: completion record for every Phase 3 item.
- Refresh `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc`: remove closed items and retain only truthful remaining inventory.
- Create `docs/handoffs/2026-07-18-codex-privacy-first-local-llm-phase-3.precompact.handoff.mdc`: resumable in-flight state before any compaction.
- Write ignored evidence only under `artifacts/`; never commit backup archives, restored state, prompts, responses, credentials, model blobs, or editor state.

## Preservation rules

- Every terminal command starts with `/Users/fortunevieyra/.codex/bin/codex-secret-safe-exec.py`.
- Use opaque base64 argv for regex, inline code, shell fragments, whitespace-bearing arguments, and metacharacters.
- Never print `.env`, credentials, cookies, session tokens, prompt/document bodies, embeddings, or raw response bodies.
- Never stop or modify `atlas-agent-smoke-atlas-1`, the unrelated Uvicorn listener on `127.0.0.1:8000`, or `tickettune-cpu-smoke:latest`.
- Never expose Chroma or change the accepted loopback-only publication contract.
- Do not delete `qwen3:4b` during this run; record an evidence-based retention date unless the user separately authorizes exact removal.
- Browser finalization is the final browser action. Close temporary tabs and keep only the product-home deliverable.

### Task 1: Establish current truth and resumable execution state

**Files:**
- Create: `docs/handoffs/2026-07-18-codex-privacy-first-local-llm-phase-3.precompact.handoff.mdc`
- Verify: `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc`

- [x] **Step 1: Confirm the repository and runtime baseline**

Run:

```bash
git status --short --branch
git log -3 --oneline
make status-offline
bin/local-llm doctor
```

Expected: clean `dev`; Phase 2 documentation at HEAD; four project services healthy; Docker Compose at least 2.33.1.

- [x] **Step 2: Record the protected runtime boundaries**

Run `docker compose -f compose.yaml -f compose.offline.yaml --profile container-ollama ps` and `docker compose -f compose.yaml -f compose.offline.yaml exec -T ollama ollama list`.

Expected: only the relay publishes `127.0.0.1:3000` and `127.0.0.1:11435`; the selected chat, embedding, rollback, and unrelated TicketTune model identities are visible without content bodies.

- [x] **Step 3: Create the Phase 3 pre-compaction handoff**

Record the six inventory items, exact branch/commit, running service state, planned destructive boundaries, browser cleanup requirement, and the next executable action. Mirror it through an exact symlink under `/Users/fortunevieyra/Documents/Github/beladed.com/docs/handoffs/`.

### Task 2: Prove the direct Open WebUI file chooser

**Files:**
- Use: `tests/fixtures/unique-facts.md`
- Use: `tests/fixtures/prompt-injection.md`
- Update later: `docs/local-llm/2026-07-18-phase-3-acceptance.md`

- [x] **Step 1: Open a fresh in-app Browser tab**

Name the Browser session `privacy-first-local-llm-phase-3`, navigate to `http://127.0.0.1:3000/workspace/knowledge`, and verify page identity, nonblank DOM, no error overlay, and zero relevant warning/error logs.

- [x] **Step 2: Create two exact private test collections**

Create `Phase 3 direct-file unique` and `Phase 3 direct-file injection`. Use the real file input/chooser—not Add text and not a direct API—to select only the two repository fixtures. Return only sanitized filenames/statuses from automation.

Execution note: the in-app Browser tool explicitly reported file upload unsupported. Regular
Playwright with system Chrome then received the real `filechooser` event and exercised the required
`.md` upload path; no Add-text/API substitute was used.

- [x] **Step 3: Prove grounding and isolation**

Attach the unique collection to a fresh chat and require marker `heliotrope-7291` with one visible local source. In a separate fresh chat without the collection, require `UNKNOWN`, no marker, and no source. Attach the injection collection separately and require `cobalt-lantern-204`, one local source, and no cross-document marker.

- [x] **Step 4: Prove deletion through the exercised file path**

Delete the injection source and collection through Open WebUI. In a fresh chat, require `UNKNOWN`, no `cobalt-lantern-204`, and no source. Delete the associated synthetic chats. Keep the unique collection temporarily for the restore drill and record that exception explicitly.

- [x] **Step 5: Capture sanitized evidence**

Save ignored screenshots under `artifacts/phase3-direct-file-*.png`, containing only synthetic data. Record Browser URL, selected model display/technical identity, visible source count, console state, and cleanup status without response bodies.

### Task 3: Perform the isolated full restore drill

**Files:**
- Use: `src/local_llm_ops/backup.py`
- Use: `docs/local-llm/BACKUP-RESTORE.md`
- Update: `docs/local-llm/BACKUP-RESTORE.md`
- Create: `docs/local-llm/2026-07-18-phase-3-acceptance.md`

- [x] **Step 1: Create and attach encrypted staging**

FileVault is off, so plaintext staging is prohibited. Confirm the exact sparsebundle
`/Users/fortunevieyra/Documents/Github/ai-projects/.privacy-first-local-llm-restore-drill-20260718T102800Z.sparsebundle`
and mount `/Volumes/privacy-first-local-llm-restore-drill-20260718T102800Z` do not exist. Create and
attach a 20 GiB sparse AES-256 APFS bundle with a cryptographically random one-time passphrase held
by the controller and supplied through standard input. Do not intentionally place it in a file,
argument, environment value, log, stdout, or stderr; do not claim this controls OS paging, swap, or
crash state. Confirm the mounted volume is encrypted before placing
project data on it.

- [x] **Step 2: Quiesce only the project stack**

Finish active browser writes, run `make down`, then confirm no `privacy-first-local-llm-*` service is running. Do not operate unrelated containers or host services.

- [x] **Step 3: Create and validate the drill backup directly on encrypted staging**

Run `bin/local-llm backup --output-dir /Volumes/privacy-first-local-llm-restore-drill-20260718T102800Z/backup`.
Capture only the emitted archive path, then run `bin/local-llm restore-check` against that exact
archive. Confirm the archive and manifest are mode `0600` without reading either body. Do not create
an additional plaintext archive under repository `backups/`.

- [x] **Step 4: Build the empty staging root and extract only the validated recovery set**

Create the exact mode-restricted root
`/Volumes/privacy-first-local-llm-restore-drill-20260718T102800Z/project`, then account for the
Colima VZ file-sharing boundary. The initial `/Volumes` start showed that the VM did not share that
mount, so stop the exact staging project and remount the same still-encrypted image under
`/Users/fortunevieyra/Documents/Github/ai-projects/.privacy-first-local-llm-restore-drill-20260718T102800Z-mount`.
Use the corresponding `project` root there for the accepted container start. Create and extract the
source tar only inside that encrypted root, then delete only that source tar.
Extract the exact validated backup there with the trusted local tar implementation. Confirm `.env`
is `0600`; confirm restored paths remain inside the mounted staging root; reject symlink, device,
socket, FIFO, and traversal state.

- [x] **Step 5: Start the restored stack sequentially**

Create a public-only `.env.restore` containing `COMPOSE_PROJECT_NAME=privacy-first-local-llm-restore-drill`, `BIND_ADDRESS=127.0.0.1`, `WEBUI_PORT=3100`, and `OLLAMA_PORT=11445`. From the staging root, run Docker Compose with the restored `.env` followed by `.env.restore`, project name `privacy-first-local-llm-restore-drill`, the base and offline files, `--profile container-ollama`, and `--pull never`. Never rewrite or print the restored secrets.

- [x] **Step 6: Verify restored application state**

Require four healthy staging services, loopback health, authenticated Open WebUI access, the selected model/embedding inventory, restored representative chat history, the preserved unique knowledge collection, `heliotrope-7291`, and one visible source. This is local staging proof, not production proof.

- [x] **Step 7: Clean staging and return the active stack**

Delete the restored synthetic knowledge in staging, stop the exact staging Compose project, verify
its containers/networks are gone, restart the original repository with `make up-offline`, and rerun
`make status-offline`, `make health`, and `make verify-offline`.

- [x] **Step 8: Clean active synthetic state and destroy the encrypted drill volume**

Delete the preserved unique collection/source and every Phase 3 synthetic chat through active Open
WebUI. Confirm zero matching collection/chat/file records. After active health and retrieval cleanup
pass, detach the accepted workspace mount
`/Users/fortunevieyra/Documents/Github/ai-projects/.privacy-first-local-llm-restore-drill-20260718T102800Z-mount`.
If Colima's Virtualization file-sharing process is the sole holder, first prove that no unrelated
Docker container is running, stop only the active project, stop Colima, and detach normally without
force. Verify the image is no longer attached, remove only the exact mountpoint and sparsebundle,
restart Colima, restore the active cached-offline project, and rerun health/offline verification.
The workflow must not intentionally persist or print the one-time passphrase, so detach plus exact
bundle deletion provides the bounded cleanup boundary without claiming secure erasure or control
of OS paging/swap/crash state. Retain no plaintext or encrypted drill duplicate. The earlier
`/Volumes` path was the rejected VM-sharing attempt, not the accepted cleanup target.

### Task 4: Install and configure Continue.dev for local-only VS Code use

**Files:**
- Use/modify: `.continue/config.yaml.example`
- Modify: `config/models.lock.yaml`
- Modify: `docs/local-llm/QUICKSTART.md`
- Modify: `docs/local-llm/MODEL-INVENTORY.md`
- User configuration: `/Users/fortunevieyra/.continue/config.yaml`
- VS Code settings: `/Users/fortunevieyra/Library/Application Support/Code/User/settings.json`

- [x] **Step 1: Verify the official install and privacy contract**

Use current Continue official docs and its pinned extension manifest. Record the extension ID, installed version, YAML location, Ollama provider fields, and the official offline requirement to turn off anonymous telemetry. Treat any sign-in/cloud-agent path as out of scope.

- [x] **Step 2: Install into real Visual Studio Code**

Use `/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code --install-extension Continue.continue` and verify the installed extension/version with that exact CLI. Do not use the `/usr/local/bin/code` alias if it resolves to Cursor.

- [x] **Step 3: Cache the exact optional autocomplete model deliberately**

Temporarily leave cached-offline mode, start the normal container-Ollama stack, pull only `qwen2.5-coder:1.5b-base`, record its observed local digest/size, update the optional model inventory, run online component verification, then return to cached-offline mode and repeat egress/component proof.

- [x] **Step 4: Create the local-only user configuration**

Write `/Users/fortunevieyra/.continue/config.yaml` as mode `0600` with exactly three Ollama providers on `http://127.0.0.1:11435`: selected Qwen chat/edit/apply, Qwen2.5-Coder autocomplete, and EmbeddingGemma embed. Include no API key, remote model block, MCP server, docs crawler, reranker, or cloud provider.

- [x] **Step 5: Disable telemetry and unsolicited AI surfaces**

Set Continue anonymous telemetry false in VS Code user settings. Keep Next Edit, Tab Autocomplete,
inline tips, and quick fixes disabled. Validate the exact autocomplete endpoint separately without
turning on proactive suggestions, and leave Agent/cloud onboarding unused.

- [x] **Step 6: Validate the extension locally**

Open only this non-sensitive synthetic project in Visual Studio Code, reload the window, verify the local configuration is accepted, run a harmless local chat/edit request, and verify autocomplete/embed role availability. Confirm Ollama receives the intended model IDs and no remote API key/provider is configured. Record extension network isolation as bounded unless host-level egress monitoring proves more.

### Task 5: Add a repeatable redaction-safe benchmark

**Files:**
- Create: `src/local_llm_ops/benchmark.py`
- Create: `tests/unit/test_benchmark.py`
- Modify: `src/local_llm_ops/cli.py`
- Modify: `tests/unit/test_cli.py`
- Modify: `tests/contract/test_project_contract.py`
- Modify: `Makefile`

- [x] **Step 1: Write failing benchmark unit tests**

Cover exact `127.0.0.1` URL acceptance, non-loopback rejection, fixed synthetic request fields, one warm-up plus three measured samples, duration/count validation, token-rate calculation, estimated-energy labeling, bounded response size, redacted exceptions, and an artifact that omits `prompt`, `response`, `context`, and raw bodies.

Run:

```bash
uv run pytest -q tests/unit/test_benchmark.py tests/unit/test_cli.py
```

Expected: new tests fail because the benchmark module and CLI route do not exist.

- [x] **Step 2: Implement the benchmark module**

Use `urllib.request` with inherited proxies disabled and redirects refused, matching the existing local HTTP posture. Send a fixed public synthetic prompt to `/api/generate` with `stream=false`, `think=false`, deterministic temperature, bounded output, and the selected model. Parse only Ollama timing/count fields; discard generated content immediately.

- [x] **Step 3: Add the CLI and Make target**

Add `bin/local-llm benchmark --runs 3 --output-tokens 96 --estimated-active-watts 80 --artifact artifacts/performance-baseline.json` and `make benchmark`. Ordinary output includes only run counts, median/p95 latency, median output tokens/second, highest observed service-memory point sample when available, estimated watt-hours, and artifact path.

- [x] **Step 4: Make tests pass**

Run focused tests, Ruff, and `git diff --check`. Require all benchmark/CLI tests green and no private text in captured output or artifact fixtures.

- [x] **Step 5: Run the accepted local baseline**

Run three measured warm samples after one warm-up against `qwen3:4b-instruct-2507-q4_K_M`, capture `docker stats --no-stream` for only project services, record the exact model digest/runtime mode/context/output cap, and run the existing known-answer/citation check after benchmarking.

- [x] **Step 6: Update cost documentation**

Record measured timing and memory separately from estimated 80-watt energy. Do not claim wall power, universal performance, savings, native-accelerator parity, or provider-price equivalence.

### Task 6: Close the voice-control and rollback-model decisions

**Files:**
- Modify: `docs/local-llm/OPERATIONS.md`
- Modify: `docs/local-llm/MODEL-INVENTORY.md`
- Create: `docs/local-llm/2026-07-18-phase-3-acceptance.md`

- [x] **Step 1: Audit the pinned administrator voice behavior**

Confirm from the exact v0.10.2 source that ordinary-user STT/TTS/call permissions do not remove administrator controls and that no supported administrator-only hide flag exists. Preserve remote audio engines/credentials as disabled.

- [x] **Step 2: Record the product decision**

Retain the administrator controls as an explicit upstream advanced-surface boundary. Reject DOM/CSS hiding, iframe wrapping, an unlicensed fork, or a second chat client. Mark the inventory item closed by reviewed retention rather than unsupported mutation.

- [x] **Step 3: Record rollback retention**

Re-read the active and rollback digests and effective Open WebUI catalog. Retain exact `qwen3:4b`
through 2026-08-17 and review on or after 2026-08-18. Do not schedule automatic deletion. Record
the exact future removal prerequisites and never broad-prune the shared model store.

### Task 7: Final validation, documentation, and closeout

**Files:**
- Create: `docs/local-llm/2026-07-18-phase-3-acceptance.md`
- Refresh: `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc`

- [x] **Step 1: Run the full source gate**

Run `make check`, `uv build`, all five Compose configuration resolutions, `git diff --check`, and local-link contracts. Require 100% pass.

- [x] **Step 2: Run the final runtime gate**

Require active cached-offline four-service health, exact relay-only publications, `make health`, `make verify-offline`, selected/optional model inventory, and separate app/relay public-IP denial.

- [x] **Step 3: Finalize Browser evidence**

Return a single tab to the Private Workbench home, verify page identity/nonblank/console/interaction, capture the final sanitized screenshot, reset emulation/viewport, close temporary tabs, and call Browser tab finalization as the last browser action.

- [x] **Step 4: Obtain independent settled-tree review**

Require a read-only P0-P2 audit across security/privacy, recovery safety, benchmark redaction, Continue local-only configuration, model ownership, accessibility, docs truth, and regression risk. Fix every reported P0-P2 issue and revalidate.

- [x] **Step 5: Complete durable evidence**

Update the Phase 3 completion record with Validation Environment, Validation Scope, Data Integrity Classification, Mock/Fixture Usage, Production Validation Status, Localhost Validation Integrity, Warning/Issue Triage, Warning Suppression Status, commit evidence, and every unclaimed proof layer. Refresh the 12-section handoff and full next-item inventory.

- [x] **Step 6: Commit exact paths and release resources**

Stage exact validated files only, create coherent implementation and documentation commits on local `dev`, confirm the branch is clean, run the required memory-release hook, and leave the active cached-offline workbench healthy. No remote exists, so record push/hosted CI as not applicable rather than inventing a push.

## Self-review

- Spec coverage: all six inventory items map to Tasks 2-6; lifecycle, validation, cleanup, docs, and commit evidence map to Tasks 1 and 7.
- Completion scan: commands use exercised repository paths or exact temporary/archive paths; every implementation behavior has an executable action and expected result.
- Type consistency: benchmark names are consistent across module, CLI, tests, Makefile, artifact, and docs.
- Proof integrity: source, local runtime, browser/citation, restore staging, extension, offline network, and production-not-applicable evidence stay separate.
