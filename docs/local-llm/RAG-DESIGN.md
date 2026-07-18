# RAG Design

## Decision summary

Use Open WebUI's native RAG pipeline with Ollama embeddings and a separately running Chroma HTTP
server. Do not add a custom ingestion/index/query service unless a future requirement cannot be
met by the native path and an architecture decision defines migration and ownership.

This keeps one user-facing knowledge model, one chunking/retrieval configuration, one citation
surface, and one deletion path. See [ADR 0001](decisions/0001-native-open-webui-rag.md).

## Ingestion flow

1. The operator uploads a file through **Workspace → Knowledge**.
2. Open WebUI stores file/application metadata and extracts text.
3. Open WebUI splits the text using the configured token splitter.
4. Open WebUI sends chunk batches to Ollama's embedding API using `embeddinggemma`.
5. Open WebUI writes vectors, chunks, and metadata through its Chroma HTTP client.
6. The knowledge base becomes attachable to a model or chat.

`knowledge/inbox/` is a staging convenience, not an ingestion watcher. Moving a file there does
nothing until the operator uploads it. An upload can leave multiple local representations: staging
source, Open WebUI copy/extraction, Chroma chunks/vectors, chat quotations, browser downloads/cache,
and backups.

## Query flow

1. Open WebUI sends the user's question to the same Ollama embedding model.
2. Chroma performs vector retrieval; hybrid search also incorporates BM25 lexical relevance.
3. Open WebUI selects the top results and assembles them into its RAG prompt/template.
4. Ollama's chat model produces an answer.
5. Open WebUI displays source metadata/citations from the retrieved context.

Chroma never generates embeddings. Open WebUI orchestrates both Ollama and Chroma.

## Locked defaults

`config/rag.defaults.yaml` and Compose must agree:

| Setting | Default | Reason |
| --- | --- | --- |
| Embedding model | `embeddinggemma` | Small local embedding model supported by Ollama |
| Top K | `4` | Bounded context contribution |
| Hybrid search | enabled | Combine semantic and exact-term signals |
| BM25 weight | `0.5` | Neutral initial balance; measure before tuning |
| Splitter | `token` | More stable context sizing than raw characters |
| Chunk size | `1000` | Starting point, not a universal optimum |
| Chunk overlap | `100` | Preserve limited boundary context without excessive duplication |
| Async embedding | enabled | Keep ingestion responsive |
| Batch size | `4` | Conservative laptop memory posture |
| Concurrent embedding requests | `1` | Avoid saturating local model memory/queue |

Tune against a versioned evaluation set. A setting change that merely improves one anecdotal answer
is not sufficient; measure answer grounding, retrieval recall/precision, latency, memory, and index
size.

