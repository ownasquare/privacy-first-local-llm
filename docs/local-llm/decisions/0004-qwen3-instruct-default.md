# Decision 0004: Use the Explicit Qwen3 4B Instruct Artifact

Date: 2026-07-17

## Status

Accepted. This supersedes only the chat-model selection in Decision 0003; the embedding and
container-version decisions remain unchanged.

## Context

The configured `qwen3:4b` tag resolved to the Qwen3-4B-Thinking-2507 Q4_K_M artifact. Its content
digest matched the registry's explicit thinking tag, and browser chat exposed long reasoning even
though the private Open WebUI record stored `think=false`. Source inspection proved Open WebUI
sent the value as the top-level Ollama field, so the failure was model identity rather than request
mapping, streaming, or record drift.

The thinking artifact spends local CPU time and the bounded output budget on reasoning, delays the
visible answer, and exposes a reasoning trace that is undesirable for the default chat/RAG UX.

## Decision

Use `qwen3:4b-instruct-2507-q4_K_M` as `CHAT_MODEL`. The full version/quantization tag is preferred
over `qwen3:4b-instruct` so the intended artifact is reviewable. Record the full observed digest
and exact byte size after the real local pull.

Keep the managed `think=false` and `max_tokens=512` parameters. The former is redundant for an
instruct-only artifact but remains a fail-closed request control; the latter bounds local response
latency and resource use. Keep normal browser streaming.

## Consequences

- The selected steady-state model size and quantization remain approximately the same.
- Direct answers should avoid structured or tagged reasoning and use the bounded budget for visible
  content.
- The thinking artifact remains cached during the rollback window but is not selected by default.
- The embedding identity does not change, so no vector reindex is required solely for this switch.
- All prior browser/RAG evidence remains historical evidence for the old digest. The instruct tag
  requires fresh browser/RAG revalidation before that layer is called passed.
