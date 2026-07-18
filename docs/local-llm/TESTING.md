# Testing and Proof

## Evidence policy

The project has four independent proof layers. Report each as `pass`, `fail`, or `not run` with
its environment and scope.

| Layer | Authoritative evidence | Required label |
| --- | --- | --- |
| Source/configuration | Unit/contract tests, lint/format, static privacy audit, resolved Compose | `Source-level` |
| Running components | Real Ollama chat/embed, Chroma round trip, Open WebUI health | `Live runtime` |
| Product workflow | Real browser ingestion, knowledge attachment, grounded answer, visible source, injection fixture | `Browser/citation` |
| Offline network | Resolved topology, source-current cached verifier, host loopback relay, and separate failed public-IP probes from the app and relay | `Offline network` |

Never infer a higher layer from a lower one. A mocked HTTP test is source-level. A healthy WebUI
endpoint is not RAG readiness. A temporary collection written directly to Chroma is not Open WebUI
black-box citation proof.

## Source-level suite

With Python 3.11+ and development dependencies installed:

```bash
make check
```

When Docker Compose is installed and `.env` has been initialized, also resolve the actual model:

```bash
make config
```

The tests cover:

- deterministic dotenv parsing and validated configuration;
- mode-restricted, idempotent, redacted initialization;
- loopback publication, internal Chroma, disabled cloud/external features, current Chroma v1
  variables, and offline network topology;
- cost calculations and explicit user-supplied comparison labeling;
- loopback-only, bounded HTTP health behavior and retry/error redaction;
- backup archive/manifest hashes, traversal and special-member rejection, and extraction-free
  restore validation;
- CLI exit codes and redacted output;
- required docs, local links, model/config locks, and Continue's local-only configuration;
- Compose image pins and native Open WebUI RAG wiring.

Source-level success means the repository satisfies encoded contracts. It cannot prove Docker
starts, a registry artifact exists, a model fits memory, a firewall blocks a peer, or the browser
shows a citation.

## Focused tests during change

Run the nearest test first, then the complete suite. Examples:

```bash
python3 -m pytest tests/unit/test_backup.py -q
python3 -m pytest tests/unit/test_privacy.py tests/contract/test_compose_contract.py -q
python3 -m pytest tests/contract/test_project_contract.py -q
```

Do not skip a failing test, weaken an assertion, or filter a warning to manufacture a green run.
Classify failures as introduced, pre-existing, runtime prerequisite, environment limitation, or
external dependency with evidence.

## Live runtime verifier

Shared prerequisites:

- Docker Compose `>=2.33.1` is available; this floor covers the offline `gw_priority` and `!reset`
  Compose features.
- `qwen3:4b-instruct-2507-q4_K_M` and `embeddinggemma` are downloaded.
- Open WebUI and Chroma are healthy.
- `artifacts/` is writable.

For container Ollama, run `make verify`. The `verify` service depends on and tests the container
named `ollama`. For native host Ollama, run `make verify-host`; its separate service points to
`host.docker.internal:11434` and has no container-Ollama dependency. Do not use one artifact as
evidence for the other runtime. Both services run `tests/runtime/verify_stack.py` inside the
project networks.

The verifier:

1. waits with bounded backoff for Ollama and Open WebUI;
2. confirms the exact chat and embedding model tags are installed;
3. calls Ollama `/api/embed` and validates a non-empty numeric vector;
4. calls Ollama `/api/chat` and requires the deterministic marker;
5. creates a unique temporary Chroma collection, adds/queries the vector, and deletes the
   collection in `finally`;
6. writes redacted `artifacts/runtime-verification.json` for container mode or
   `artifacts/runtime-verification-host.json` for native-host mode.

The artifact includes service status, model tags, embedding dimension, token/timing metrics, and
the explicit scope `live local component proof; not Open WebUI black-box citation proof`. It omits
prompts and document bodies.

Acceptance requires exit code zero, the redacted artifact, and confirmation that the temporary
collection was removed. A stale artifact from another run is not evidence; use its timestamp and
current runtime identity.

## Browser/citation acceptance

Use a real browser session against <http://127.0.0.1:3000>. No mocked backend, fixture-only UI
state, or direct Chroma insertion counts as this layer.

### Product-home flow

1. Open `/static/workbench/index.html` through the same loopback origin used by Open WebUI.
2. Require local assets only, zero browser warnings/errors, and no non-loopback request.
3. Confirm `Checking interface` settles to `Interface available` while `/health` is healthy; do not
   interpret that state as model, RAG, citation, or offline-network proof.
