# Extending the workbench

The project is designed to be changed, but privacy boundaries and proof layers are part of the
public contract. Start with the smallest existing extension point instead of adding a parallel
system.

## Extension map

| Change | Primary files | Required proof |
| --- | --- | --- |
| Chat or embedding model | `.env.example`, `config/models.lock.yaml`, Compose config | unit/contract tests, model inventory, live verifier |
| Context, token, or memory limits | `.env.example`, Compose environment, model provisioning | source checks, live latency/memory observation |
| Document retrieval settings | Compose Open WebUI environment, `RAG-DESIGN.md` | reindex plan, browser citations, deletion check |
| Companion UI | `ui/workbench/` | UI contract tests, desktop/tablet/mobile, light/dark, keyboard |
| Operations command | `src/local_llm_ops/`, `bin/local-llm`, `Makefile` | unit tests, redaction review, help text |
| Runtime mode | `compose*.yaml` | rendered Compose contracts, health, verifier, network boundary |
| Continue integration | `.continue/`, `.continueignore`, `CONTINUE.md` | local provider readback and bounded egress observation |
| Backup format | `backup.py`, backup docs | traversal/symlink tests, checksum, independent restore |

## Change a model

1. Pin the exact tag and digest in `config/models.lock.yaml`.
2. Update the non-secret default in `.env.example`.
3. Keep chat and embedding roles separate.
4. Review the model's license and redistribution terms.
5. Update the model inventory and changelog.
6. Run source checks and the live verifier.
7. Exercise one ordinary chat and the browser citation fixture.

Changing the embedding model creates a new vector space. Reindex all affected document collections;
never mix embeddings from the old and new model.

## Tune document retrieval

Open WebUI owns ingestion, chunking, retrieval, prompt assembly, and citations. Chroma is its
configured vector backend. Do not add a second document database or custom retrieval client for a
small tuning change.

Document:

- chunk size and overlap;
- embedding model identity;
- collection migration/reindex behavior;
- deletion and backup effects;
- the citation acceptance result.

Then update [RAG design](RAG-DESIGN.md).

## Improve the companion UI

The Private Workbench is a same-origin static launcher, not a second chat or upload application.
Keep the two core tasks prominent:

1. start a chat;
2. work with documents.

Secondary technical, privacy, and cost guidance should use progressive disclosure or accessible
info controls. Preserve:

- local assets only;
- the Content Security Policy;
- keyboard focus and a skip link;
- light and dark color schemes;
- reduced-motion behavior;
- 44-pixel minimum interactive targets;
- honest language about local limits.

Run:

```bash
uv run pytest -q tests/contract/test_workbench_ui_contract.py
```

Then inspect the real page at desktop, tablet, and mobile sizes, in light and dark mode, with a
clean console. Exercise each changed control with a keyboard.

## Add a CLI command

1. Put reusable behavior in a focused module under `src/local_llm_ops/`.
2. Route it through `cli.py`.
3. Add a concise `Makefile` target only when it is a stable operator workflow.
4. Keep output bounded and redaction-safe.
5. Reject non-loopback destinations before sending credentials or data.
6. Add unit tests for failure shapes and secret-free errors.

Never print `.env`, tokens, passwords, prompts, documents, embeddings, raw HTTP bodies, or
unbounded logs.

## Add a runtime mode

Prefer a small Compose override over duplicating the base file. Preserve:

- IPv4 loopback host publications;
- no Chroma host port;
- fixed image versions and model tags;
- explicit health checks;
- memory/resource limits;
- a clear online versus cached-offline boundary.

Add contract tests that render the base plus every supported override. A container health check is
not proof of GPU use, model correctness, RAG citations, or network isolation.

## Changes that require an architecture decision

Create an ADR under `docs/local-llm/decisions/` and update the threat model before adding:

- a hosted or cloud model provider;
- web search or a documentation crawler;
- a second RAG pipeline or vector store;
- a new host/LAN publication;
- telemetry, analytics, or crash reporting;
- multi-user remote access;
- a new extension with repository indexing;
- automatic upload, sync, or external backup.

The ADR must name the data sent, destination, authentication, retention, failure behavior,
operator controls, migration path, and proof required.

## Definition of done

A change is ready when:

- the smallest relevant tests pass;
- `make check` passes;
- all supported Compose combinations still render;
- affected live behavior is exercised;
- privacy, cost, migration, and retention effects are documented;
- public docs contain no credentials or personal workstation paths;
- the changelog explains the user-visible effect;
- local, browser, offline-network, and external proof remain labeled separately.
