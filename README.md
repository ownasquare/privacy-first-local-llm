# Privacy-First Local LLM Workbench

A reproducible, local-first chat and document-question-answering project built with
[Ollama](https://docs.ollama.com/),
[Open WebUI](https://docs.openwebui.com/), and
[Chroma](https://docs.trychroma.com/). Open WebUI provides the ChatGPT-like interface and
owns the native RAG workflow; Ollama runs both chat and embedding models; Chroma stores and
retrieves vectors on an internal container network.

The default posture is deliberately narrow:

- In normal online mode, Open WebUI and the containerized Ollama API publish only to
  `127.0.0.1`. Cached-offline mode resets those direct publications and uses the fixed loopback
  relay instead. `127.0.0.1` is the only supported `BIND_ADDRESS` across both modes.
- Chroma has no host port. That matters because current Chroma v1 has no built-in
  authentication implementation.
- Hosted model APIs, web search, direct browser connections, telemetry, community sharing,
  and Ollama cloud features are disabled in configuration.
- An offline Compose override places the application services on internal networks after the
  images and models are cached; separate live probes are required for both the application and
  relay egress claims.
- Local data remains local to the configured host paths, but it is not automatically
  encrypted. Use full-disk encryption and encrypted backup storage.

This is a privacy boundary, not a promise that a compromised host, browser, extension,
dependency, or administrator cannot read local data.

## What is included

| Surface | Purpose | Default |
| --- | --- | --- |
| Ollama `0.32.1` | Local generation and embeddings | `qwen3:4b-instruct-2507-q4_K_M` + `embeddinggemma` |
| Open WebUI `v0.10.2` | Authenticated chat, ingestion, retrieval, and citations | `http://127.0.0.1:3000` |
| Private Workbench home | Task-oriented local entry and document guidance | `http://127.0.0.1:3000/static/workbench/index.html` |
| Chroma `1.5.9` | Open WebUI's HTTP vector backend | Internal network only |
| Operations CLI | Init, open, diagnostics, privacy audit, cost report, benchmark, backup checks | `bin/local-llm` |
| Continue.dev | Optional local chat, edit, autocomplete, and embeddings | Installed/configured on the acceptance host; proactive suggestions remain off |

Open WebUI v0.10.2 pins its Python `chromadb` client to `1.5.9`; this project matches the
Chroma server to that client version. See the
[v0.10.2 dependency manifest](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml).

## Start here

Requirements are Python 3.11+, a Docker-compatible engine with Docker Compose `>=2.33.1` for the
container stack, adequate disk space for images/models, and optional native Ollama for the Apple
Silicon mode. The Compose floor is required by the offline `gw_priority` and `!reset` topology.
Docker Desktop and Colima are both compatible on macOS; the portable baseline does not require
Docker Desktop specifically. `bin/local-llm doctor` parses the installed Compose version and exits
`2` for a missing or unsupported required runtime prerequisite.

See Docker's Compose references for
[`gw_priority`](https://docs.docker.com/reference/compose-file/services/#gw_priority) and
[`!reset`](https://docs.docker.com/reference/compose-file/merge/#reset-value).

```bash
make help
bin/local-llm --help
```

Those two help surfaces are the command contract. A normal first run begins by generating a
private `.env` file, reviewing the machine and privacy checks, and then using the appropriate
Make target for the selected runtime mode:

```bash
bin/local-llm init
bin/local-llm doctor
bin/local-llm privacy --strict
make help
```

The generated administrator email is `admin@local.invalid` unless changed in `.env`; the generated
password is stored only in that untracked file. On a fresh database, Open WebUI creates that
administrator automatically from `WEBUI_ADMIN_EMAIL` and `WEBUI_ADMIN_PASSWORD` and keeps
signup disabled. Never paste the password into logs or issue reports.

After the services and models are ready, use `make open` for the Private Workbench home. Open
<http://127.0.0.1:3000> directly only when you want the full Open WebUI chat/administration surface.
For the full mode-specific sequence, follow [Quickstart](docs/local-llm/QUICKSTART.md).

For the portable container path, the maintained lifecycle is:

```bash
make bootstrap
make up
make health
make status
make verify
```

When the cached offline profile is active, use `make status-offline` and `make logs-offline` so the
fixed loopback relay is included in operational readback.

## Private Workbench home

After a selected runtime mode is healthy, open the product home with:

```bash
make open
```

The welcome page uses ordinary work language and links to the authenticated chat workspace and
**Workspace → Knowledge**. It is a same-origin static companion to Open WebUI, not a second chat,
authentication, upload, or RAG client. Its availability label is based only on `/health`; use the
separate component, browser/citation, and cached-offline checks before making stronger readiness or
privacy claims.

The managed default model is shown as **Workspace** for daily use. The exact
`qwen3:4b-instruct-2507-q4_K_M` ID remains the configuration and verification identity.

## RAG in one picture

```text
Browser on loopback
        |
        |  (offline mode: fixed relay)
        v
Open WebUI -- chat request ------------------> Ollama chat model
     |
     +-- upload -> extract -> chunk
     |                   |
     |                   +---> Ollama embedding model
     |                              |
     |                              +---> Chroma
     |
     +-- question -> embed -> retrieve -> prompt assembly -> answer + source display
```

This is Open WebUI's native RAG path, not a second custom vector schema. `knowledge/inbox/` is a
staging folder only; Open WebUI does not watch it. Upload documents through **Workspace →
Knowledge**, attach the knowledge base to a chat or model, and verify the displayed sources.
Changing `EMBEDDING_MODEL` requires a full reindex; old and new vector spaces must not be mixed.

See [RAG design](docs/local-llm/RAG-DESIGN.md) for ingestion, deletion, reindex, and acceptance
details.

## Cost and privacy claim boundary

Local inference has no hosted per-token API bill. It is not free:

- electricity used during generation, embedding, idle time, and downloads;
- hardware purchase or amortization and the opportunity cost of occupied RAM/GPU capacity;
- storage for container images, model blobs, uploads, extracted chunks, chats, vectors, and
  backups;
- initial download bandwidth and later update downloads;
- operator time for patching, testing, backup verification, incident response, and model
  evaluation.

`bin/local-llm cost` uses the assumptions in `.env` to make those inputs visible. Any
"cloud-equivalent" figure is a user-supplied comparison, not a quote, forecast, or claim of
savings. `make benchmark` records a fixed public synthetic latency/token/memory baseline and a
clearly labeled estimated-energy scenario; it does not measure wall power. See
[Cost and privacy](docs/local-llm/COST-PRIVACY.md).

## Four proof layers

| Layer | What it can prove | What it cannot prove |
| --- | --- | --- |
| **Source-level proof** | Tests, pinned configuration, static privacy invariants, backup safety, and Compose shape | That containers start or a model answers on this machine |
| **Live runtime proof** | Local Ollama generation/embedding, Chroma add-query-delete, and Open WebUI health | Open WebUI's complete upload-to-answer citation UX |
| **Browser/citation proof** | A user can ingest the fixture, retrieve its unique fact, see the source, and resist the prompt-injection fixture | Production security or correctness for arbitrary documents |
| **Offline-network proof** | Cached startup, source-current verifier identity, internal app networks, loopback relay, and failed app/relay public-IP probes | Whole-workstation, LAN-firewall, or universal no-route status |

These layers are intentionally not collapsed into one green result. On the authoring host as of
2026-07-18, a Colima VZ `arm64` VM is running with 6 CPUs, 12.5 GiB memory, and an 80 GiB disk.
Docker Desktop's subscription terms were not accepted, and Docker Desktop is not the runtime used
for this project. The final cached-offline topology removes direct Ollama and Open WebUI host
publications; the fixed relay alone publishes loopback ports `11435` and `3000`. Chroma has no
published host port. The required `qwen3:4b-instruct-2507-q4_K_M` and `embeddinggemma` models plus
optional `qwen2.5-coder:1.5b-base` autocomplete model are present in the container Ollama store.
The earlier `qwen3:4b` thinking artifact remains cached only as an explicit rollback option;
it is not the selected default. Its project-managed Open WebUI row is soft-disabled, while the
exact instruct ID is the configured default and the only one of the two exposed by the refreshed
effective model catalog.

Final acceptance is complete for the documented local synthetic scope. The live verifier, direct
`.md` browser file-chooser/citation and injection workflow, cached-offline component verifier,
continued offline RAG, active non-retrieval cleanup, encrypted isolated restore, local Continue UI
request, and deliberate public-IP denial for both Open WebUI and the relay passed. Those layers
remain distinct: the relay/editor observations are not a whole-workstation firewall claim, the
restore archive was not retained, estimated energy is not wall-power measurement, and application
deletion is not physical byte erasure. See the historical
[`docs/local-llm/2026-07-17-final-runtime-acceptance.md`](docs/local-llm/2026-07-17-final-runtime-acceptance.md)
and current
[`docs/local-llm/2026-07-18-phase-3-acceptance.md`](docs/local-llm/2026-07-18-phase-3-acceptance.md).

## Runtime modes

| Mode | Best for | Boundary to understand |
| --- | --- | --- |
| Container Ollama | Portable CPU setup and Linux GPU overrides | Ollama and Open WebUI are loopback-published; Chroma remains internal |
| Native macOS Ollama | Apple Silicon acceleration | Docker-to-host access is a separate firewall/bind-address proof boundary |
| Offline containers | Cached, egress-restricted operation | Application networks are internal; the fixed-destination relay alone publishes loopback access, and its observed egress failure is not a universal firewall guarantee |
| Continue.dev | Optional editor assistance through host Ollama | Continue has its own code index; it does not share Open WebUI's Chroma collections |

## Data map

Generated state is intentionally untracked:

- `.env`: administrator bootstrap values, WebUI secret, ports, models, limits, and cost inputs.
- `data/open-webui/`: accounts, password hashes, chats, uploads/extracted content, and WebUI state.
- `data/chroma/`: vector collections, document chunks/metadata, and Chroma SQLite state.
- `data/ollama/`: downloaded model manifests and blobs for container Ollama.
- `backups/`: private archives and manifests.
- `artifacts/`: redacted verification output.
- `state/manifests/`: local inventory/readback records.
- `knowledge/inbox/`: optional private staging inputs; only its `.gitkeep` is tracked and the
  directory is excluded from Docker build contexts.

Deleting a source file from `knowledge/inbox/` does not delete the uploaded Open WebUI copy or
its vectors. Use Open WebUI's file/knowledge controls, confirm deletion, and include all local
state in retention and backup decisions.

## Documentation

- [Quickstart](docs/local-llm/QUICKSTART.md)
- [Architecture](docs/local-llm/ARCHITECTURE.md)
- [Privacy threat model](docs/local-llm/PRIVACY-THREAT-MODEL.md)
- [Cost and privacy](docs/local-llm/COST-PRIVACY.md)
- [RAG design](docs/local-llm/RAG-DESIGN.md)
- [Operations](docs/local-llm/OPERATIONS.md)
- [Backup and restore](docs/local-llm/BACKUP-RESTORE.md)
- [Testing and proof](docs/local-llm/TESTING.md)
- [Troubleshooting](docs/local-llm/TROUBLESHOOTING.md)
- [Model inventory](docs/local-llm/MODEL-INVENTORY.md)
- [Phase 2 product-home record](docs/local-llm/2026-07-18-phase-2-product-home.md)
- [Phase 3 acceptance and operations record](docs/local-llm/2026-07-18-phase-3-acceptance.md)
- [ADR 0005: Companion product home](docs/local-llm/decisions/0005-companion-product-home.md)
- [Build completion evidence](docs/local-llm/2026-07-17-build-completion.md)
- [Continuation handoff](docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc)
- [Security policy](SECURITY.md)

## Official references

- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Open WebUI RAG](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Open WebUI Knowledge](https://docs.openwebui.com/features/workspace/knowledge/)
- [Ollama FAQ and local-only mode](https://docs.ollama.com/faq)
- [Ollama embeddings](https://docs.ollama.com/capabilities/embeddings)
- [Chroma server environment variables](https://docs.trychroma.com/reference/server-env-vars)
- [Chroma v1 migration and authentication removal](https://docs.trychroma.com/docs/overview/migration)
- [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Continue Ollama provider](https://docs.continue.dev/customize/model-providers/ollama/)
