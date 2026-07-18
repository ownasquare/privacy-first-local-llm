# Privacy-First Local LLM Workbench — Build Completion

Date: 2026-07-17 (America/Los_Angeles)
Repository: `/Users/fortunevieyra/Documents/Github/ai-projects/privacy-first-local-llm`
Branch: `dev`
Accepted implementation commit: `f120b36a89d96e24f738f03c7b3fc844cc89f7c3`

## Instruct migration addendum

The browser and model statements below preserve the original completion snapshot for
`qwen3:4b` digest
`359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.
They are historical evidence and must not be read as acceptance of the later selected
`qwen3:4b-instruct-2507-q4_K_M` digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.

The instruct migration has current immutable identity readback, private-model provisioning,
stale-row retirement, authenticated effective-catalog exclusion, and direct generation evidence
with reasoning output absent. The old Ollama blob remains cached for rollback while its Open WebUI
row is inactive. Fresh browser baseline, grounded citation, absent-fact, injection-resistance,
cached-offline retrieval, and active-retrieval deletion checks for the instruct digest are now
recorded in
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md).

## Outcome

The new project is source-complete as a reproducible local LLM workbench. It provides a
ChatGPT-like Open WebUI interface, Ollama chat and embedding models, Open WebUI-native RAG backed
by an internal Chroma service, optional Continue.dev configuration, strict privacy defaults,
transparent cost calculations, backup/restore validation, runtime verification profiles, CI, and
operator documentation.

This completion statement is deliberately limited to the layers actually proved on the authoring
host. The runtime prerequisite gap has been closed with Colima VZ on `arm64` (6 CPUs, 12 GiB
memory, 80 GiB disk), and the required `qwen3:4b-instruct-2507-q4_K_M` and `embeddinggemma` models are present in the
container Ollama store. Docker Desktop's subscription terms were not accepted; Docker Desktop is
stopped and is not used for this project. In the final offline topology, only the fixed-destination
relay publishes `127.0.0.1:11435` and `127.0.0.1:3000`; Ollama, Open WebUI, and Chroma have no
direct host publication.

Those are provisioning and topology results. The live component verifier, current instruct-model
browser RAG/citations/injection workflow, cached-offline verifier, continued offline retrieval,
active-retrieval deletion, and tested public-IP denial now have separate passing evidence.

Live runtime: pass for the selected cached-offline all-container scope. Browser/citation: pass for
the documented synthetic Add-text workflow. Offline network: pass for the tested application
containers and relay boundary, not a whole-workstation firewall claim.

## Implemented surfaces

- **Runtime topology:** pinned Ollama `0.32.1`, Open WebUI `v0.10.2`, and Chroma `1.5.9`; portable
  container mode, native-host Ollama mode, NVIDIA and AMD overrides, and a cached offline override.
- **Privacy boundary:** loopback-only host publications, no Chroma host port, an always-internal
  `rag-private` network, `OLLAMA_NO_CLOUD=1`, remote/web/direct integrations disabled, generated
  credentials, ignored private inputs/state, and `--pull never` in offline startup.
- **RAG:** Open WebUI owns extraction, chunking, embedding requests, retrieval, prompt assembly,
  and citations; Ollama serves `embeddinggemma`; Chroma stores vectors without a parallel custom
  schema. Embedding changes require reindexing.
- **Operations:** `bin/local-llm` and `Makefile` cover initialization, diagnostics, health, strict
  privacy auditing, cost estimation, lifecycle modes, component verification, backup, and
  extraction-free restore checking.
- **Verification:** separate container and native-host verifiers prevent one Ollama mode from being
  mistaken for the other. The verifier records redacted component evidence and explicitly does not
  claim the Open WebUI black-box citation flow.
- **Developer integration:** locked Python development dependencies, package entry point, CI
  source gates, contract fixtures, and an optional local-only Continue.dev YAML example.
- **Documentation:** quickstart, architecture, threat model, cost boundary, RAG design, operations,
  backup/restore, testing, troubleshooting, model inventory, security policy, and four ADRs.

## Validation evidence

| Validation | Result | Proof boundary |
| --- | --- | --- |
| `uv sync --frozen --group dev` | Pass; locked environment installed | Source/tooling |
| `make check` | Pass; 158 tests plus lint, format, and strict privacy audit | Aggregated source gate |
| `uv run pytest -q` | Pass; `158 passed` in the latest recorded source run | Unit and static contract behavior |
| `uv run ruff check src tests` | Pass | Python lint |
| `uv run ruff format --check src tests` | Pass; `24 files already formatted` | Python formatting |
| `bin/local-llm privacy --strict` | Pass | Static configuration/topology policy only |
| `uv run local-llm doctor` | Pass; no source defects | Docker daemon, Compose 5.3.1 (minimum 2.33.1), Buildx, and native Ollama CLI detected |
| `uv build` | Pass; source distribution and wheel built | Package construction |
| Real CLI backup plus `restore-check` in a temporary directory | Pass; `3 file(s)` validated and no extraction | Backup integrity/safety for available source state |
| Contract docs/link checks | Pass within the 158-test suite | Local documentation structure and links |
| Independent adversarial review after fixes | Pass; no remaining P0, P1, or P2 | Source review plus separately recorded runtime readback |
| `make verify` | Pass; redacted `artifacts/runtime-verification.json` | Live local components; not Open WebUI black-box citations |
| Real Open WebUI browser acceptance | Pass for the selected instruct model and stated synthetic Add-text workflow | Exact baseline, citations, negative control, injection fixture, offline continuation, and retrieval deletion |
| `make verify-offline` plus explicit public-IP probes | Pass | Cached component path and tested container/relay egress boundary |

Temporary backup proof files were removed after validation. Generated build, cache, virtual
environment, and private runtime paths are ignored by Git.

## Proof status

| Layer | Status on authoring host | Reason/evidence |
| --- | --- | --- |
| Source-level | **Pass** | 158 tests, lint/format, strict audit, package build, backup check |
| Resolved Docker Compose | **Pass locally** | Base, native-host, offline, NVIDIA, and AMD combinations resolve; offline verifier profile also resolves |
| Runtime provisioning | **Pass for stated scope** | Colima VZ is running; required models and all three pinned images are present; immutable repository digests were read back |
| Live runtime | **Pass for selected cached-offline scope** | Online `make verify` and cached `make verify-offline` proved real local chat/embed, Chroma round trip, and service health; browser claims remain separate |
| Browser/citation | **Pass for selected instruct model and stated synthetic Add-text workflow** | Exact `LOCAL-READY`; grounded `heliotrope-7291` with local citation; ungrounded `UNKNOWN`; supplied injection fixture; offline continuation; retrieval deletion and synthetic-KB cleanup |
| Direct browser file picker | **Not proven** | Chrome extension file-URL permission blocked file selection; Open WebUI Add text content was used and produced `.txt` source names |
| Offline network | **Pass for tested container/relay scope** | Internal app networks, fixed loopback relay, cached verifier, continued RAG, and separate failed public-IP probes; not a universal firewall claim |
| Native-host firewall | **Not selected/not run** | All-container mode is the selected baseline; native bind/firewall proof remains separate |
| Continue.dev | **Optional; not installed** | Example configuration is source-validated only |
| Production/deployment | **Not applicable/not performed** | This is a local-only project with no configured remote |

Validation Environment: macOS 26.3 arm64, Python 3.11, `uv` 0.8.17, Colima VZ `arm64`
(6 CPUs, 12 GiB memory, 80 GiB disk), Docker client 29.6.2/server 29.5.2, and Docker Compose
5.3.1.
Data Integrity Classification: synthetic browser fixtures; real local services.
Mock/Fixture Usage: RAG facts are synthetic, while browser, Open WebUI, Ollama, and Chroma paths
were real. Direct browser file selection was not used; fixture bodies entered through Open WebUI's
Add text content control received `.txt` source names.
Warning/Issue Triage: `fixed_now` for source-review findings, model routing, current runtime/browser
acceptance, offline loopback, verifier identity, and tested egress denial; `tracked_follow_up` for
direct automated file-picker proof and a full disaster-recovery staging restore.
Warning Suppression Status: not suppressed.

## Security review fixes closed before completion

The final adversarial review identified and then rechecked these issues:

1. copied generation placeholders can no longer become live credentials;
2. private staging documents and generated state are excluded from Git and Docker contexts;
3. offline startup cannot implicitly pull missing images;
4. native-host verification cannot silently start/test container Ollama;
5. dependency-free Compose parsing preserves network membership;
6. the strict audit covers the complete fail-closed Open WebUI flag set and exact Chroma
   membership;
7. the host-gateway alias exists only in the native-host override;
8. model capabilities are an exact allowlist and every private/ownership mutation receives exact
   GET readback with redacted failure handling;
9. stale project-managed model rows are retired across native/custom inventories and the effective
   catalog must exclude them before provisioning succeeds;
10. offline relay health verifies both real upstream HTTP targets without printing bodies;
11. cached offline verification rejects a verifier image whose deterministic source identity does
    not match the current verifier inputs.

All eleven were confirmed resolved. The settled independent review found no remaining P0/P1/P2.

## Git and release state

- A new Git repository was initialized on branch `dev`.
- The accepted implementation is committed at
  `f120b36a89d96e24f738f03c7b3fc844cc89f7c3`; the completion/handoff update follows as a
  documentation-only commit.
- No Git remote is configured, so nothing was pushed and no pull request was opened.
- No hosted environment was deployed; all runtime work is local to the authoring host.
- Required model digests were observed from the selected container Ollama store, and all three
  pinned image repository digests were read from the local Docker store. Keep those identities
  synchronized with `config/models.lock.yaml`.
- The same shared Ollama store contains an unrelated `tickettune-cpu-smoke:latest` model. It is not
  required project state and must not be counted as acceptance evidence or deleted by this work.

## Optional follow-up sequence

1. Repeat direct file-picker ingestion after browser extension file-URL permission is available;
   until then, retain the explicit Add-text proof boundary.
2. Perform a full isolated staging restore drill before treating backups as disaster-recovery
   proof.
3. Install and validate Continue.dev only if editor integration is wanted; the checked-in example
   is intentionally optional.

Detailed current online/offline evidence is recorded in
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md). The historical
thinking-model run remains in
[`2026-07-17-online-browser-acceptance.md`](2026-07-17-online-browser-acceptance.md). The durable
continuation details and per-item acceptance criteria are recorded in the project handoff under
`docs/handoffs/`.
