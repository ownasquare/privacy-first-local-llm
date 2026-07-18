# Phase 3 Acceptance and Operations Record

Date: 2026-07-18

## Intent

Phase 3 closes the six operational items carried from Phase 2: direct browser file ingestion, an
isolated restore drill, the administrator voice-control decision, optional local-only Continue
integration, a repeatable redaction-safe performance/energy baseline, and a rollback-model
retention decision. It does not replace Open WebUI, expose Chroma, widen published ports, or turn a
local validation into a hosted/production claim.

## 1. Direct file-chooser ingestion

Open WebUI's real **Upload files** action emitted a browser `filechooser` event. Regular Playwright
with system Chrome assigned `tests/fixtures/unique-facts.md` and
`tests/fixtures/prompt-injection.md` through that event. The in-app Browser tool explicitly
reported that file upload was unsupported, so it was not used to manufacture success. This proves
the direct `.md` chooser/parser path; it does not claim that a human operated the macOS dialog.

- attached unique knowledge returned `heliotrope-7291` with one underlying local source, rendered
  through two source labels, and no web link or visible thinking trace;
- a fresh unattached chat returned `UNKNOWN`, no marker, and no source;
- isolated injection knowledge returned `cobalt-lantern-204`, not the unique marker, with one
  underlying local source and no web link or visible thinking trace;
- after deletion, a fresh chat returned `UNKNOWN`, no deleted marker, and zero sources; and
- the stable Knowledge, Files, and chat routes emitted zero captured console warning/error events.

Open WebUI collection deletion does not remove the global uploaded-file record. Cleanup therefore
also used **Settings → Data Controls → Manage Files**. Every Phase 3 active/staging chat,
collection, and uploaded-file record was removed and read back absent. This is supported
application-level non-retrieval, not physical-erasure proof.

## 2. Encrypted isolated restore drill

FileVault was off, so plaintext `/private/tmp` staging was rejected. The drill used a one-time
AES-256 encrypted APFS sparsebundle. Its random passphrase was held by the controller and supplied
to `hdiutil` through standard input; the workflow did not intentionally write it to a file,
argument, environment value, log, stdout, or stderr. This does not prove absence from OS paging,
swap, or crash state. The quiesced backup contained 138 regular files:

- archive SHA-256:
  `970c8f5f99522df9b5367a9a1bb344df452775ee2484dc2839ef6b04bbfe4840`;
- archive size: 5,778,437,366 bytes;
- manifest size: 27,824 bytes; and
- archive and manifest mode: `0600`.

The first `/Volumes` staging start exposed a Colima VZ file-sharing boundary: the relay single-file
bind appeared as a directory inside the VM. The exact staging project was stopped without touching
unrelated workloads. The same still-encrypted image was remounted under the VM-shared
`ai-projects` path, then the `privacy-first-local-llm-restore-drill` project started with `--pull
never` on `127.0.0.1:3100` and `127.0.0.1:11445`.

Acceptance required four healthy services, authenticated login, restored chat history, restored
private Knowledge, exact model inventory, the preserved unique marker/citation, and a fresh
post-restore grounded request. All passed. Synthetic staging and active state was deleted through
the UI. A controlled Colima stop was required only after exact process/readback checks showed its
Virtualization process held the otherwise-unused encrypted mount; no other running Docker
containers existed. The image detached without force, the exact sparsebundle was removed, Colima
restarted, and the active cached-offline stack passed recovery verification.

The drill archive was deliberately destroyed with the encrypted staging image. This is
application-recoverability proof for one synthetic backup generation, not a retained/off-host
backup, active-path disaster recovery, whole-disk-encryption, or physical-erasure result.

## 3. Administrator voice-control decision

Decision: retain the upstream administrator voice controls in pinned Open WebUI v0.10.2. Ordinary
user STT, TTS, and call permissions remain false, and no remote speech provider or credential is
configured. The pinned UI/backend intentionally treat the administrator as root-equivalent and
bypass ordinary-user permission flags; no supported global administrator hide switch exists.

Empty STT configuration can select built-in Whisper, so it is not documented as an engine-off
switch. Current cached-offline state and the lack of a cached Whisper model bound availability for
this run. Browser speech engines are a separate browser/user trust boundary. Daily work should use
a standard user when the ordinary-user control set is desired. CSS/DOM hiding, an unsupported
fork, iframe wrapping, and a second chat client were rejected as fragile or misleading. Revisit the
decision only during a reviewed Open WebUI upgrade.

## 4. Optional Continue integration

The real Visual Studio Code application contains `continue.continue@1.2.22`; the Cursor-resolving
`/usr/local/bin/code` alias was not used. `/Users/fortunevieyra/.continue/config.yaml` is mode
`0600` and defines exactly three Ollama model/provider blocks at `http://127.0.0.1:11435`:

- selected Qwen for chat/edit/apply;
- `qwen2.5-coder:1.5b-base` for autocomplete; and
- EmbeddingGemma for embed.

The checked-in example remains portable at the public `.env.example` default `11434`; operators
must replace all three bases with their actual `OLLAMA_PORT` before copying it. The accepted host's
private user configuration uses `11435` and was validated against that relay.

The configuration has no API key, cloud provider, remote URL, MCP server, docs crawler, or
reranker. Continue telemetry is false; automatic codebase indexing is paused; tab autocomplete,
Next Edit, inline tips, quick fixes, and console integration remain disabled. The reviewed extension
version is pinned against automatic updates. Repository `.continueignore` excludes environment
files, credentials, local data/state/backups, generated evidence, caches, and editor state as
defense in depth.

