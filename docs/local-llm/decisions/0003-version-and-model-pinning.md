# ADR 0003: Pin Runtime Versions and Record Model Identity

- Status: Partially superseded by Decision 0004 for chat-model selection; otherwise accepted
- Date: 2026-07-17
- Decision owners: Project maintainers

## Context

Unpinned container tags and implicit model choices make privacy, compatibility, cost, and retrieval
results irreproducible. Open WebUI's Chroma client must remain compatible with the Chroma server,
and an embedding model change invalidates the meaning of existing vectors. At the same time, model
and image tags are mutable references and the authoring host cannot record artifacts it has not
downloaded.

## Decision

1. Pin runnable defaults to Ollama `0.32.1`, Open WebUI `v0.10.2`, and Chroma `1.5.9`.
2. Match Chroma server `1.5.9` to Open WebUI v0.10.2's pinned `chromadb==1.5.9` client.
3. Pin required model tags to `qwen3:4b` for chat and `embeddinggemma` for embeddings.
4. Keep optional Continue autocomplete (`qwen2.5-coder:1.5b-base`) separate from required
   bootstrap/inventory.
5. Record the reviewed references and digest status in `config/models.lock.yaml`.
6. Use `null` plus an explicit `not downloaded` status until a real host pulls and observes an
   immutable digest/model ID. Never invent one.
7. After pulling and validation, record the observed image digest/platform and Ollama model
   identity/date for each supported store (container and native separately).
8. Treat any embedding identity/semantic change as requiring complete reindex and browser
   acceptance.

## Consequences

Benefits:

- source configuration, runtime inventory, and acceptance artifacts can be compared;
- client/server compatibility is explicit;
- update and rollback sets are reviewable;
- retrieval drift has a clear reindex trigger;
- an absent runtime is represented truthfully rather than as false verification.

Costs and risks:

- maintainers must update locks, tests, docs, backups, and evaluation evidence together;
- pinned versions still accumulate security issues and need deliberate upgrades;
- tags are weaker than immutable digests and may move upstream;
- exact model digest/platform behavior can differ between container/native and architectures;
- a full embedding reindex consumes time, electricity, storage, and temporary duplicate capacity.

## Rejected alternatives

### `latest`/`main` container tags

Rejected because startup could change code, migrations, dependencies, privacy behavior, or client
compatibility without review.

### Model tag only, no observed identity

Rejected as the final state because tags can move and do not prove which bytes passed acceptance.
Allowed only for bootstrap before the first real pull, with explicit incomplete status.

### Reuse vectors after embedding change

Rejected because different embedding spaces/revisions are not safely comparable and can silently
degrade retrieval.

### Freeze forever

Rejected because security fixes and compatibility updates still require reviewed movement. Pinning
controls *how* upgrades occur; it does not eliminate them.

## Upgrade acceptance

An accepted lock update requires:

- upstream release/security/license review;
- consistent `.env.example`, Compose, lock, Continue (if relevant), tests, and docs;
- a validated pre-upgrade backup;
- observed digest/model identity after pull;
- source-level checks and resolved Compose;
- live generation, embedding, Chroma, and WebUI health;
- browser chat, citation, prompt-injection, and deletion checks;
- offline network proof when that mode is supported;
- full reindex when embedding identity changed;
- retained rollback evidence and truthful not-run labels for unavailable platforms.

## Revisit when

The project adopts signed provenance/SBOM enforcement, a private immutable registry, automatic digest
resolution, new model stores, or Open WebUI changes its Chroma dependency. Any new mechanism must
preserve truthful absent-artifact status and embedding reindex policy.

## References

- [Open WebUI v0.10.2 dependency manifest](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml)
- [Open WebUI v0.10.2 release](https://github.com/open-webui/open-webui/releases/tag/v0.10.2)
- [Ollama embeddings](https://docs.ollama.com/capabilities/embeddings)
- [Ollama model library](https://ollama.com/library)
- [Chroma releases](https://github.com/chroma-core/chroma/releases)
