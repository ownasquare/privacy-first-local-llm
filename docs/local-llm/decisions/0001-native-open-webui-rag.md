# ADR 0001: Use Open WebUI Native RAG

- Status: Accepted
- Date: 2026-07-17
- Decision owners: Project maintainers

## Context

The project needs a ChatGPT-like local interface, document ingestion, local embeddings, a Chroma
vector store, grounded answers, and citations. A custom RAG service could duplicate file metadata,
chunking, collection ownership, retrieval settings, prompt assembly, deletion, and citation logic
already present in Open WebUI.

Open WebUI supports Ollama as an embedding engine and a Chroma HTTP server as its configured vector
backend. Open WebUI v0.10.2 pins the Chroma Python client to `1.5.9`, allowing the project to match
the server version explicitly.

## Decision

Open WebUI owns:

- upload and document metadata;
- extraction and token chunking;
- calls to Ollama for document/query embeddings;
- writes and queries through the Chroma HTTP client;
- hybrid retrieval and prompt assembly;
- source/citation display and supported deletion controls.

Ollama owns chat and embedding inference. Chroma owns vector/chunk persistence and similarity
retrieval. The operations Python package may audit, back up, calculate cost, and verify components,
but it must not create a production ingestion/vector schema beside Open WebUI.

## Consequences

Benefits:

- one user-facing knowledge lifecycle and citation surface;
- fewer schemas and less synchronization/deletion code;
- upstream product behavior can be exercised directly in the browser;
- Chroma remains replaceable behind Open WebUI's configuration boundary.

Costs and risks:

- upgrades can change Open WebUI RAG/config behavior;
- application state and Chroma state are logically coupled for backup/restore;
- a direct Chroma component test cannot prove the Open WebUI upload-to-citation path;
- Open WebUI's supported settings and UI determine some tuning and migration choices.

## Rejected alternatives

### Custom FastAPI/LangChain ingestion service

Rejected because it would introduce a second document/collection schema, separate authorization and
deletion lifecycle, additional dependencies, and ambiguous citation ownership without a requirement
that justifies those costs.

### Embedded/in-process Chroma inside a custom app

Rejected because the required interface is Open WebUI and its HTTP Chroma configuration provides a
clear service/persistence boundary compatible with its pinned client.

### Continue.dev as the shared RAG layer

Rejected because Continue's editor code index is separate from Open WebUI knowledge and does not
replace the requested ChatGPT-like document workflow.

## Guardrails

- `VECTOR_DB=chroma`, `CHROMA_HTTP_HOST=chroma`, and port `8000` remain explicit.
- `RAG_EMBEDDING_ENGINE=ollama` and its base URL remain explicit.
- Chroma is internal-only and never host-published.
- Changing embedding identity requires a full reindex.
- Source-level, live component, and browser/citation proof remain separate.
- Documents are untrusted content and cannot gain instruction authority.

## Revisit when

Open WebUI cannot meet a documented requirement for extraction, authorization, retrieval quality,
scale, lifecycle, or citation; or an upstream change removes the required Chroma/Ollama path. A
replacement decision must include data migration, deletion, backup, evaluation, and rollback.

## References

- [Open WebUI RAG](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Open WebUI Knowledge](https://docs.openwebui.com/features/workspace/knowledge/)
- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Open WebUI v0.10.2 dependency manifest](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml)

