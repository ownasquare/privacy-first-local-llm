# Phase 4 Operational Closeout

Date: 2026-07-18
Repository: `<repo>`
Branch: `dev`
Status: **complete for every software-actionable Phase 4 item; physical wall power remains blocked
on external measurement hardware**

## Intent

Phase 4 turns the accepted local stack into a safer daily operating environment. It separates
ordinary work from administrator privileges, adds a content-free observation tool for the optional
editor integration, creates a retained encrypted external recovery container, dates the rollback
model review without authorizing deletion, and preserves the distinction between estimated energy
and physical wall-power measurement.

This record does not replace the Phase 3 browser/RAG/offline acceptance. It adds operational proof
around that accepted synthetic scope and keeps external proof limits explicit.

## What changed

### Least-privilege daily Open WebUI account

- `.env.example` now defines a separate standard-account name, email, and generated-password
  marker. Initialization backfills the three keys atomically into an existing private `.env` and
  preserves a complete existing configuration.
- Every supported `make up*` mode runs model provisioning and then daily-user provisioning.
- The reconciler authenticates only to the supported loopback WebUI, creates the account only when
  absent, signs in as that account, and requires `role=user` with effective call, STT, and TTS
  permissions all false.
- A second run is idempotent. It does not rotate an existing password, weaken administrator access
  control, follow redirects, trust inherited proxies, or print credentials, tokens, user records,
  or raw HTTP bodies.
- Live result: **pass**. The standard account exists and the authenticated readback reports
  `role=user`, `call=off`, `stt=off`, and `tts=off`.

This account is now the daily chat/Knowledge identity. The administrator remains available for
maintenance and the pinned Open WebUI administrator voice-control exception is no longer part of
the ordinary user workflow.

### Bounded Continue host-traffic observer

- Continue `1.2.22` remains configured with only three local Ollama roles on the exact
  `127.0.0.1:11435` relay. Continue telemetry, Continue console integration, Visual Studio Code
  telemetry, automatic codebase indexing, Tab Autocomplete, and Next Edit are disabled for the
  accepted profile.
- A harmless request in real Visual Studio Code returned `READY` and `LOCAL`.
- `bin/local-llm observe-continue-egress` and `make observe-continue-egress` provide the bounded
  observation surface. The default requests 180 one-second samples.
- The observer selects only processes whose executable is inside the exact Visual Studio Code
  application bundle. Raw `nettop` rows are reduced in memory and never written to disk.
- The mode-`0600` artifact contains only timestamp, requested/observed sample counts, allowlisted
  process-role counts, PID stability, four aggregate destination buckets, and the verdict. It
  contains no process paths, command lines, endpoint list, DNS names, prompt/response text, raw
  HTTP body, or raw network rows.
- Pass criteria are exact: stable start/end process set, all requested samples, positive traffic
  to `127.0.0.1:11435`, and zero positive bytes in both `non_loopback` and
  `unknown_interface`.

Final live observation: **pass within the bounded scope**. `artifacts/continue-egress.json` was
written at mode `0600` on `2026-07-18T13:39:21Z` with verdict
`pass_bounded_observation`, 180/180 samples, one stable extension-host process, 19,328 bytes sent to
the exact relay, and zero positive bytes for other-loopback, non-loopback, and unknown-interface
buckets. A separate startup observation saw non-loopback traffic, so the warm stable window is not
a startup, whole-host, or future-extension privacy claim.

### Retained encrypted external recovery container

The Phase 3 encrypted restore drill passed but deliberately destroyed its one-time archive. Phase 4
created a retained external container with fixed, reviewable custody controls:

| Surface | Current record |
| --- | --- |
| External target | `<external-volume>` |
| Target UUID | Recorded in private recovery custody evidence |
| Sparse bundle | `<external-volume>/private-workbench-recovery/retained-local-llm-20260718.sparsebundle` |
| Container | 24 GiB, AES-256, APFS sparse bundle |
| Colima-visible mount | `<workspace>/.privacy-first-local-llm-retained-restore-mount` |
| Controller source SHA-256 | `1f846030099b605fba9bde5598f4fb0a919bb343a526f5036df7fd4f941afed3` |
| Signed controller SHA-256 | `083d7e6487d13ef791abd788cde196952c21f7fc058274c67e0a40b14b9549f9` |
| Signed controller mode | `0700` |
| Secret custody | Current host login Keychain; never intentionally printed or stored in project files |

The controller source is
`$HOME/.codex/bin/private-workbench-recovery-controller.swift`; the final signed
binary is `$HOME/.codex/bin/private-workbench-recovery-controller`. It uses fixed
paths and Keychain identity, disables its core dumps, supplies the secret to `hdiutil` through
standard input, validates encryption and device ownership, and never force-detaches.

