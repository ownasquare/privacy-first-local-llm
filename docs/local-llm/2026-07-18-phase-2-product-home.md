# Phase 2 Product-Home Record

Date: 2026-07-18

## Intent

Phase 2 productizes the accepted local stack for ordinary document and drafting work. It adds a
calm, task-oriented **Private Workbench** entry point and reduces avoidable Open WebUI clutter
without duplicating or weakening authentication, model access, RAG, citations, storage, or cached-
offline networking.

## Product changes

- A repository-owned, same-origin page at `/static/workbench/index.html`.
- Direct actions for the main workspace and local document knowledge.
- Three-step guidance: add material, ask a focused question, review the source.
- Narrow interface-availability state from same-origin `/health` only.
- Task-oriented starter prompts and a friendly `Workspace` model label.
- Disabled unused notes, memories, code execution/interpreter, channels, calendar, automations,
  novelty, rating, status, admin-analytics, and ordinary-user voice/call features.
- `make open` and `bin/local-llm open` for exact loopback product entry.

## Affected surfaces

The implementation affects `ui/workbench/`, `compose.yaml`, model provisioning, the privacy audit,
the operations CLI and Makefile, focused tests, operator documentation, and this completion record.
It does not change `compose.offline.yaml`, the offline relay, Chroma schema, RAG ingestion schema,
published ports, networks, image locks, or model locks.

## UI and accessibility states

The source contract requires local-only assets, strict CSP, semantic navigation, a skip link,
polite availability status, 44-pixel controls, visible focus, OS light/dark preference, reduced
motion, and responsive reflow. The live browser pass covered desktop, tablet, and mobile widths in
light and dark modes. The narrowest 375-pixel content viewport had no horizontal overflow and kept
both primary actions at 355 by 49 pixels. Keyboard focus exposed the three-pixel skip-link outline,
and reduced-motion preference was honored. An independent audit caught and closed two P2 issues:
the light accent now exceeds 4.5:1 contrast for small text, and the external SVG defines its own
visible light/dark colors instead of relying on inherited `currentColor`.

## Privacy, cost, and licensing boundaries

The product home is public-safe static content and makes no request except its own assets and
same-origin `/health`. It never renders a health body or user content. “Interface available” is not
a claim that a model answers, RAG works, citations appear, public-IP egress is blocked, the host is
offline, or the deployment is fully private. Open WebUI attribution remains visible; this project
does not claim full white-label customization. Local operation still incurs hardware, electricity,
storage, downloads, and maintenance costs.

## Source-level proof

The settled tree passed:

- `make check`: Ruff lint/format, 184 pytest cases, and strict privacy audit;
- `uv build`: source distribution and wheel;
- base, native-host, cached-offline, NVIDIA, and AMD Compose resolution; and
- `git diff --check`.

## Live runtime proof

The cached-offline stack was recreated after the configuration changes. Authenticated provisioning
read back one active project-managed model and retired the stale row without changing the locked
Ollama artifact. `make status-offline` reported Chroma, Ollama, Open WebUI, and the loopback relay
healthy; only the relay published `127.0.0.1:3000` and `127.0.0.1:11435`. `make health` passed for
Ollama and Open WebUI, and `make verify-offline` accepted the source-current cached verifier and
passed its component checks without a build or pull.

## Browser/citation proof

The companion page rendered without warning/error logs and requested only six loopback resources:
its HTML, CSS, JavaScript, mark, favicon, and same-origin `/health`. Blocking `/health` changed the
bounded state to unavailable; restoring it returned the state to available. The main action opened
Open WebUI and the document action opened Workspace Knowledge.

Open WebUI rendered the title `Private Workbench (Open WebUI)`, selected the friendly `Workspace`
model, showed the four task starters, omitted Notes from the sidebar, and preserved Open WebUI
attribution. An administrator still sees upstream Voice Input/Voice Mode controls even though the
ordinary-user STT/TTS/call defaults are false; this is an upstream administrator-permission/UI
boundary, not a claim that those controls were removed.

The RAG regression used Open WebUI's real Add-text path with the synthetic fixture. The attached
private collection returned the unique marker with one visible source and no `UNKNOWN`. After the
exact source was deleted, a fresh chat returned `UNKNOWN`, no marker, and no source. The temporary
collection, source record, and both synthetic chat records were then deleted through the UI; the
final Knowledge view showed zero collections. This proves active-retrieval removal, not physical
erasure. Direct OS file-picker ingestion remains a separate unclaimed layer.

## Offline network proof

`make verify-offline` independently denied direct public-IP access from both Open WebUI and the
loopback relay before running the cached component verifier. The browser, host OS, LAN, Docker
VM/daemon, native processes, and unrelated containers remain outside that bounded claim.

## Unclaimed proof

- Whole-workstation or LAN isolation.
- Direct browser file-picker upload compatibility.
- Physical erasure of deleted source bytes, chats, browser copies, snapshots, or backups.
- Full isolated restore application.
- Calibrated latency, power, or monetary savings.
- Hosted, production, multi-user, enterprise white-label, or Continue.dev acceptance.
- Complete removal of administrator-only upstream voice controls from Open WebUI's chat chrome.

## Final branch and commit

The settled implementation is committed on local branch `dev` at
`58a41dfadd290dde111f0952de08c7a4679d8c42`. This completion record and the refreshed durable
handoff are committed immediately afterward as documentation closeout. No Git remote or hosted
deployment is configured.

The required home memory-release hook completed successfully at `2026-07-18T10:27:21Z`. It found
no Cypress/MCP candidates and released no Codex process; unrelated project runtime resources were
not touched.
