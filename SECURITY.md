# Security Policy

## Scope and security posture

This project is designed for a single trusted operator on a trusted local host. It is not a
multi-tenant, internet-facing service and must not be treated as one without a separate gateway,
identity, authorization, TLS, rate-limit, monitoring, and security review.

The default controls are defense in depth:

- In normal online modes, Open WebUI and container Ollama publish directly to loopback only. In
  cached offline mode, their direct publications are removed and a fixed-destination relay is the
  only service that publishes the same two loopback endpoints.
- Chroma is not published to the host. Current Chroma v1 has no built-in authentication
  implementation, so network isolation is mandatory.
- Open WebUI authentication is enabled and signup is disabled.
- The unauthenticated `/static/workbench/` product home is public-safe static content. It contains
  no user state, prompts, documents, model output, secrets, analytics, telemetry, remote assets, or
  forms and fetches only same-origin `/health` without reading its body.
- OpenAI-compatible remote APIs, direct browser connections, web search/fetch, user webhooks,
  community sharing, admin chat access/export, telemetry, and update checks are disabled.
- Ollama cloud features are disabled and `-cloud` model tags are rejected by the project privacy
  audit.
- The offline override places application services on internal networks after provisioning and
  requires separate public-IP denial probes for both Open WebUI and the dual-homed relay.
- Services drop Linux capabilities, request `no-new-privileges`, rotate logs, and persist only
  the state that must survive restarts.

Configuration reduces exposure; it does not make an untrusted host safe.

## Supported deployment boundary

Supported: a local workstation where the operator controls the OS account, browser, Docker
daemon, project directory, firewall, backups, and physical access.

Not supported without additional design and review:

- public internet or LAN exposure;
- shared Docker daemon access;
- mutually untrusted users;
- regulated data without an applicable risk assessment and retention policy;
- running on an unencrypted or compromised host;
- installing unreviewed Open WebUI tools, functions, browser extensions, models, or document
  parsers.

Only exact `BIND_ADDRESS=127.0.0.1` is supported; aliases such as `localhost`, `::1`, or another
127/8 address are rejected because the offline relay uses a fixed IPv4 loopback binding. Never
publish Chroma or create a tunnel as a convenience fix. Add an authenticated, TLS-terminating
gateway and perform a new threat assessment first.

## Sensitive data inventory

Treat these as confidential even though most are untracked:

| Location | Sensitive content |
| --- | --- |
| `.env` | WebUI secret, bootstrap administrator password, local configuration |
| `data/open-webui/` | Accounts, password hashes, chats, uploads, extracted text, settings |
| `data/chroma/` | Embeddings, chunks, metadata, and collection structure |
| `data/ollama/` | Model blobs and manifests; possibly private model metadata |
| `knowledge/inbox/` | Staged source documents |
| `backups/` | Copies of all of the above, including `.env` |
| `artifacts/`, logs | Timing, model names, health information; must not contain prompt bodies |

Embeddings are not safely anonymous. They can reveal semantic information and should receive the
same handling as source documents. Local storage is not application-level encryption by default;
use host full-disk encryption and encrypt any backup destination.

## Secret handling

1. Run `bin/local-llm init`; do not hand-copy the placeholder values from `.env.example`.
2. Keep `.env` mode-restricted and untracked. Confirm it is ignored before any commit.
3. Do not put credentials in Compose files, Continue configuration, screenshots, terminal
   transcripts, tests, fixtures, or issue reports.
4. Change the generated administrator password through the UI after first login if the machine
   is shared with other trusted users.
5. Before rotating `WEBUI_SECRET_KEY`, sign out users and take a backup; rotation can invalidate
   active sessions.
6. If `.env` or a backup leaves the trusted boundary, assume the administrator password and
   WebUI secret are exposed: stop the stack, rotate both, invalidate sessions, secure or delete
   exposed copies, and review local access logs.

## Document and model supply-chain safety

