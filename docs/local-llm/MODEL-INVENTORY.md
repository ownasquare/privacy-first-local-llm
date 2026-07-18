# Model and Runtime Inventory

## Reviewed lock set

Reviewed on 2026-07-17. `config/models.lock.yaml` is the machine-readable record; this document
explains its proof limits.

### Containers and client compatibility

| Component | Pinned reference | Observed immutable digest on authoring host | Role |
| --- | --- | --- | --- |
| Ollama | `ollama/ollama:0.32.1` | Not recorded; image not downloaded | Chat and embedding runtime |
| Open WebUI | `ghcr.io/open-webui/open-webui:v0.10.2` | Not recorded; image not downloaded | UI and native RAG orchestration |
| Chroma | `chromadb/chroma:1.5.9` | Not recorded; image not downloaded | Private HTTP vector store |

Open WebUI v0.10.2 pins its Python `chromadb` dependency to `1.5.9`, so the server is matched to
that client version. Source:
[Open WebUI v0.10.2 `pyproject.toml`](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml).

Version tags prevent accidental `latest`/`main` drift but are not immutable digests. After pulling
and accepting an image, record the registry/local digest and date in the lock file without
pretending an unpulled image was verified. A rebuild or moved tag requires revalidation.

### Local models

| Purpose | Default tag | Registry size recorded in lock | Digest status | Reindex impact |
| --- | --- | --- | --- | --- |
| Chat | `qwen3:4b` | About 2.5 GB | Not recorded; model not downloaded on authoring host | No vector reindex solely for chat change; browser regression required |
| Embedding | `embeddinggemma` | About 0.622 GB | Not recorded; model not downloaded on authoring host | Any identity/semantic change requires full reindex |
| Optional autocomplete | `qwen2.5-coder:1.5b-base` | Not locked as a required runtime artifact | Optional; not downloaded/proven | Continue code index is independent of Open WebUI RAG |

Registry size is an upstream/catalog approximation, not exact disk/RAM/VRAM usage. Local storage
also includes manifests, shared blobs, quantization/runtime overhead, context/KV cache, and backup
copies.

Official model pages:

- [Qwen3 in the Ollama library](https://ollama.com/library/qwen3)
- [EmbeddingGemma in the Ollama library](https://ollama.com/library/embeddinggemma)
- [Qwen2.5-Coder in the Ollama library](https://ollama.com/library/qwen2.5-coder)

Review the model card, license, intended use, languages, context, quantization, and upstream source
at the time of each pull. Inclusion in this inventory is not a legal, safety, or fitness approval.

## Identity record after pull

For each runtime mode, record without prompt/document data:

- exact requested tag;
- Ollama's local model ID/digest and modification timestamp;
- size and quantization/details reported by the runtime;
- source registry/model page and review date;
- license/model-card version reviewed;
- host/runtime mode (container versus native store);
- acceptance artifact timestamp and result.

Container Ollama and native macOS Ollama use different model stores. Record both if both are
supported; do not infer identity from the other store.

For container images, record the resolved repository digest and platform architecture after pull.
For multi-platform images, the manifest-list digest and platform-specific image identity may
differ; capture what the actual host runs.

## Selection rationale

### `qwen3:4b`

The default is small enough for a laptop-oriented demonstration while still supporting useful
general chat. It is a cost/privacy showcase default, not a claim that one model is best for all
corpora. Evaluate grounding, instruction behavior, latency, memory, language/task fit, and license
before real use.

### `embeddinggemma`

The default provides a compact local embedding path through Ollama. Both document chunks and
queries must use the same accepted model identity. The
[Ollama embeddings guide](https://docs.ollama.com/capabilities/embeddings) recommends using the
same embedding model for indexing and querying.

### Optional Continue model

The autocomplete model appears only in `.continue/config.yaml.example`. It is not pulled by the
required chat/RAG bootstrap and is not necessary for Open WebUI. Continue maintains its own code
index and does not use this project's Chroma collections.

## Change control

### Container/runtime upgrade

1. Review vendor release/security notes and supported architecture.
2. Back up and validate current state.
3. Update `.env.example`, Compose defaults, `config/models.lock.yaml`, docs, and tests as one
   coherent lock change.
4. Pull online and record observed digest/platform.
5. Run source-level checks, live runtime verifier, browser chat/RAG/citation, and offline proof.
6. Retain the last compatible backup through the acceptance window.

### Chat model change

Update bootstrap/default/Continue surfaces where applicable; record license/identity; run real chat,
known RAG answers, citations, absent-fact, and injection regression. A chat-only change does not
change existing vector geometry.

### Embedding model change

Treat tag, digest/revision, dimensions, preprocessing, normalization, and semantic behavior as the
embedding identity. Stop ingestion, back up, change the coherent lock, recreate/reindex affected
knowledge, and run the full retrieval evaluation. Mixing old document vectors with new query
vectors is prohibited.

## Cloud exclusion

Required `CHAT_MODEL` and `EMBEDDING_MODEL` tags must be local and must not contain Ollama cloud
forms such as `-cloud` or `:cloud`. `OLLAMA_NO_CLOUD=1` provides runtime support for this policy.
The strict privacy audit checks the configured tags; live Ollama inventory confirms what is
actually installed/used. See the [Ollama FAQ](https://docs.ollama.com/faq).

## Current proof status

Docker and Ollama are absent on the authoring host as of 2026-07-17. Tags and compatibility are
source-level reviewed; no local image digest, model digest, generation, embedding, GPU placement,
or browser/citation behavior is claimed from that host. `digest: null` is deliberate truth, not a
placeholder to replace with an invented value.