Final rehearsal: **pass within the retained local-recovery scope**. The archive and manifest were
written directly inside the attached encrypted mount and remained mode-restricted. `restore-check`
passed; empty-staging extraction validated 162 regular files with zero hash mismatches; the isolated
cached-offline four-service stack became healthy; administrator and standard-user readbacks,
history, model inventory, RAG/citation state, and a fresh synthetic chat passed; synthetic staging
data was removed; the image detached normally; and the active cached-offline stack recovered.

The external medium is intentionally not mounted at this final public-readiness readback, so the
controller reports no currently visible image or attachment. The completed rehearsal establishes
the dated retained generation, not continuous media availability. Reattach and revalidate the
exact medium before relying on it for an actual incident.

The current Keychain-only custody is **host-Keychain-dependent**. It protects routine storage but
does not prove recovery after total host loss, login-Keychain loss, or unavailable Keychain
authentication. A separately authorized off-host recovery-secret escrow is required before any
total-host-loss claim.

### Rollback-model decision

- Retain exact `qwen3:4b` digest
  `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`
  through 2026-08-17 and review it on or after 2026-08-18.
- Estimated unique reclaim remains about 2.326 GiB. Available disk during the Phase 4 review was
  about 159.744 GiB, so immediate reclamation is not justified.
- Automation ID `review-local-llm-rollback-model` is scheduled once for
  2026-08-18 09:00 America/Los_Angeles.
- The automation is read-only. It cannot delete, prune, retag, pull, stop services, or edit project
  files. A future deletion requires a separate explicit user decision and exact-digest validation.
- No model was deleted in Phase 4.

### Wall-power boundary

No calibrated wall meter or UPS telemetry is available. The workstation adapter's 140 W label is a
nameplate maximum, not observed draw. `powermetrics` is not wall-power measurement and cannot close
this layer.

The truthful status remains:

```text
energy: estimated_not_measured
power_measurement.status: not_run
blocker: blocked_external_hardware
```

The exact three-trial calibrated-meter protocol is recorded in [Cost and privacy](COST-PRIVACY.md).
Software-only reruns must not relabel this result.

## Affected surfaces

Phase 4 touches the following product and operational contracts:

- initialization and `.env.example` standard-account keys;
- Open WebUI account provisioning and startup orchestration;
- bounded Continue traffic observation and its mode-restricted artifact;
- focused unit and project-contract coverage for those controls;
- home-scoped recovery-controller source/binary and fixed external encrypted container;
- home-scoped read-only rollback review automation;
- the simplified workbench home, public onboarding, community/release files, and screenshot; and
- quickstart, operations, testing, backup/restore, threat, cost, model inventory, completion, and
  handoff documentation.

## Validation and proof matrix

| Layer | Status at this checkpoint | Boundary |
| --- | --- | --- |
| Standard-user focused tests | Pass; 53 focused tests plus Ruff check/format reported for the provisioning implementation | Source-level only |
| Standard-user live provisioning/readback | Pass | Pinned local Open WebUI; role and three permissions, not a global feature kill switch |
| Continue provider and real UI request | Pass | Local configuration/UI behavior; not egress isolation |
| Continue bounded host-traffic observation | Pass; 180/180 warm samples, stable PID set, relay-only positive bytes | Exact Visual Studio Code extension host and bounded warm window only |
| Recovery controller compile/sign/hash and encrypted-container creation | Pass | Controller/container identity; not retained restore usability |
| Retained backup and isolated rehearsal | Pass; 162-file extraction/hash readback, isolated restore, cleanup, detach, active recovery | Local encrypted generation with same-host Keychain custody; not total-host-loss proof |
| Rollback review automation | Pass | Read-only dated review; cannot authorize deletion |
| Wall power | `blocked_external_hardware` | Estimated energy only; no physical measurement |
| Full source suite and five Compose resolutions | Pass; 278 tests, Ruff, format, privacy, source-distribution build, and five configurations | Source/configuration proof; live checks remain separate |
| Workbench product home | Pass; static contracts plus desktop/tablet/mobile and light/dark browser checks | Companion entry page only; Open WebUI owns chat, auth, and RAG |
| Active cached-offline stack | Pass; four healthy services, model/user reconciliation, health, verifier, and two denied egress probes | Tested app and relay paths, not whole-workstation isolation |
| Public source and hosted CI | Pass; public GitHub repository, default `main`, Private Vulnerability Reporting, release `v0.1.0`, owner-profile pin, and Source checks run `29664329208` | Source hosting/profile promotion only; the application remains local |

## Evidence labels

- **Validation Environment:** local macOS authoring host; Colima VZ `arm64`; cached-offline
  container stack; real Open WebUI and real Visual Studio Code where stated.
