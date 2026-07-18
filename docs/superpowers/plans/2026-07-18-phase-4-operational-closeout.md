# Phase 4 Operational Closeout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete every actionable Phase 3 follow-up by provisioning a least-privilege daily user, proving bounded Continue host traffic, retaining and restoring an encrypted external backup, scheduling the date-gated rollback review, and recording the physical wall-meter blocker without overstating evidence.

**Architecture:** Extend the existing redaction-safe operator CLI for idempotent standard-user provisioning and metadata-only Continue egress observation. Keep the retained backup inside an AES-256 APFS sparse bundle on a physical `<external-volume>`, with the random passphrase held only in the login Keychain and process memory; restore into an isolated encrypted staging project before retaining the generation. Use a one-shot read-only automation for the August rollback review and keep wall-power claims blocked until calibrated hardware exists.

**Tech Stack:** Python 3.12, pytest, urllib, macOS `nettop`, macOS Keychain, `hdiutil`, Docker Compose/Colima, Ollama, Open WebUI 0.10.2, Chroma 1.5.9, Visual Studio Code 1.129.1, Continue 1.2.22, in-app Browser/Playwright.

---

## File map

- Modify `.env.example`: declare the standard daily-user identity and generated password marker.
- Modify `src/local_llm_ops/setup.py`: add an atomic, symlink-safe one-time standard-user credential backfill for existing private `.env` files.
- Modify `src/local_llm_ops/webui.py`: add idempotent standard-user creation, role readback, sign-in, and effective permission validation over exact loopback HTTP.
- Create `src/local_llm_ops/continue_egress.py`: run and sanitize bounded `nettop` metadata without persisting raw rows.
- Modify `src/local_llm_ops/cli.py` and `Makefile`: expose `provision-user` and `observe-continue-egress` operator commands.
- Modify `tests/unit/test_setup.py`, `tests/unit/test_webui.py`, `tests/unit/test_cli.py`: TDD for secret generation, account idempotency, permission rejection, redaction, and command routing.
- Create `tests/unit/test_continue_egress.py`: TDD for CSV parsing, endpoint classification, PID stability, artifact allowlisting, mode `0600`, and failure redaction.
- Modify `tests/contract/test_project_contract.py`: require the new surfaces and safe `.env.example` markers.
- Modify `docs/local-llm/{QUICKSTART,OPERATIONS,TESTING,BACKUP-RESTORE,COST-PRIVACY,MODEL-INVENTORY}.md`: document the exercised Phase 4 procedures and proof limits.
- Create `docs/local-llm/2026-07-18-phase-4-operational-closeout.md`: completion record with validation labels and exact evidence.
- Refresh `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc` and create the Phase 4 pre-compaction handoff.

### Task 1: Freeze baseline and continuation state

- [x] **Step 1: Confirm clean source/runtime ownership**

Run `git status --short --branch`, `make status-offline`, `make health`, exact model inventory, external-volume UUID/capacity/encryption readback, and exact target-path absence checks.

Expected: branch `dev` is clean; only four project containers run; only the relay publishes `3000`/`11435`; A500 UUID is `4F1170DD-01A4-4434-A678-CA9A6C6CAAEE`, writable, physical/external, unencrypted, and has more than 24 GiB free; every chosen recovery path is absent.

- [x] **Step 2: Create the Phase 4 pre-compaction handoff**

Create `docs/handoffs/2026-07-18-codex-privacy-first-local-llm-phase-4.precompact.handoff.mdc` with the required 12 sections, exact protected workloads, current commits, proof boundaries, and the wall-meter/key-custody blockers.

Expected: the package is sufficient to resume without replaying broad discovery.

### Task 2: Provision a standard daily-use account

- [ ] **Step 1: Write failing setup and WebUI tests**

Tests must require:

```python
def test_daily_user_config_is_generated_once_without_rewriting_existing_values(): ...
def test_daily_user_config_rejects_partial_keys_and_symlinks(): ...
def test_provision_standard_user_creates_exact_user_role_and_validates_permissions(): ...
def test_provision_standard_user_is_idempotent(): ...
def test_provision_standard_user_rejects_admin_pending_or_audio_enabled_readback(): ...
def test_user_provision_errors_never_include_email_password_token_or_response_body(): ...
```

Expected: focused tests fail because the daily-user surfaces do not exist.

- [ ] **Step 2: Implement private configuration backfill**

Add these public values to `.env.example` while retaining generated secrets in `.env` only:

```dotenv
WEBUI_STANDARD_USER_NAME=Daily Workspace
WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid
WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD
```

Add `ensure_standard_user_configuration(root: Path) -> SetupResult`. It must refuse symlinks/non-files, reject partial key sets, generate a URL-safe password with `secrets.token_urlsafe(24)`, preserve every existing byte/value, write atomically at mode `0600`, and return no secret.

- [ ] **Step 3: Implement idempotent account provisioning**

Add:

