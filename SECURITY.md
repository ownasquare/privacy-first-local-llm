# Security Policy

## Scope and security posture

This project is designed for a single trusted operator on a trusted local host. It is not a
multi-tenant, internet-facing service and must not be treated as one without a separate gateway,
identity, authorization, TLS, rate-limit, monitoring, and security review.

The default controls are defense in depth:

- Open WebUI and container Ollama bind to loopback only.
- Chroma is not published to the host. Current Chroma v1 has no built-in authentication
  implementation, so network isolation is mandatory.
- Open WebUI authentication is enabled and signup is disabled.
- OpenAI-compatible remote APIs, direct browser connections, web search/fetch, user webhooks,
  community sharing, admin chat access/export, telemetry, and update checks are disabled.
- Ollama cloud features are disabled and `-cloud` model tags are rejected by the project privacy
  audit.
- The offline override removes container egress after provisioning.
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

Never change `BIND_ADDRESS` to `0.0.0.0`, publish Chroma, or create a tunnel as a convenience
fix. Add an authenticated, TLS-terminating gateway and perform a new threat assessment first.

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
- run source-level, live runtime, and browser/citation acceptance separately;
- never silently reuse an old Chroma index after changing the embedding model.

Version tags improve repeatability but are weaker than immutable digests. See
[Model inventory](docs/local-llm/MODEL-INVENTORY.md).

## Network controls

`OFFLINE_MODE=True`, `HF_HUB_OFFLINE=1`, disabled web features, and `OLLAMA_NO_CLOUD=1` are useful
application controls. They are not equivalent to a network policy. `rag-private` is always
internal, isolating Chroma from ordinary egress. The cached offline Compose override is the stronger
container boundary because it also makes `model-runtime` internal after provisioning.

Native macOS Ollama is outside that container-only boundary. Open WebUI reaches it through
`host.docker.internal`; the Ollama bind address and macOS firewall must be reviewed independently.
Do not claim offline operation until an external connection test or firewall evidence covers the
native process as well as the containers.

## Security validation

Use the repository-owned interfaces; inspect help before assuming flags:

```bash
bin/local-llm --help
bin/local-llm doctor
bin/local-llm privacy --strict
make help
```

The strict privacy audit is source/configuration evidence only. Live service checks and the
manual browser/citation flow remain separate acceptance layers. See
[Testing](docs/local-llm/TESTING.md).

## Vulnerability reporting

For a vulnerability in this project, stop affected services, preserve only redacted evidence,
and report the exact file/version, reproduction steps, impact, and proposed containment to the
repository owner through a private channel. Do not open a public report containing documents,
prompts, `.env`, chat records, model metadata, backup manifests, or host details.

For an upstream vulnerability, also use the vendor's official security channel:

- [Open WebUI security policy](https://github.com/open-webui/open-webui/security/policy)
- [Ollama security policy](https://github.com/ollama/ollama/security/policy)
- [Chroma security policy](https://github.com/chroma-core/chroma/security/policy)

Do not claim remediation complete until the updated source/configuration passes, the affected
runtime is rebuilt, and the relevant browser path is retested.