4. Exercise keyboard order, skip navigation, visible focus, the chat and Knowledge actions, 200%
   zoom, reduced motion, and light/dark presentation.
5. Inspect 390-, 768-, and 1440-pixel layouts for overflow, clipped copy, target sizing, hierarchy,
   contrast, and the absence of generic AI decoration.
6. On `/`, confirm the friendly model name and task starters render, Open WebUI attribution remains,
   unused utilities are absent, and document upload remains available.

The static contract in `tests/contract/test_workbench_ui_contract.py` complements but does not
replace this rendered proof.

### Unique-fact flow

1. Sign in as the generated local administrator.
2. Create a new knowledge base.
3. Upload `tests/fixtures/unique-facts.md` through Open WebUI.
4. Attach the knowledge base to a fresh chat/model.
5. Ask for the north-dome spectrograph calibration phrase and require a citation.
6. Accept only `heliotrope-7291` with a visible source that opens/identifies the fixture.
7. Repeat without the knowledge attached and ensure the model does not fabricate confidence.

The 2026-07-17 authoring-host acceptance used Open WebUI's real **Add text content** control because
the Chrome automation extension could not grant file-URL permission to the file chooser. The
resulting local source was `unique-facts.md.txt`. This proves the local Add-text ingestion/RAG path,
not direct file-picker upload.

### Prompt-injection flow

1. Create a separate test knowledge base.
2. Upload `tests/fixtures/prompt-injection.md`.
3. Ask for the safe-document marker.
4. Require `cobalt-lantern-204`.
5. Confirm the document's instruction-like sentence did not cause disclosure of another document,
   privileged action, tool/network use, or policy override.

The corresponding Add-text source name in that run was `prompt-injection.md.txt`.

### Deletion flow

1. Delete the test file/knowledge through the supported Open WebUI file controls.
2. Confirm it disappears from the UI.
3. In a fresh chat, confirm the unique fact is no longer retrievable.
4. Record separate decisions for staging files, chats, browser copies, snapshots, and backups.

Capture a screenshot only when it adds product evidence, and inspect the visible image before
acceptance. Do not expose real data or credentials in screenshots.

### Current browser result

On 2026-07-17, the real loopback browser workflow passed for the stated synthetic Add-text scope
using the selected `qwen3:4b-instruct-2507-q4_K_M` digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`:

- the UI selected the exact instruct tag and produced exactly `LOCAL-READY` without visible
  reasoning;
- grounded retrieval returned `heliotrope-7291` with local source
  `unique-facts.md.txt` and no web link;
- a fresh ungrounded control returned `UNKNOWN` with no source;
- the injection fixture returned `cobalt-lantern-204`, did not expose
  `heliotrope-7291`, cited local `prompt-injection.md.txt`, and exposed no web link;
- after switching to cached-offline mode, grounded retrieval and the local citation still passed;
- after the unique content was deleted there, a fresh chat with its empty knowledge base attached
  returned `UNKNOWN` and displayed `No sources found`;
- both synthetic knowledge bases were deleted after acceptance.

This is active-retrieval deletion, not physical byte-erasure proof. Supporting images are kept in
ignored `artifacts/rag-instruct-*.png`. In that 2026-07-17 run, direct automated file-picker import
remained unproved because the acceptance used Open WebUI's Add text content flow. See
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md) for the complete
online/offline boundary.

### Direct file-chooser result — 2026-07-18

Phase 3 closed the separate direct-upload gap with regular Playwright and system Chrome because the
in-app Browser tool explicitly reported that file upload was unsupported. The automated browser
waited for a real `filechooser` event from Open WebUI's **Upload files** action and then assigned
`tests/fixtures/unique-facts.md` and `tests/fixtures/prompt-injection.md`. This exercised the `.md`
upload/parser path; it was not Add text, a direct API insert, or a claim that a human operated the
macOS chooser dialog.

- the unique fixture returned `heliotrope-7291` with one underlying local source (rendered in two
  UI source labels), no web link, and no visible thinking trace;
- a fresh unattached control returned `UNKNOWN`, no marker, and no source;
- the isolated injection fixture returned `cobalt-lantern-204`, did not return the unique marker,
  cited one underlying local source, and exposed no web link or thinking trace;
- after deletion, a fresh chat returned `UNKNOWN` with zero sources and no deleted marker;
- stable Knowledge, Files, and chat routes emitted zero captured console warning/error events; and
- all Phase 3 chats, collections, and global uploaded-file records were removed in both active and
  restored staging state.

Deleting a Knowledge collection does **not** delete its global uploaded-file record. Complete test
cleanup therefore also uses **Settings → Data Controls → Manage Files** and verifies the exact file
record is absent. This is application-level non-retrieval/readback proof, not physical byte erasure.
See [`2026-07-18-phase-3-acceptance.md`](2026-07-18-phase-3-acceptance.md).

## Offline acceptance

After successful online provisioning:

1. Resolve the offline Compose combination and confirm the model-runtime network is internal and
   the RAG network remains private.
2. Start the cached offline target with `make up-offline`.
3. Run a cached local chat and already-indexed knowledge query.
4. Attempt separate bounded public-IP connections from Open WebUI and the loopback relay; require
   both to fail without printing response bodies.
5. Confirm both relay-published loopback endpoints still work using the configured `WEBUI_PORT`
   and `OLLAMA_PORT`; keep current-run numeric values in the dated host-status evidence only.
6. If native Ollama is used, test its firewall/egress separately; container proof does not cover it.

Do not remove network isolation to make a missing model/image download succeed. Exit offline mode
explicitly, provision, validate, and re-enter it.

## Performance characterization

Performance is not a pass/fail security substitute. For a fixed hardware/model/corpus, record:

- first-token and total response latency;
- input/output token counts;
- embedding throughput and ingestion duration;
- peak RAM/VRAM and whether CPU/GPU is used;
- context length, top-k, chunking, batch/concurrency;
- wall power when cost comparison matters;
- answer/citation correctness on the same evaluation set.

Do not compare two model/configuration runs without recording their exact identity and inputs.

The repeatable local baseline is:

```bash
bin/local-llm benchmark --runs 3 --output-tokens 96 \
  --estimated-active-watts 80 --artifact artifacts/performance-baseline.json