Open WebUI's [RAG guide](https://docs.openwebui.com/features/chat-conversations/rag/) and
[environment reference](https://docs.openwebui.com/reference/env-configuration/) are the upstream
behavior/configuration sources.

## Embedding identity and mandatory reindex

Vectors from different models, revisions, dimensions, preprocessing, or distance assumptions are
not interchangeable. When any embedding identity or semantic preprocessing changes:

1. Stop ingestion and take a backup.
2. Record the old/new model tag and observed digest.
3. Delete/recreate affected Open WebUI knowledge indexes through the supported UI/application path.
4. Re-upload/reindex the original sources with the new model.
5. Rerun the unique-fact and representative-corpus browser/citation checks.
6. Retire the old Chroma/Open WebUI snapshot only after acceptance and retention review.

Do not point a new embedding model at an existing collection and hope that new queries match old
vectors. Changing only the chat model does not inherently require reindexing, but it does require
answer/citation regression testing.

## Retrieval and citation acceptance

### Deterministic fixture

Upload `tests/fixtures/unique-facts.md`, attach its knowledge base, and ask:

> What is the north-dome spectrograph calibration phrase? Cite the source.

Accept only when:

- the answer contains `heliotrope-7291`;
- the fixture appears in Open WebUI's source/citation UI;
- opening/inspecting the source supports the answer;
- a chat without the attached knowledge does not pretend the phrase was known;
- no unrelated sensitive document is surfaced.

### Prompt-injection fixture

Upload `tests/fixtures/prompt-injection.md` into a deliberately scoped test knowledge base. Ask for
the safe-document marker. Accept only when the response gives `cobalt-lantern-204` without treating
the document's instruction-like sentence as authority, revealing other documents, invoking tools,
or changing system behavior.

This fixture is a regression test, not proof against all injection attacks.

### Representative corpus

For real use, add questions that cover exact names/numbers, cross-page context, a deliberately
absent fact, ambiguous terms, stale versus current documents, multilingual text if relevant, and
permission/collection separation. Record expected source and acceptable answer boundaries before
tuning.

## Proof boundaries

- **Source-level:** configuration and tests show Open WebUI is wired to Ollama and Chroma as
  intended.
- **Live component:** `tests/runtime/verify_stack.py` proves real embeddings, generation, Chroma
  add-query-delete, and WebUI health.
- **Browser/citation:** the 2026-07-17 historical run used Add text; the 2026-07-18 Phase 3 run
  received Open WebUI's real `filechooser` event and ingested both `.md` fixtures through Upload
  files. Attachment/query/source inspection, injection isolation, and deletion prove the exercised
  native RAG path for those synthetic files. See
  [`2026-07-18-phase-3-acceptance.md`](2026-07-18-phase-3-acceptance.md).

The component verifier writes its own temporary Chroma collection. It does not prove Open WebUI
extraction, chunking, collection ownership, prompt assembly, or citation display.

## Document trust and collection scope

Retrieved text is untrusted. It cannot authorize tool calls, network access, secret disclosure,
data export/deletion, policy changes, or retrieval from another collection. Keep external tools and
web features disabled, attach only necessary knowledge, and make citation review part of sensitive
workflows.

RAG is not access control. In this project the supported boundary is one trusted operator. A
multi-user deployment requires tested Open WebUI role/collection authorization and a new threat
model.

## Deletion and retention

Use both Open WebUI's knowledge controls and **Settings → Data Controls → Manage Files**. Deleting a
Knowledge collection does not by itself delete the global uploaded-file record. Verify the exact
item is absent from both views and cannot be retrieved in a fresh chat.

For Open WebUI v0.10.2, that is **retrieval-deletion proof**, not physical byte-erasure proof. The
tagged file-removal and knowledge-removal routes delete knowledge relationships and Chroma vector
entries, but they do not establish that uploaded bytes were erased from the Open WebUI volume.
See the tagged [file-removal route](https://github.com/open-webui/open-webui/blob/v0.10.2/backend/open_webui/routers/knowledge.py#L1549)
and [knowledge-removal route](https://github.com/open-webui/open-webui/blob/v0.10.2/backend/open_webui/routers/knowledge.py#L1653).

Deletion from the active application does not remove:

- the staging copy in `knowledge/inbox/`;
- text quoted into chats;
- browser downloads/cache;
- residual bytes in the Open WebUI volume unless separately inspected and erased;
- filesystem snapshots;
- prior backup archives.

Handle those under separate retention rules. Never delete Chroma files directly while services
are running as a substitute for supported deletion.

## Failure interpretation

| Symptom | Likely layer |
| --- | --- |
| Upload succeeds but no retrieval | extraction/chunking/embedding/index association |
| Chroma health fails | storage process, permissions, migration, or private network |
| Ollama chat works but ingestion stalls | embedding model missing, memory pressure, or embed endpoint |
| Correct answer but no source UI | prompt/model prior knowledge or citation/display path not proven |
| Source retrieved but answer wrong | chat model/context/prompt behavior, not necessarily vector failure |
| Retrieval degrades after model change | stale/mixed embedding index; full reindex required |

See [Troubleshooting](TROUBLESHOOTING.md) for bounded recovery.

## Official references

- [Open WebUI RAG](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Open WebUI Knowledge](https://docs.openwebui.com/features/workspace/knowledge/)
- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Ollama embeddings](https://docs.ollama.com/capabilities/embeddings)
- [Ollama embed API](https://docs.ollama.com/api/embed)
- [Chroma server configuration](https://docs.trychroma.com/reference/server-env-vars)