The optional autocomplete model was pulled deliberately and locked at
`sha256:02e0f2817a890a6de385d534465c04c5d0980abddc83615c09e79cee2c094446`, 986,060,385 bytes.
Chat, autocomplete, and embedding endpoint smokes passed through the cached-offline loopback
relay. In the real VS Code UI, Continue loaded **Local Config**, selected **Local Qwen Chat**, and
completed a harmless synthetic request without a visible error. Proactive autocomplete stayed off.

This proves configuration, activation, selected local routing, and bounded role endpoints. It does
not prove whole-host extension egress isolation: host-level extension traffic was not
comprehensively monitored. Do not open sensitive repositories until their ignore scope and the
extension's reviewed version/trust boundary are accepted.

## 5. Repeatable performance and estimated-energy baseline

The new operations command enforces exact `127.0.0.1` loopback, disables inherited proxies and
redirects, uses a fixed public synthetic request, discards generated content, and writes a
mode-`0600` allowlisted artifact. Artifact output is confined beneath the repository `artifacts/`
directory and rejects symlinked destinations/parents. One warm-up plus three measured non-streaming requests used
temperature 0, seed 42, `think: false`, an 8,192-token context cap, and a 96-token output cap.

```bash
bin/local-llm benchmark --runs 3 --output-tokens 96 \
  --estimated-active-watts 80 --artifact artifacts/performance-baseline.json
```

Observed on the Mac15,11/Colima CPU-mode host:

- median total request latency: 1,122.871 ms;
- P95 total request latency across three samples: 1,169.393 ms;
- median output rate: 29.882 tokens/s;
- highest project-service memory point sample: 4,509.832 MiB; and
- estimated energy across measured Ollama durations: 0.074527 Wh.

The energy classification is `estimated_not_measured`, based on the explicit 80 W argument.
`power_measurement.status` is `not_run`: no wall meter was used, and `powermetrics` is neither wall
power nor available without elevation. The result is not incremental energy, cost, savings,
provider equivalence, continuous peak memory, first-token latency, or a universal model benchmark.
The artifact contains no prompt, response, context payload, embedding, or raw body.

## 6. Rollback-model retention

Retain exact inactive rollback `qwen3:4b` digest
`sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` through
**2026-08-17** and review on or after **2026-08-18**. No automatic deletion is scheduled.

The registry size is 2,497,293,931 bytes; unique reclaimable blobs are 2,497,282,593 bytes (about
2.326 GiB). The host had about 171 GiB free, while the accepted restore drill increased the value
of a short rollback window. Any later removal must target only `qwen3:4b`, preserve the unrelated
TicketTune model and every active digest, re-read the effective Open WebUI catalog, and repeat
offline plus chat/RAG/citation proof. Broad model-store pruning is prohibited.

## Validation report

```text
Validation Environment: Mac15,11 arm64, macOS 26.3; Colima VZ 6 vCPU/12.5 GiB; CPU-mode container Ollama
Validation Scope: local dev branch; direct synthetic file ingestion; encrypted staging restore; local VS Code extension; benchmark; policy/readback
Data Integrity Classification: synthetic user content; private operational credentials/account/config/model state included in the encrypted backup and handled as sensitive; no real user documents or conversations
Mock/Fixture Usage: unique-facts.md and prompt-injection.md; no mocked Open WebUI/Chroma/Ollama backend
Source-level: pass — Ruff/format, 216 pytest cases, strict privacy audit, uv build, five Compose resolutions, diff/link contracts
Live runtime: pass — cached-offline four-service health, relay-only loopback publication, component verifier
Browser/citation: pass — real chooser, attached/unattached/injection/deletion controls, restored citation, cleanup readback
Final product home: pass — Private Workbench identity and interface-ready status visible at 1265 px, no horizontal overflow, zero console warnings/errors
Offline network: pass — separate bounded Open WebUI and relay public-IP denial; not whole-host proof
Production Validation Status: not applicable; local-only project
Localhost Validation Integrity: accepted for stated local layers; no hosted-dev or production layer exists
Warning/Issue Triage: fixed_now for Colima mount-sharing, uploaded-file cleanup, Continue privacy hardening, and benchmark path confinement; tracked_follow_up for wall-power measurement only if publishing energy claims
Warning Suppression Status: not_suppressed
```

## Cleanup and unclaimed layers

- No Phase 3 synthetic chat, collection, or uploaded-file record remains in active/staging state.
- No restore-drill container, network, mount, sparsebundle, archive, or plaintext duplicate remains.
- Ignored screenshots and the redacted benchmark artifact remain local evidence only.
- The active project ends in cached-offline mode; unrelated runtime/model ownership was preserved.
- Whole-workstation/LAN isolation, physical erasure, off-host backup durability, multi-user access,
  continuous power measurement, hosted deployment, and production validation remain unclaimed.

## Commit and handoff

The settled Phase 3 implementation is committed on local branch `dev` at
`77b87fd9225a74f7f9728d4a7f46588abde1e00c`. This completion record and the refreshed durable
handoff are committed immediately afterward as documentation closeout. Independent final reviews
reported no remaining actionable P0-P2 findings. No Git remote or hosted CI/deployment is
configured, so push and production proof are not applicable.

The required home memory-release hook completed successfully at `2026-07-18T12:13:57Z`. It found
no Cypress or stale MCP candidates, released no Codex process, and left GUI applications protected
because app cleanup was not requested.
