# Open WebUI Model-Access Provisioning

## Outcome

Open WebUI v0.10.2 enforces per-model access when `BYPASS_ADMIN_ACCESS_CONTROL=False`. A native
Ollama model may appear in `/api/models` but chat still fails with `Model not found` until a
workspace model record with the same ID is owned by the signed-in administrator. Startup now
provisions that record automatically without weakening the access-control setting.

## Later model-identity correction

The provisioning path correctly stored `think=false`, and Open WebUI correctly mapped it to the
top-level Ollama request field. Subsequent browser evidence nevertheless exposed long reasoning
because the generic `qwen3:4b` tag resolved to Qwen3-4B-Thinking-2507, an artifact that supports
only thinking mode. The project therefore migrated its selected default to the explicit
`qwen3:4b-instruct-2507-q4_K_M` non-thinking artifact. The managed parameter remains as defense in
depth, but model identity—not streaming or access-record drift—is the effective control. Original
live counts in this record describe the historical thinking-tag row; the migration completion
record owns the new instruct row and direct-output evidence.

## Later stale-routing correction

The first instruct migration provisioned the new exact row but left the earlier project-managed
`qwen3:4b` native override active. Open WebUI had no configured default, so a fresh browser chat
could still select the old thinking tag even though direct Ollama verification correctly targeted
the new instruct tag.

Provisioning now discovers native override rows through `/api/v1/models/base` and custom rows
through the paginated `/api/v1/models/list` endpoint. It soft-disables only stale rows that retain
this project's management marker and still prove administrator ownership, native shape, and empty
access grants. It never deletes the corresponding Ollama blob. Compose and the live reconciler set
the selected `CHAT_MODEL` as Open WebUI's default. Success requires a refreshed authenticated
`/api/models` catalog containing every selected ID and excluding every retired ID.

The pinned `qwen3:4b` resolves to a thinking-capable Qwen3 variant under the selected Ollama
runtime. An empty model-parameter record spent a trivial request on hidden thinking without
visible answer content. The managed record therefore also sets `think=false` and
`max_tokens=512`, which Open WebUI v0.10.2 maps to Ollama's root `think` field and bounded
`num_predict` option.

A follow-up browser sample initially appeared empty while the model was still generating. A timed
proof showed this CPU-bound stream needed roughly 29 seconds and produced about 470 tokens. The
browser expects Open WebUI's streaming contract, so a briefly tested non-stream override was
removed. The final managed configuration keeps normal streaming and only enforces the thinking and
token-bound defaults.

Open WebUI also treats missing model capabilities as its broad default capability set. In the
pinned frontend this enables built-in tools and several unrelated remote or execution surfaces,
and the resulting tool schema added roughly 4,488 tokens to a simple request on the 4B CPU model.
The managed record now declares an explicit privacy/RAG profile instead: file upload/context,
citations, and status updates are enabled; vision, web search, image generation, code interpreter,
terminal, built-in tools, and usage reporting are disabled. `usage=false` is intentional so this
local profile fails closed instead of inheriting a version-dependent default.

## Changed surfaces

- `src/local_llm_ops/webui.py`: bounded loopback-only API client with inherited proxies and
  redirects disabled, sanitized failures, exact record lookup, idempotent private model creation,
  ownership-aware managed-default reconciliation, stale-row retirement, default-model routing,
  and effective-catalog readback.
- `src/local_llm_ops/cli.py`: `provision-models` command that loads only the required protected
  administrator values and `CHAT_MODEL` from the deterministic local configuration.
- `Makefile`: every supported `up`, host, offline, NVIDIA, and AMD target provisions after Compose
  health succeeds.
- `tests/unit/test_webui.py`, `tests/unit/test_cli.py`, and
  `tests/contract/test_compose_contract.py`: creation, idempotence, loopback enforcement,
  exact capability reconciliation, redaction, admin-role, access-control, mutation readback,
  pagination, stale retirement, default routing, effective-catalog exclusion, and startup-order
  contracts.
- `docs/local-llm/QUICKSTART.md` and `docs/local-llm/OPERATIONS.md`: startup and recovery behavior.