```python
@dataclass(frozen=True)
class UserProvisionResult:
    created: bool
    role: str
    call_enabled: bool
    stt_enabled: bool
    tts_enabled: bool

def provision_standard_user(
    *, base_url: str, admin_email: str, admin_password: str,
    user_name: str, user_email: str, user_password: str,
    timeout: float = 10.0, opener: _Opener = _local_urlopen,
) -> UserProvisionResult: ...
```

Use admin sign-in, `GET /api/v1/users/all`, conditional `POST /api/v1/auths/add` with role `user`, standard-user sign-in, and `GET /api/v1/users/permissions`. Require exact user role and `chat.call == chat.stt == chat.tts == False`. Never print or embed email, password, token, raw body, or user ID in errors/evidence.

- [ ] **Step 4: Add CLI/Make routing and make tests pass**

Add `bin/local-llm provision-user --timeout 10` and `make provision-user`. The CLI first calls `ensure_standard_user_configuration`, reloads private values, provisions, and prints only `created=<0|1> role=user call=off stt=off tts=off`.

Expected: focused setup/WebUI/CLI/contract tests pass, Ruff passes, and stdout/stderr redaction assertions pass.

- [ ] **Step 5: Provision and validate the live account**

Run `make provision-user`, query only role counts from SQLite, and sign in through the real Open WebUI browser UI using credentials loaded in-process from `.env` without displaying them. Confirm the standard-user session, effective false audio/call permissions, absence/inaccessibility of the bounded controls, local chat success, and separate administrator maintenance login. Create no real user content.

Expected: exactly one admin and one standard user exist; no password/token appears in output or artifacts.

### Task 3: Prove bounded Continue host egress

- [ ] **Step 1: Write failing metadata parser and artifact tests**

Tests must cover exact `nettop` CSV headers/rows, numeric IPv4/IPv6 loopback handling, relay classification for `127.0.0.1:11435`, other-loopback/non-loopback/unknown-interface buckets, positive-byte aggregation, PID start/end equality, empty/oversized/malformed input, and output allowlisting. Raw CSV, paths, prompts, responses, cookies, headers, environment, and user text must be absent.

- [ ] **Step 2: Implement the observation module and CLI**

Create a bounded command:

```text
bin/local-llm observe-continue-egress --samples 180 --artifact artifacts/continue-egress.json
```

It must discover only processes under `/Applications/Visual Studio Code.app/Contents/`, map sanitized roles, launch `/usr/bin/nettop -n -x -d -L 0 -s 1` with repeated exact `-p` PID filters, keep raw rows in memory only, stop normally on the requested sample/window bound, confirm stable PIDs, and atomically write a mode-`0600` allowlisted summary beneath repository `artifacts/`. Pass requires positive exact-relay bytes and zero positive non-loopback/unknown-interface bytes.

- [ ] **Step 3: Harden VS Code core privacy before observation**

Merge `"telemetry.telemetryLevel": "off"` and retain all existing Continue privacy settings in real VS Code user settings. Verify Continue remains exactly 1.2.22 and pinned, VS Code is 1.129.1, `.continue/config.yaml` is mode `0600`, all three providers use `127.0.0.1:11435`, and no cloud/API-key/MCP/docs/reranker configuration exists.

- [ ] **Step 4: Run the real bounded observation**

Close only automation-owned VS Code windows/processes, launch real VS Code on this synthetic repository, start the monitor, perform one fixed harmless Continue chat request, wait for visible completion, and allow a short tail. Record only sanitized aggregate metadata.

Expected: exact relay byte deltas are positive, non-loopback and unknown-interface positive deltas are zero, PID sets are stable, and UI completion has no visible error. If shared extension-host attribution remains ambiguous, label the result `pass_bounded_observation`, never whole-host isolation.

### Task 4: Retain and restore an encrypted external recovery generation

- [ ] **Step 1: Reconfirm destructive targets and Keychain custody**

Require the exact external-volume UUID, free space, current-user write access, absent sparsebundle/mountpoint/service entry, four project-only Docker containers, and no unrelated running Docker workload. Create one random recovery passphrase in controller memory, add it to login Keychain service `com.local-llm.private-workbench.recovery.20260718` through process stdin/native Keychain APIs, and never expose it through argv, environment, files, logs, stdout, or stderr.

Expected: Keychain readback succeeds in memory. Document custody as `host-Keychain-dependent`; do not claim total-host-loss recovery.

- [ ] **Step 2: Create and attach the encrypted external image**

Create exactly `<external-volume>/private-workbench-recovery/retained-local-llm-20260718.sparsebundle` as a 24 GiB sparse AES-256 APFS image without overwrite flags. Attach it at `<workspace>/.privacy-first-local-llm-retained-restore-mount`, mode `0700`, supplying the Keychain secret through stdin.

Expected: `hdiutil info -plist` reports `image-encrypted=true`; the mount is writable, current-user-owned, VM-shared, non-symlinked, and empty.