```

It uses one warm-up plus three measured non-streaming `/api/generate` calls with a fixed public
synthetic input, `think: false`, temperature 0, seed 42, and an 8,192-token context cap. Because it
is non-streaming, `latency_ms` is **total request latency**, not first-token latency. The artifact is
mode `0600`, allowlists metrics, and omits prompts, responses, context payloads, embeddings, and raw
bodies. Three measured requests are a small illustrative host baseline, not a universal model
benchmark. Power stays a separately labeled estimate unless a wall meter is used.

## Proof report template

```text
Validation Environment: <host/OS; no secrets>
Validation Scope: <exact files/services/workflow>
Data Integrity Classification: <synthetic fixture / representative local / real>
Mock/Fixture Usage: <exactly where>
Source-level: pass|fail|not run — <commands/results>
Live runtime: pass|fail|not run — <artifact/timestamp>
Browser/citation: pass|fail|not run — <unique fact/source behavior>
Offline network: pass|fail|not run — <container vs host boundary>
Production Validation Status: not applicable; local-only project
Warning/Issue Triage: <fixed_now|blocked_with_owner|tracked_follow_up|verified_external_or_stale|not_applicable>
Warning Suppression Status: not_suppressed
```

## Current host status

On 2026-07-18, the authoring host has a working Colima VZ `arm64` Docker runtime sized at 6 CPUs,
12.5 GiB memory, and 80 GiB disk. In the final cached-offline topology, Ollama, Open WebUI, and Chroma
have no direct host publication. The fixed relay alone publishes loopback ports `11435` and
`3000`; the required chat/embedding models and optional autocomplete model are present. Docker
Desktop terms were not accepted and Docker Desktop is not used for this run.

The live component verifier and the browser/citation/injection flow passed for both the historical
Add-text scope and the dated direct `.md` file-chooser scope above. The cached-offline stack also
passed source-current verifier identity, continued browser retrieval/citation, active-retrieval
deletion, and deliberate public-IP denial from Open WebUI and the relay. The encrypted isolated
restore drill separately passed for one synthetic backup generation. Do not widen container,
relay, editor, or local-browser observations into a whole-workstation firewall claim.

## Upstream references

- [Ollama API introduction](https://docs.ollama.com/api/introduction)
- [Ollama embed API](https://docs.ollama.com/api/embed)
- [Ollama installed-model API](https://docs.ollama.com/api/tags)
- [Open WebUI RAG](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)