The created payload uses the configured chat model ID as the workspace record ID, leaves
`base_model_id` null to match Open WebUI's native-model override path, sets `is_active=true`, and
uses an empty access-grant list. Its metadata includes the project-management marker, and its
explicit capability profile enables only local file/RAG and response-status features while
disabling unrelated remote, tool, execution, and usage features. Its parameters include
`think=false` and `max_tokens=512`. The embedding model is not registered as a chat model.
Reconciliation preserves unrelated metadata and parameters, replaces capabilities with the exact
allowlist, and removes the obsolete project-managed non-stream override if it was written during
the corrected diagnosis, restoring the normal browser streaming contract. Mutation responses are
not trusted as completion evidence: a fresh GET must prove the full private administrator-owned
record. Bearer-token validation and fixed failure messages prevent request-construction, opener,
protocol, context-manager, or response-read exceptions from echoing credentials, URLs, tokens, or
bodies. The redaction boundary converts every ordinary `Exception` to a fixed
`WebUIProvisionError` after preserving the specific safe HTTP-status handling; it deliberately
does not intercept `BaseException` control-flow signals.

## Validation evidence

- **Validation Environment:** Local macOS authoring host, pinned Open WebUI v0.10.2 container on
  loopback port 3000.
- **Validation Scope:** Focused Python unit/contract suite plus final reconcile/idempotence
  loopback invocations against the healthy running WebUI.
- **Data Integrity Classification:** Real local Open WebUI account/database for the live
  idempotence check; synthetic fake HTTP responses for unit-level failure and redaction cases.
- **Mock/Fixture Usage:** Fake responses are limited to unit tests. The live command used the real
  local service and retained only created/updated/existing counts.
- **Production Validation Status:** Not applicable; this project is intentionally local-only and
  no hosted or production service was contacted.
- **Localhost Validation Integrity:** Real for authentication, exact post-mutation record
  readback, refreshed effective-catalog exclusion, and parent-owned browser acceptance.
- **Warning/Issue Triage:** The initial list-based lookup missed native-model override rows and was
  fixed to use the exact `/api/v1/models/model?id=...` endpoint. The live empty-parameter record
  also produced hidden thinking without visible content; managed non-thinking and bounded-token
  defaults were added and read back. An initial streaming sample was taken before the timed
  completion and led to a temporary non-stream experiment; the longer proof corrected that
  diagnosis, and the experiment was removed. A later frontend-source inspection showed null model
  capabilities were falling back to the broad default set and adding a roughly 4,488-token tool
  prompt; the explicit privacy/RAG profile now prevents that fallback. Native-row discovery,
  stale-row retirement, default routing, and sanitized failure handling were then hardened and
  independently re-reviewed. Status: `fixed_now`; the parent browser run selected the instruct
  ID and passed without visible reasoning.
- **Warning Suppression Status:** `not_suppressed`.

Focused validation result: `56 passed`. Final live reconciliation reported
`created=0 updated=0 existing=1 retired=1`. Independent database readback showed the instruct row
active/private/native and the old project row inactive/private/native. The authenticated refreshed
effective catalog contained the instruct ID and excluded the retired ID, while Ollama retained
both blobs. This proves idempotent private access, deterministic default routing, and stale-row
retirement without exposing credentials, tokens, or raw response bodies.

The complete source gate also passed: Ruff lint, Ruff formatting, `158` pytest checks, and the
strict local-only privacy audit. Online `make verify` targeted the instruct tag with
`reasoning_output=absent`; the later cached-offline startup kept every service healthy and repeated
automatic provisioning successfully.

## Branch and commit state

Implementation was prepared on the existing `dev` working tree and intentionally left uncommitted
for the root project owner to validate and include in the larger coordinated commit. No deploy,
hosted-dev action, or remote push was performed by this bounded subtask.

## Follow-up boundary

The provisioning client proves access-record readiness, not model generation quality, citation
display, prompt-injection resistance, document deletion, cached-offline chat, or container egress
denial. Those distinct layers passed separately in
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md).
