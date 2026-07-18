# Architecture

## System intent

The workbench keeps the ordinary chat and document-question-answering path on one workstation.
It favors an inspectable, replaceable stack over a bespoke application:

- **Open WebUI** is the product interface and RAG orchestrator.
- **Private Workbench home** is a same-origin, public-safe static entry page that routes into Open
  WebUI without duplicating its product or data path.
- **Ollama** provides both chat inference and document/query embeddings.
- **Chroma** persists and retrieves the vectors used by Open WebUI.
- **`local_llm_ops`** initializes the project, audits policy, reports cost inputs, checks local
  health, runs the redaction-safe local benchmark, and creates/verifies backups. It does not create
  a competing vector schema.

## Runtime topology

```text
Trust boundary: local workstation

  Browser / optional Continue.dev
       |  http://127.0.0.1:3000       |  http://127.0.0.1:${OLLAMA_PORT}
       v                              v
  +-------------------+         +------------------+
  | Open WebUI        |-------->| Ollama           |
  | - auth/chat       |  chat   | - Qwen3 instruct |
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

The exact selected chat tag is `qwen3:4b-instruct-2507-q4_K_M`. The generic `qwen3:4b` alias
resolved to the dedicated Thinking-2507 artifact on the accepted runtime and remains cached only
for rollback.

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

### Browser route map

```text
Browser
  ├─ /static/workbench/index.html  repo-owned product home
  ├─ /                              Open WebUI authenticated chat
  └─ /workspace/knowledge           Open WebUI knowledge management
                                         │
                                         ├─ Ollama chat + embeddings
                                         └─ Chroma retrieval
```

`ui/workbench/` is mounted read-only into Open WebUI's existing static directory. The page adds no
service, API, database, authentication layer, network, or port. The existing cached-offline relay
forwards the route unchanged. Because the route is reachable before login, it must remain entirely
public-safe and must never render runtime secrets, model output, prompts, documents, or raw health
responses.

## Runtime modes

### All-container mode

`compose.yaml` runs Open WebUI and Chroma and enables container Ollama through profiles. This is
the portable path and the basis for the NVIDIA and AMD Linux overrides. Ollama, model pull jobs,
Open WebUI, and the verifier share `model-runtime`; only Open WebUI, Chroma, and the verifier share
the always-internal `rag-private` network. The container Ollama data directory is `data/ollama/`.

### Native Apple Silicon mode

`compose.host-ollama.yaml` changes only Open WebUI's Ollama endpoints to
`host.docker.internal:11434`. Native Ollama can use Apple Silicon acceleration that the validated
Colima VZ and Docker Desktop baselines do not expose to Ollama containers. Colima also documents an
experimental `krunkit` GPU path, but this project does not claim it without separate device and
inference proof. The native process is outside Compose network isolation: its bind address,
firewall rule, cloud-disable setting, model store, logs, and lifecycle require independent proof.
The [Ollama FAQ](https://docs.ollama.com/faq) documents macOS GPU limitations for Docker and
`OLLAMA_NO_CLOUD=1`; [Colima GPU support](https://colima.run/docs/features/gpu/) describes its
separate krunkit path.

### Cached offline mode

`rag-private` is internal in every mode. `compose.offline.yaml` additionally marks
`model-runtime` as `internal: true` and resets direct Open WebUI/Ollama host publications. A
fixed-destination, non-root relay is the only dual-homed service: it joins `model-runtime` and a
non-masqueraded `loopback-ingress` bridge, then publishes only the configured loopback UI and
Ollama ports. Its source-defined routes are `8080 -> open-webui:8080` and
`11434 -> ollama:11434`; no environment or command option can change those upstreams.

Apply offline mode only after images and exact model tags are present locally. The application
networks provide a stronger boundary than `OFFLINE_MODE`, `HF_HUB_OFFLINE`, disabled integrations,
or `OLLAMA_NO_CLOUD` alone. The relay ingress bridge can still have a default route, so disabled
masquerading is not a universal no-route/firewall claim. Offline verification therefore also runs
bounded direct-IP denial probes for Open WebUI and the relay. This topology does not constrain a
native Ollama process, the host browser, the container runtime VM/daemon, or other host
applications.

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
3. **Compose boundary:** keeps application networks internal offline and exposes only the fixed
   loopback relay; app and relay public-IP behavior are tested separately.
4. **Application boundary:** WebUI auth, signup disabled, remote features disabled.
5. **Content boundary:** uploaded/retrieved text is untrusted and cannot gain instruction authority.
6. **Backup boundary:** backup files contain the same sensitive data and secrets as the live system.

No single boundary is sufficient. Chroma v1's removal of built-in authentication makes the
network boundary especially important; see the
[Chroma v1 migration notes](https://docs.trychroma.com/docs/overview/migration).

## Health versus readiness

- A container health check establishes that a service endpoint/process answers.
- The product-home availability state establishes only that the same-origin `/health` request
  answered; its wording is intentionally narrower than model or RAG readiness.
- `bin/local-llm health` establishes bounded host-to-loopback reachability.
- The runtime verifier establishes real Ollama chat/embed, Chroma round trip, and WebUI health.
- A browser citation check establishes the full WebUI ingestion/retrieval/source-display path.
- The offline verifier establishes source-current cached components plus tested app/relay egress
  denial; it does not establish a whole-workstation firewall.

These are cumulative, not interchangeable. See [Testing](TESTING.md).

## Decisions

- [ADR 0001: Use Open WebUI native RAG](decisions/0001-native-open-webui-rag.md)
- [ADR 0002: Use layered network isolation](decisions/0002-network-isolation.md)
- [ADR 0003: Pin versions and record model identity](decisions/0003-version-and-model-pinning.md)
- [ADR 0004: Select the explicit Qwen3 Instruct default](decisions/0004-qwen3-instruct-default.md)
- [ADR 0005: Add a same-origin companion product home](decisions/0005-companion-product-home.md)