- **Validation Scope:** Phase 4 daily-account provisioning, Continue bounded observer, external
  recovery controller/container, rollback-review automation, and wall-power claim boundary.
- **Data Integrity Classification:** synthetic fixture and local operational metadata only; no real
  user document or prompt bodies recorded.
- **Mock/Fixture Usage:** unit tests use controlled HTTP/process/network fixtures; live account and
  real Continue UI claims are explicitly separate.
- **Production Validation Status:** not applicable; local-only project.
- **Localhost Validation Integrity:** real for the live user, model catalog, Continue UI/readback,
  bounded observer, isolated restore, and cached-offline component checks where stated.
- **Warning/Issue Triage:** wall power is `blocked_with_owner` on required physical hardware; the
  external recovery medium is intentionally offline and requires reattachment before incident use.
- **Warning Suppression Status:** `not_suppressed`.

## Security and privacy review

- No generated password, Keychain secret, bearer token, cookie, prompt, response, source document,
  embedding, raw HTTP body, raw `nettop` row, or recovery passphrase belongs in this record or any
  generated artifact.
- User provisioning and editor observation reject broader/unbounded destinations and persist only
  allowlisted status metadata.
- The encrypted retained generation passed an isolated restore, but same-host Keychain custody does
  not prove recovery after total host or login-Keychain loss.
- The rollback reminder cannot mutate models. Review and deletion authority remain separate.
- The physical wall-power gap is kept visible rather than replaced with nameplate or software
  estimates.

## Commit, deployment, and hosted status

Phase 3 baseline before this work was local commit
`871aad15d4fe1c7871b047a79202f0417cedc2e1`. Phase 4 source work is recorded across local commits
`283bc29`, `3d9c84d`, `508e836`, `0f79cf7`, `3304b48`, `5aa71df`, `000cd18`, and `3e9e39a`.
The simplified product home is commit `1a6bf16`; the public-beta adoption package is commit
`39742e0`; final adoption-audit fixes are commit `baec1c0`; canonical GitHub metadata is commit
`94c8b93`.

The public source repository is `https://github.com/ownasquare/privacy-first-local-llm`. Initial
commit `674ab4c` and canonical-metadata commit `94c8b93` were pushed to default branch `main`;
GitHub Source checks runs `29664176816` and `29664233567` passed. Issues and curated topics are
enabled, wiki/projects are disabled, and Private Vulnerability Reporting readback is enabled.
Default-branch protection requires the hosted `check` context for non-admin updates, requires
linear history and resolved review conversations, and denies force pushes and branch deletion
while retaining owner recovery access. Annotated tag and GitHub release `v0.1.0` point to
`94c8b93`. The pre-profile-promotion documentation baseline is commit `7526eb0`, whose Source checks
run `29664329208` passed. The public `ownasquare` profile now pins exactly this repository; GitHub
GraphQL readback returned one pinned repository with the expected canonical URL.
This is public source/CI/profile proof, not a hosted application, production deployment, or
cloud-provider validation claim.

## Final completion evidence

- Continue artifact: mode `0600`, 180/180 samples, stable extension-host set, exact-relay traffic
  only in the accepted warm window.
- Retained recovery: encrypted external generation, checksum validation, 162 extracted files with
  zero mismatches, isolated application readback, cleanup, normal detach, and active recovery.
- Accounts/models: idempotent private model reconciliation plus standard-user effective-catalog,
  role, and disabled call/STT/TTS readback.
- Source/public contract: 278 tests, Ruff and format checks, strict privacy audit, Python source and
  source-distribution build, working documentation links, public-path scrub, and all five Compose
  resolutions. A final audit then added an explicit Python 3.11 diagnostic and its regression test.
- Public promotion: the owner profile visibly lists `privacy-first-local-llm` in its Pinned section,
  with an independent GitHub GraphQL readback of the exact repository and canonical URL.
- Clean-clone onboarding: commit `baec1c0` passed locked dependency setup, configuration
  generation, doctor/privacy checks, the 278-test source gate, a source-distribution build, a
  complete `make first-run` dry run,
  and all five Compose resolutions without modifying tracked source or downloading duplicate models.
- Rendered product home: two primary actions, compact progressive disclosure, accessible `(i)`
  tooltips, no horizontal overflow, and no captured console warnings/errors across the exercised
  desktop, tablet, mobile, light, and dark states.
- Live cached-offline: four healthy services, successful health/component verifier, and deliberate
  public-IP denial for both Open WebUI and the loopback relay.
- Final readback recovery: an Open WebUI SQLite disk-I/O state caused HTTP 500 authentication;
  restarting only Open WebUI restored health, exact model idempotency, daily-account readback, the
  component verifier, and both public-IP denial probes without deleting application data.
- External-only remainder: calibrated three-trial wall measurement remains `not_run`; estimated
  energy has not been relabeled as measured power.
