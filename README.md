# Privacy-First Local LLM Workbench

A reproducible, local-first chat and document-question-answering project built with
[Ollama](https://docs.ollama.com/),
[Open WebUI](https://docs.openwebui.com/), and
[Chroma](https://docs.trychroma.com/). Open WebUI provides the ChatGPT-like interface and
owns the native RAG workflow; Ollama runs both chat and embedding models; Chroma stores and
retrieves vectors on an internal container network.

The default posture is deliberately narrow:

- Open WebUI and the containerized Ollama API publish only to `127.0.0.1`.
- Chroma has no host port. That matters because current Chroma v1 has no built-in
  authentication implementation.
- Hosted model APIs, web search, direct browser connections, telemetry, community sharing,
  and Ollama cloud features are disabled in configuration.
- An offline Compose override can remove container egress after the images and models have
  completed their initial download.
- Local data remains local to the configured host paths, but it is not automatically
  encrypted. Use full-disk encryption and encrypted backup storage.

This is a privacy boundary, not a promise that a compromised host, browser, extension,
dependency, or administrator cannot read local data.

## What is included

| Surface | Purpose | Default |
| --- | --- | --- |
| Ollama `0.32.1` | Local generation and embeddings | `qwen3:4b` + `embeddinggemma` |
| Open WebUI `v0.10.2` | Authenticated chat, ingestion, retrieval, and citations | `http://127.0.0.1:3000` |
| Chroma `1.5.9` | Open WebUI's HTTP vector backend | Internal network only |
| Operations CLI | Init, diagnostics, privacy audit, cost report, backup checks | `bin/local-llm` |
| Continue.dev example | Optional local chat, edit, autocomplete, and embeddings | Disabled until copied |

Open WebUI v0.10.2 pins its Python `chromadb` client to `1.5.9`; this project matches the
Chroma server to that client version. See the
[v0.10.2 dependency manifest](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml).

## Start here

Requirements are Python 3.11+, Docker with Compose v2 for the container stack, adequate disk
space for images/models, and optional native Ollama for the Apple Silicon mode.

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

After the services and models are ready, open <http://127.0.0.1:3000>. For the full mode-specific
sequence, follow [Quickstart](docs/local-llm/QUICKSTART.md).

For the portable container path, the maintained lifecycle is:

```bash
make bootstrap
make up
make health
make status
make verify
```

## RAG in one picture

```text
Browser on loopback
        |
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
savings. See [Cost and privacy](docs/local-llm/COST-PRIVACY.md).

## Three proof layers

| Layer | What it can prove | What it cannot prove |
| --- | --- | --- |
| **Source-level proof** | Tests, pinned configuration, static privacy invariants, backup safety, and Compose shape | That containers start or a model answers on this machine |
| **Live runtime proof** | Local Ollama generation/embedding, Chroma add-query-delete, and Open WebUI health | Open WebUI's complete upload-to-answer citation UX |
| **Browser/citation proof** | A user can upload the fixture, retrieve its unique fact, see the source, and resist the prompt-injection fixture | Production security or correctness for arbitrary documents |

These layers are intentionally not collapsed into one green result. On the authoring host as of
2026-07-17, Docker and Ollama are absent, so live runtime and browser/citation proof are **not
run** here. Source-level checks can still run with Python tooling; the completion evidence must
record their actual results rather than treating this README as proof.

## Runtime modes

| Mode | Best for | Boundary to understand |
| --- | --- | --- |
| Container Ollama | Portable CPU setup and Linux GPU overrides | Ollama and Open WebUI are loopback-published; Chroma remains internal |
| Native macOS Ollama | Apple Silicon acceleration | Docker-to-host access is a separate firewall/bind-address proof boundary |
| Offline containers | Cached, egress-restricted operation | `rag-private` is always internal; offline also makes `model-runtime` internal after every required image/model is local |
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
