# Decision 0005: Add a Same-Origin Companion Product Home

Date: 2026-07-18

## Status

Accepted for Phase 2 productization.

## Context

Phase 1 proved the local Ollama, Open WebUI, Chroma, citation, and cached-offline paths. The first
screen remained a generic chat interface: it emphasized a technical model tag, generic assistant
suggestions, and upstream utilities before explaining the ordinary work a nontechnical user could
do. The user requested a complete next phase centered on ease of use and a less AI-styled product.

Open WebUI remains valuable as the authenticated chat, upload, native RAG, and citation authority.
Replacing or forking it would duplicate a mature security and data path. An iframe or second chat
client would add navigation, authentication, accessibility, and maintenance problems. Selector-
based CSS injection would couple this repository to undocumented upstream markup. The legacy
`CUSTOM_NAME` path is also unsuitable because it can retrieve customization data from an external
Open WebUI service, conflicting with the project's fail-closed network posture.

Open WebUI v0.10.2 serves its packaged static directory at `/static`. Its community branding and
attribution remain governed by the upstream license and are not removed or obscured here.

## Decision

Add a small repository-owned static product home at `/static/workbench/index.html`, mounted
read-only at `/app/backend/open_webui/static/workbench`. It uses semantic HTML, local CSS, local
JavaScript, and a local SVG. It makes one optional same-origin request to `/health`, labels that
result only as **interface availability**, and never reads or renders the response body.

The page links to Open WebUI at `/` and its Knowledge route at `/workspace/knowledge`. Open WebUI
remains the only authentication, chat, ingestion, retrieval, and citation implementation. Chroma
remains the only vector store. No service, image, port, network, proxy, API, datastore, or second
authentication layer is added.

The welcome page is deliberately public-safe because `/static` is reachable before login. It has
no user state, prompts, document text, model output, secrets, analytics, telemetry, webfonts, CDN,
remote image, form submission, or external request.

Open WebUI receives supported configuration defaults for task-oriented starter prompts, one pinned
local model, a stable locale, and fewer unused features. Its visible attribution is preserved. The
project-managed default model gets the human label `Workspace`; its immutable technical ID remains
unchanged for administration and verification.

## Consequences

- A nontechnical user gets an intentional entry point without another application backend.
- `make open` can reach the product home after the existing health gate.
- Page load remains compatible with cached-offline operation and the fixed relay.
- The upstream `/static` mount and `/workspace/knowledge` path are pinned-version integration points
  that must be exercised after Open WebUI upgrades.
- `/health` does not prove model readiness, RAG readiness, citations, network isolation, or whole-
  workstation offline state; those proof layers remain separate.
- Full Open WebUI white-labeling, source forking, iframe wrapping, custom-CSS DOM hiding, and a
  second chat/RAG client remain rejected.

## References

- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Open WebUI Models](https://docs.openwebui.com/features/workspace/models/)
- [Open WebUI customization boundary](https://docs.openwebui.com/enterprise/customization/)
- [Open WebUI v0.10.2 license](https://github.com/open-webui/open-webui/blob/v0.10.2/LICENSE)