- [ ] **Step 3: Quiesce and create the retained generation directly on encrypted storage**

Stop only this Compose project, confirm no writers, then run `bin/local-llm backup --output-dir <encrypted-mount>/backup`. Validate the exact archive with `restore-check`, require archive/manifest mode `0600`, record only name/size/SHA-256/counts, and restart no active service until the staging source is ready.

- [ ] **Step 4: Extract only after validation into an empty encrypted staging root**

Create staging source from `git archive HEAD`, extract the validated recovery set into its empty root, compare every regular-file hash to the manifest, reject symlink/hardlink/device/socket/FIFO/escape paths, require `.env` mode `0600`, and write a public-only staging override for project `privacy-first-local-llm-retained-restore` and ports `3100`/`11445`.

- [ ] **Step 5: Run full isolated restore acceptance**

Start base plus offline Compose with `--pull never`; require four healthy staging services. Validate restored admin and standard-user sign-in, account-role counts, history/config, exact model inventory, restored knowledge/citation behavior, fresh synthetic inference, false standard-user audio/call permissions, and zero stable-route console errors.

- [ ] **Step 6: Clean staging but retain the recovery point**

Delete only staging synthetic chats/files/collections, stop/remove the staging project, remove the extracted staging root and public override, and retain only the validated archive/manifest inside the encrypted image. Detach normally, never force. If Colima holds the mount, first prove no unrelated containers, stop active project and Colima, detach, restart Colima, and recover active cached-offline service.

Expected: external sparsebundle remains; mount/staging paths are absent; active four-service health and `make verify-offline` pass; retained archive/manifest remain mode `0600` when later attached.

### Task 5: Preserve the rollback model and schedule its decision

- [x] **Step 1: Reconfirm the date gate and preserve exact ownership**

Record that 2026-07-18 is before `review_on_or_after: 2026-08-18`, free space remains ample, and `qwen3:4b` is cached/inactive. Do not delete it or touch any foreign model.

- [x] **Step 2: Create a one-shot read-only Codex automation**

Schedule a local `ai-projects` automation for 2026-08-18. Its prompt must read the durable handoff/model inventory, verify date/free space/exact tags/digests/effective catalog, run no delete command, and report a retain/remove recommendation that requires separate user authorization.

Expected: automation readback confirms the exact scheduled date, project, active status, and non-destructive prompt.

### Task 6: Close the wall-power item truthfully

- [ ] **Step 1: Record the hardware inventory**

Document: no UPS telemetry, no identified calibrated USB/network power meter, a 140 W adapter nameplate that is not a measurement, and `powermetrics` as non-wall telemetry requiring elevation for the intended path.

- [ ] **Step 2: Keep the publication gate closed**

Preserve the benchmark's `estimated_not_measured` and `power_measurement.status = not_run`. Add the exact future protocol: calibrated plug-in meter, fixed hardware/model/context/concurrency/workload, idle and repeated active windows, incremental wall power separated from total draw, dated instrument/method, and no price/savings claim until complete.

Expected: this item is explicitly `blocked_external_hardware`, not falsely marked measured or silently skipped.

### Task 7: Final validation, documentation, commits, and handoff

- [ ] **Step 1: Run the full source gate**

Run `make check`, `uv build`, every supported Compose `config --quiet`, focused standard-user/egress tests, `git diff --check`, and local-link contracts.

- [ ] **Step 2: Run final runtime and browser gates**

Require active cached-offline four-service health, relay-only publication, `make verify-offline`, admin/standard-user readback, retained external image readback, Continue observation artifact validation, and final Private Workbench standard-user UI proof. Browser tab finalization must be the last browser action.

- [ ] **Step 3: Obtain independent P0-P2 review**

Audit secret handling, account roles, effective permissions, raw-network-data exclusion, external backup encryption/custody, restore isolation, exact model ownership, date-gated automation safety, wall-power wording, and docs current truth. Fix every P0-P2 issue.

- [ ] **Step 4: Commit coherent implementation and documentation groups**

Stage exact paths only. Commit implementation/tests first, then completion docs/handoffs. No remote exists; record push/hosted CI as not applicable. Confirm `git status --short --branch` is clean.

- [ ] **Step 5: Complete resource release and durable handoff**

Run the maintainer's configured memory-release procedure, leave the active workbench healthy, and create or update the configured external `.mdc` handoff link when required.

## Self-review

- Spec coverage: standard user, Continue traffic, retained recovery, rollback review, and wall-power gate each have an implementation/proof task.
- Placeholder scan: runtime-derived archive/PID values are resolved by the commands themselves; no step asks an engineer to invent code or evidence.
- Type consistency: `UserProvisionResult`, `ensure_standard_user_configuration`, `provision_standard_user`, and `observe-continue-egress` retain the same names across implementation, tests, CLI, and docs.
- Proof integrity: source, active runtime, restored staging, browser identity, host-extension traffic, physical backup, automation schedule, and external-hardware blocker remain separate.
