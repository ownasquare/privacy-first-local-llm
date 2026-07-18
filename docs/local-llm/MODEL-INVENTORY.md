# Model and Runtime Inventory

## Reviewed lock set

Reviewed on 2026-07-18. `config/models.lock.yaml` is the machine-readable record; this document
explains its proof limits.

### Containers and client compatibility

| Component | Pinned reference | Current authoring-host state | Role |
| --- | --- | --- | --- |
| Ollama | `ollama/ollama:0.32.1` | Pulled; repo digest `sha256:6345fbc18bd73a1e16404be681dbc6fd291a027cab43ed541abe78c4c81051b0` | Chat and embedding runtime |
| Open WebUI | `ghcr.io/open-webui/open-webui:v0.10.2` | Pulled; repo digest `sha256:9fcea9c6e32ab60b0498f3986c6cdf651ddbe61db48d2213a3d28048ddd673d4` | UI and native RAG orchestration |
| Chroma | `chromadb/chroma:1.5.9` | Pulled; repo digest `sha256:1e0b73a187a28757c572acba508c46f48c9e8b0acaf5c20e6d95cdedce1acdf6`; no host port is published | Private HTTP vector store |

Open WebUI v0.10.2 pins its Python `chromadb` dependency to `1.5.9`, so the server is matched to
that client version. Source:
[Open WebUI v0.10.2 `pyproject.toml`](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml).

Version tags prevent accidental `latest`/`main` drift but are not immutable digests. After pulling
and accepting an image, record the registry/local digest and date in the lock file without
pretending an unpulled image was verified. A rebuild or moved tag requires revalidation.

### Local models

| Purpose | Default tag | Registry size recorded in lock | Digest status | Reindex impact |
| --- | --- | --- | --- | --- |
| Chat | `qwen3:4b-instruct-2507-q4_K_M` | 2,497,293,803 bytes | Present; `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0` | No vector reindex solely for chat change; current browser regression passed |
| Rollback chat (not selected) | `qwen3:4b` | 2,497,293,931 bytes | Cached; `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` | No vector reindex; retain during the acceptance window |
| Embedding | `embeddinggemma` | 621,875,917 bytes | Present; `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` | Any identity/semantic change requires full reindex |
| Optional autocomplete | `qwen2.5-coder:1.5b-base` | 986,060,385 bytes | Present and optional; `02e0f2817a890a6de385d534465c04c5d0980abddc83615c09e79cee2c094446` | Continue code index is independent of Open WebUI RAG |

The exact selected chat model is presented in Open WebUI as `Workspace`. That friendly display name
does not alter the model ID, digest, runtime routing, private ownership, or acceptance boundary.

Registry size is an upstream/catalog approximation, not exact disk/RAM/VRAM usage. Local storage
also includes manifests, shared blobs, quantization/runtime overhead, context/KV cache, and backup
copies.

The shared container Ollama store also contains an unrelated
`tickettune-cpu-smoke:latest` model. It is not a required artifact, an acceptance target, or a
dependency of this project. Preserve that ownership boundary: do not count it as project proof and
do not delete it during project cleanup.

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

### `qwen3:4b-instruct-2507-q4_K_M`

The selected instruct checkpoint is small enough for a laptop-oriented demonstration while
avoiding a thinking-only default that can emit hidden or tagged reasoning before a concise answer.
The managed Open WebUI profile and direct verifier still send `think: false` as defense in depth.
Ollama 0.32.1 reports `tools`, `thinking`, and `completion` runtime capabilities for the
checkpoint, so selection alone is not treated as proof that reasoning output is absent; the direct
generation verifier checks both the structured `thinking` field and tagged content.

This is a cost/privacy showcase default, not a claim that one model is best for all corpora.
Evaluate grounding, instruction behavior, latency, memory, language/task fit, and license before
real use. The former `qwen3:4b` thinking checkpoint remains cached only for rollback and is not
the selected application model.

### `embeddinggemma`

The default provides a compact local embedding path through Ollama. Both document chunks and
queries must use the same accepted model identity. The
[Ollama embeddings guide](https://docs.ollama.com/capabilities/embeddings) recommends using the
same embedding model for indexing and querying.

### Optional Continue model

The autocomplete model was deliberately pulled on 2026-07-18 for the optional Continue integration
and its observed digest/size are now locked. It is still not part of the required chat/RAG
bootstrap and is not necessary for Open WebUI. Continue maintains its own code index and does not
use this project's Chroma collections. The exercised VS Code setup keeps tab autocomplete and
automatic indexing disabled by default; the local autocomplete and embedding endpoints were tested
separately through the exact loopback relay.

### Rollback retention decision

Retain exact `qwen3:4b` through **2026-08-17** and review it on or after **2026-08-18**. Do not
schedule automatic deletion and never prune the shared Ollama store broadly. Its registry size is
2,497,293,931 bytes, while the unique blobs expected to be reclaimable are 2,497,282,593 bytes
(about 2.326 GiB); the small license blob is shared. The authoring host had about 171 GiB free when
the decision was made, so the accepted rollback value outweighed immediate reclamation.

At review time, re-read every exact tag/digest and the effective Open WebUI catalog, preserve
`tickettune-cpu-smoke:latest`, remove only `qwen3:4b` through the project-managed Ollama service,
then prove the active chat, embedding, autocomplete, and TicketTune digests are unchanged. Repeat
offline verification plus bounded active-model chat/RAG/citation checks and record actual reclaimed
bytes. A future removal is a new authorized operation, not part of this acceptance.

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

On 2026-07-18, the selected instruct chat model, rollback chat model, required embedding model, and
optional autocomplete model above are present in the selected container Ollama store under Colima
VZ on `arm64`. Model
presence and selected metadata are current runtime inventory evidence; they do not prove
generation, embedding correctness, GPU placement, Open WebUI retrieval/citations, deletion, or
offline behavior. The container-image repository digests above were read from the local Docker
store and must be kept synchronized with `config/models.lock.yaml`.

The former `qwen3:4b` browser/citation run remains historical evidence only. The selected instruct
digest now has current direct generation, fresh browser chat/RAG/citation, absent-fact,
injection-fixture, cached-offline retrieval, and active-retrieval deletion proof, with
structured/tagged reasoning absent. Its private native Open WebUI row is active and the stale
`qwen3:4b` row is inactive; an authenticated refreshed effective-catalog readback contained the
instruct ID and excluded the retired ID. The old Ollama blob remains cached at the exact rollback
digest above under the dated retention decision. Phase 3 additionally proved direct browser
file-chooser ingestion, an isolated encrypted restore, exact-loopback Continue model routing, and
fresh post-cleanup non-retrieval. Responsive product-home coverage remains recorded separately in
the Phase 2 product-home record. See
[`2026-07-17-qwen3-instruct-migration.md`](2026-07-17-qwen3-instruct-migration.md) and
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md), plus
[`2026-07-18-phase-2-product-home.md`](2026-07-18-phase-2-product-home.md) and
[`2026-07-18-phase-3-acceptance.md`](2026-07-18-phase-3-acceptance.md).
