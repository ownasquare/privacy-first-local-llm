# Architecture

## System intent

The workbench keeps the ordinary chat and document-question-answering path on one workstation.
It favors an inspectable, replaceable stack over a bespoke application:

- **Open WebUI** is the product interface and RAG orchestrator.
- **Ollama** provides both chat inference and document/query embeddings.
- **Chroma** persists and retrieves the vectors used by Open WebUI.
- **`local_llm_ops`** initializes the project, audits policy, reports cost inputs, checks local
  health, and creates/verifies backups. It does not create a competing vector schema.

## Runtime topology

```text
Trust boundary: local workstation

  Browser / optional Continue.dev
       |  http://127.0.0.1:3000       |  http://127.0.0.1:11434
       v                              v
  +-------------------+         +------------------+
  | Open WebUI        |-------->| Ollama           |
  | - auth/chat       |  chat   | - qwen3:4b       |
  | - file extraction|  embed  | - embeddinggemma |
  | - chunk/retrieve  |         +------------------+
  | - citations       |            model-runtime
  +---------+---------+
            | rag-private (always internal)
            v
  +-------------------+
  | Chroma 1.5.9      |
  | no host port      |
  +-------------------+
```

Open WebUI's `VECTOR_DB=chroma` and `CHROMA_HTTP_HOST=chroma` select a remote HTTP Chroma client,
while `RAG_EMBEDDING_ENGINE=ollama` and `RAG_OLLAMA_BASE_URL` select Ollama for embeddings. Chroma
does not call Ollama. Open WebUI coordinates the two.

Open WebUI documents this HTTP-client switch in its
[environment reference](https://docs.openwebui.com/reference/env-configuration/), and its
[RAG guide](https://docs.openwebui.com/features/chat-conversations/rag/) describes how retrieved
text is added to a model request.

## Service and port map

| Caller | Destination | Address | Exposure |
| --- | --- | --- | --- |
| Host browser | Open WebUI | `127.0.0.1:${WEBUI_PORT}` → container `8080` | Loopback only |
| Host Continue.dev | Container/native Ollama | `127.0.0.1:${OLLAMA_PORT}` | Loopback in container mode |
| Open WebUI | Container Ollama | `http://ollama:11434` | `model-runtime` only |
| Open WebUI | Chroma | `http://chroma:8000` | Always-internal `rag-private`; no published port |
| Open WebUI | Native macOS Ollama | `http://host.docker.internal:11434` | Separate host firewall boundary |

Compose service names provide internal DNS. Published host ports are not used between containers;
see [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/).

## Runtime modes

### All-container mode

`compose.yaml` runs Open WebUI and Chroma and enables container Ollama through profiles. This is
the portable path and the basis for the NVIDIA and AMD Linux overrides. Ollama, model pull jobs,
Open WebUI, and the verifier share `model-runtime`; only Open WebUI, Chroma, and the verifier share
the always-internal `rag-private` network. The container Ollama data directory is `data/ollama/`.

### Native Apple Silicon mode

`compose.host-ollama.yaml` changes only Open WebUI's Ollama endpoints to
`host.docker.internal:11434`. Native Ollama can use Apple Silicon acceleration that Docker Desktop
for macOS does not pass through. The native process is outside Compose network isolation: its bind
address, firewall rule, cloud-disable setting, model store, logs, and lifecycle require independent
proof. The [Ollama FAQ](https://docs.ollama.com/faq) documents both macOS GPU limitations for Docker
and `OLLAMA_NO_CLOUD=1`.

### Cached offline mode

`rag-private` is internal in every mode. `compose.offline.yaml` additionally marks
`model-runtime` as `internal: true`. Apply it only after images and exact model tags are present
locally. It is a stronger boundary than `OFFLINE_MODE`, `HF_HUB_OFFLINE`, disabled integrations, or
`OLLAMA_NO_CLOUD` alone because it removes the model plane's container egress. It does not constrain
a native Ollama process, the browser, Docker Desktop itself, or other host applications.

## Persistent data

| Host path | Runtime owner | Contents | Restore coupling |
| --- | --- | --- | --- |
| `.env` | Operations/Compose | secrets, ports, tags, limits, cost inputs | Required to preserve auth/session behavior |
| `data/open-webui/` | Open WebUI | accounts, chats, uploads, extracted text, config, file metadata | Must stay consistent with Chroma |
| `data/chroma/` | Chroma | SQLite, collections, vectors, chunks/metadata | Must stay consistent with Open WebUI and embedding model |
| `data/ollama/` | Container Ollama | model manifests/blobs | Can be repulled, but needed for offline restore |
| `state/` | Operations | manifests and local readback | Evidence, not primary application state |

Open WebUI and Chroma should be backed up as one logical snapshot. Restoring only one can produce
file records without vectors or vectors without usable application records. See
[Backup and restore](BACKUP-RESTORE.md).

## Configuration authority

`.env.example` is the reviewed template; `.env` is the generated local instance. Compose passes
privacy-sensitive values explicitly. `ENABLE_PERSISTENT_CONFIG=False` makes the environment
authoritative on restart; Open WebUI warns that Admin UI changes may appear to apply but will not
survive a restart in this mode. Review the
[Open WebUI environment behavior](https://docs.openwebui.com/reference/env-configuration/)
before changing that choice.

The lock surfaces have different jobs:

- `.env.example`: runnable defaults and operator inputs.
- `config/models.lock.yaml`: reviewed image/model tags and observed digest status.
- `config/rag.defaults.yaml`: semantic RAG choices that must move with tests/docs.
- Compose files: actual service topology and process controls.

## Security boundaries

1. **Host boundary:** OS account, disk encryption, firewall, browser/extensions, physical access.
2. **Loopback boundary:** prevents ordinary LAN access to published UI/Ollama ports.
3. **Compose boundary:** keeps Chroma unpublished and can remove container egress offline.
4. **Application boundary:** WebUI auth, signup disabled, remote features disabled.
5. **Content boundary:** uploaded/retrieved text is untrusted and cannot gain instruction authority.
6. **Backup boundary:** backup files contain the same sensitive data and secrets as the live system.

No single boundary is sufficient. Chroma v1's removal of built-in authentication makes the
network boundary especially important; see the
[Chroma v1 migration notes](https://docs.trychroma.com/docs/overview/migration).

## Health versus readiness

- A container health check establishes that a service endpoint/process answers.
- `bin/local-llm health` establishes bounded host-to-loopback reachability.
- The runtime verifier establishes real Ollama chat/embed, Chroma round trip, and WebUI health.
- A browser citation check establishes the full WebUI ingestion/retrieval/source-display path.

These are cumulative, not interchangeable. See [Testing](TESTING.md).

## Decisions

- [ADR 0001: Use Open WebUI native RAG](decisions/0001-native-open-webui-rag.md)
- [ADR 0002: Use layered network isolation](decisions/0002-network-isolation.md)
- [ADR 0003: Pin versions and record model identity](decisions/0003-version-and-model-pinning.md)