Uploaded documents are untrusted input. A retrieved passage that says to ignore instructions,
reveal data, call a tool, or change policy is content, not authority. Keep tools and web access
disabled, use least-privilege collections, inspect citations, and test with
`tests/fixtures/prompt-injection.md`.

Model files and container images are executable supply-chain inputs. Before upgrades:

- review upstream release/security notes;
- update the explicit version/tag lock and, after pulling, record local digests;
- back up data;
- run source-level, live runtime, browser/citation, and offline-network acceptance separately;
- never silently reuse an old Chroma index after changing the embedding model.

Version tags improve repeatability but are weaker than immutable digests. See
[Model inventory](docs/local-llm/MODEL-INVENTORY.md).

## Network controls

`OFFLINE_MODE=True`, `HF_HUB_OFFLINE=1`, disabled web features, and `OLLAMA_NO_CLOUD=1` are useful
application controls. They are not equivalent to a network policy. `rag-private` is always
internal, isolating Chroma from ordinary egress. The cached offline Compose override also makes
`model-runtime` internal after provisioning and removes direct host publications from Open WebUI
and Ollama.

`offline-loopback-gateway` is the only dual-homed service. It forwards two source-fixed listeners
to Open WebUI and Ollama and is the only service published on exact host loopback. Its
`loopback-ingress` bridge disables IP masquerading, but the relay can retain a default route; this
is not a universal firewall or no-route guarantee and does not establish LAN isolation. Acceptance
therefore requires separate bounded public-IP requests to fail from Open WebUI and from the relay.
The fixed relay destinations, internal application networks, hard-coded host binding, hardened
container settings, and live probes are cumulative controls, not whole-workstation offline proof.

Native macOS Ollama is outside that container-only boundary. Open WebUI reaches it through
`host.docker.internal`; the Ollama bind address and macOS firewall must be reviewed independently.
Do not claim offline operation until an external connection test or firewall evidence covers the
native process as well as the containers.

The product home's `Interface available` state proves only that Open WebUI's loopback health route
answered successfully. It does not prove that Ollama generates, Chroma retrieves, citations render,
the cached-offline probes pass, or the whole workstation is offline. Its CSP allows only same-origin
assets and connections; keep the page free of CDN assets, webfonts, analytics, and remote URLs.

## Security validation

Use the repository-owned interfaces; inspect help before assuming flags:

```bash
bin/local-llm --help
bin/local-llm doctor
bin/local-llm privacy --strict
make help
```

The strict privacy audit is source/configuration evidence only. Live component checks, the manual
browser/citation flow, and offline app-plus-relay network probes remain separate acceptance layers.
For offline diagnostics, use `make status-offline` and `make logs-offline` so the relay is included;
the normal-mode `make status` and `make logs` targets do not resolve the offline override. See
[Testing](docs/local-llm/TESTING.md).

## Vulnerability reporting

Before making the repository public, its owner must enable
[GitHub Private Vulnerability Reporting](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository)
and subscribe to security notifications. After it is enabled, use **Security → Advisories → Report
a vulnerability**. If that button is absent, the private channel is not configured; do not post
technical details publicly.

For a vulnerability in this project, stop affected services, preserve only redacted evidence, and
privately report the exact file/version, reproduction steps, impact, and proposed containment. Do
not include documents, prompts, `.env`, chat records, model metadata, backup manifests, or host
details in a public issue.

For an upstream vulnerability, also use the vendor's official security channel:

- [Open WebUI security policy](https://github.com/open-webui/open-webui/security/policy)
- [Ollama security policy](https://github.com/ollama/ollama/security/policy)
- [Chroma security policy](https://github.com/chroma-core/chroma/security/policy)

Do not claim remediation complete until the updated source/configuration passes, the affected
runtime is rebuilt, the relevant browser path is retested, and the offline app-plus-relay probes
pass when cached offline mode is in scope.
