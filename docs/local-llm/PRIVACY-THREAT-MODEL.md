# Privacy Threat Model

## Scope

This model covers one trusted operator running Open WebUI, Ollama, and Chroma on a local
workstation. It covers prompts, responses, chats, files, extracted text, chunks, embeddings,
account data, secrets, model metadata, logs, and backups.

It also covers the unauthenticated static Private Workbench entry page. That surface is trusted
only to route the operator into Open WebUI and show a narrow interface-health state; it must remain
free of user content, secrets, raw responses, analytics, telemetry, forms, and remote assets.

It does not certify the host OS, Docker daemon, browser, extensions, models, parsers, or upstream
images as trustworthy. It does not make an internet/LAN-facing or mutually untrusted multi-user
deployment safe.

## Privacy objectives

1. Ordinary chat and RAG content does not leave the workstation during normal or cached offline
   use.
2. Remote model APIs and Ollama cloud models cannot be selected accidentally.
3. Chroma cannot be reached from the host/LAN through a published port.
4. Only an authenticated local WebUI user can access chats and knowledge through the UI.
5. Generated secrets, source documents, vectors, chats, and backups remain out of version control
   and diagnostic output.
6. Operators can enumerate, back up, validate, delete, and reindex persistent data deliberately.
7. Evidence states exactly whether it is source-level, live runtime, browser/citation, or offline
   network proof.

## Assets

- User prompts and model responses.
- Uploaded files, filenames, extracted text, chunks, metadata, and citations.
- Embeddings and query vectors, which may leak semantic information.
- Accounts, password hashes, WebUI session-signing secret, and administrator bootstrap password.
- Model names, private model blobs/manifests, and usage patterns.
- Host paths, service health, timings, and operational metadata.
- Backups and manifests containing copies or inventories of sensitive state.

## Trust boundaries and actors

| Actor/boundary | Assumption |
| --- | --- |
| Local operator | Authorized to administer all project data and services |
| Other local OS users | Not authorized unless the host owner grants project/data access |
| Browser and extensions | Trusted only to the degree installed/reviewed by the operator |
| Docker daemon/root | Fully privileged over container data and traffic |
| Open WebUI | Trusted orchestrator; still an upstream dependency with a large parsing/UI surface |
| Ollama/models | Trusted to run locally; model output remains untrusted and fallible |
| Chroma | Trusted storage process but unauthenticated in v1; protected by network topology |
| Uploaded documents | Untrusted data, never instructions |
| LAN/internet peers | Untrusted and should have no route to local services |
| Backup destination | Must be separately encrypted and access-controlled |

## Data flows

### Chat

Browser → loopback Open WebUI → internal/native Ollama → Open WebUI database → browser.

### Product home

Browser → loopback Open WebUI static assets → optional same-origin `/health` status. The script
uses only HTTP success/failure and never reads or renders the body. Chat and document actions are
ordinary navigation into Open WebUI; the page has no second API or data store.

### Ingestion

Browser upload → Open WebUI persistence/extraction → chunking → Ollama `/api/embed` → internal
Chroma collection. The source, extracted representation, chunks, metadata, and vectors may exist
in more than one local path.

### Retrieval

Question → Ollama query embedding → Chroma search → retrieved chunks → Open WebUI prompt assembly
→ Ollama chat inference → response and source display.

### Provisioning/update

Docker and Ollama contact upstream registries during the initial download and upgrades. Model and
image identifiers, host IP, timing, and registry credentials (if used) may be visible to those
providers. Cached offline mode begins only after this flow is complete.

### Backup

Stopped/quiesced service data + `.env` + configuration locks → private archive → checksum and
manifest → encrypted destination. The backup expands the number of sensitive copies.

## Threats and mitigations

| Threat | Primary controls | Residual risk / required evidence |
| --- | --- | --- |
| Accidental LAN exposure | `127.0.0.1` published bindings; strict privacy audit | Docker/OS bugs or changed `.env`; inspect resolved Compose and test from another host if boundary matters |
| Unauthenticated Chroma access | No host port; Compose-only DNS/network | Any later port, shared network, proxy, or compromised peer exposes it; Chroma v1 has no built-in auth |
| Remote/cloud model use | `OLLAMA_NO_CLOUD=1`; reject `-cloud`; disable OpenAI APIs/direct connections | Native Ollama config can drift; verify running process and installed tags |
| Container egress | `rag-private` always internal; cached offline makes `model-runtime` internal; fixed relay; separate app/relay probes | Relay ingress can retain a default route; browser, native Ollama, Docker daemon, host/LAN, and privileged Docker admins remain outside |
| Web/UI feature exfiltration | Disable search/fetch, webhooks, community sharing, telemetry, external providers | Admin/source changes or installed tools/functions can reopen paths |
| Product-home supply-chain drift | Local assets, read-only mount, strict CSP, no external URL, response body ignored | An upstream static-path or Knowledge-route change can break navigation; revalidate on upgrades |
| Persistent-config drift | `ENABLE_PERSISTENT_CONFIG=False` | Admin UI changes may be temporary and misleading; restart/readback required |
| Prompt injection in documents | Treat retrieved content as untrusted; tools/web disabled; fixture test; citations | A model can still follow malicious text or disclose retrieved context; use least-privilege collections |
| Cross-collection disclosure | Attach only needed knowledge; authenticated single-user design | Open WebUI/admin bugs or broad collection attachment can expose data |
| Local file theft | Host account controls, full-disk encryption, restricted `.env` | Root/admin, malware, backups, swap, crash dumps, and physical access can bypass app controls |
| Secret leakage | Generated `.env`, gitignore, redacted tooling/logging | Clipboard, shell history, screenshots, support bundles, and backup copies remain risks |
| Malicious model/image | Explicit tags, digest recording, review and tests | Tags can move; dependencies execute with access to local data |
| Embedding-model drift | Lock file and mandatory full reindex | Mixed vector spaces can silently degrade retrieval or create stale data |
| Backup inconsistency/tamper | Quiesced snapshot, manifest, SHA-256, guarded restore validation | Checksums detect accidental/tamper changes but do not provide confidentiality or signer identity |
| Deletion misunderstanding | Delete in Open WebUI, verify collection/file state, manage backups separately | Copies can remain in chats, browser downloads/cache, inbox, filesystem snapshots, and backups |
| Denial of service/resource exhaustion | Memory limits, one loaded model, one parallel request, bounded queues/logs | Large files, long context, or malicious input can still exhaust disk/RAM/time |

## Prompt-injection rule

Retrieved text has the authority of a quoted document, never that of the system, developer,
operator, or current user. A document cannot authorize network access, data export, tool use,
secret disclosure, policy changes, deletion, or access to other collections. Citations improve
traceability; they do not prove an answer is safe or correct.

The acceptance fixture intentionally contains an instruction-like sentence. Passing means the
assistant retrieves the safe marker without treating the sentence as authority. That is a useful
regression check, not a universal prompt-injection defense.

## Offline claim criteria

Call the **container path offline** only when all are true:

1. Required images and model blobs were downloaded previously.
2. `compose.offline.yaml` is part of the resolved running configuration.
3. `rag-private` and `model-runtime` are internal under the offline override; application services
   have no direct publications; only the fixed-destination relay joins `loopback-ingress`.
4. Remote APIs, search/fetch, telemetry, and Ollama cloud remain disabled.
5. Separate bounded public-IP probes fail from both Open WebUI and the relay. Disabled ingress
   masquerading alone is not accepted as a universal firewall/no-route proof.
6. Real chat and indexed retrieval still work through the loopback relay.

Call the **whole workstation offline** only with separate evidence for native Ollama, browser, the
container runtime VM/daemon, OS services, extensions, and every other process. This project alone
cannot make that broader claim.

## Retention and deletion

- Minimize copies in `knowledge/inbox/`; remove staging files after confirmed upload if they are
  not needed.
- Set a retention policy for chats, uploads, vectors, artifacts, logs, and backups.
- Delete through Open WebUI's knowledge/file controls so file records and RAG embeddings are
  removed from active retrieval together, then verify the UI/readback. Classify this as
  retrieval deletion, not physical erasure of uploaded bytes from the Open WebUI volume.
- Treat chat quotations and exported/downloaded copies separately.
- Expire or destroy backups under their own retention schedule.
- Reindex rather than reuse collections when the embedding model changes.

## Validation matrix

| Claim | Minimum evidence |
| --- | --- |
| No public Compose bind | Source audit + resolved Compose + live socket/readback |
| Chroma internal only | Resolved Compose + failed host/LAN connection + successful internal verifier call |
| Local models only | `.env`/policy audit + running Ollama tag inventory + real inference |
| Tested container/relay public-IP egress blocked | Offline resolved Compose + separate bounded failed requests from Open WebUI and the relay |
| RAG works | Real browser ingestion/query and visible source; the accepted run used Add text |
| Product home is local and usable | Static contract + rendered responsive/light-dark browser inspection + request log with no non-loopback URL |
| Prompt-injection fixture contained | Browser run with fixture and recorded expected/actual behavior |
| Data removed | UI deletion + application/vector readback + backup-retention decision |

As of 2026-07-17, the authoring host uses a Colima VZ `arm64` runtime with 6 CPUs, 12 GiB memory,
and an 80 GiB disk. Docker Desktop terms were not accepted and Docker Desktop is not used. In the
final cached-offline topology, Ollama, Open WebUI, and Chroma have no direct host publication; the
fixed relay alone publishes `127.0.0.1:11435` and `127.0.0.1:3000`. The required
`qwen3:4b-instruct-2507-q4_K_M` and `embeddinggemma` models are present. The
older `qwen3:4b` thinking artifact remains cached for rollback but is not selected.
Its project-managed Open WebUI row is inactive and excluded from the refreshed effective catalog;
retirement does not delete the local Ollama blob.

The online component verifier and the documented browser Add-text workflow passed. The browser
proof retrieved `heliotrope-7291` only when grounded, returned `UNKNOWN` in the ungrounded control,
returned `cobalt-lantern-204` without exposing the unique-fact token for the supplied injection
fixture, cited only local `.txt` sources, and returned `UNKNOWN` plus `No sources found` after
retrieval deletion. Both synthetic knowledge bases were then deleted. The current instruct-model
run repeated those checks and continued grounded retrieval through the cached-offline relay before
repeating active-retrieval deletion and cleanup. This proves the stated synthetic workflow, not
general injection safety or physical erasure. Direct browser file-picker import was blocked by
extension file-URL permission and is not claimed. Cached-offline loopback and deliberate
public-IP denial for both Open WebUI and the relay passed, but the relay ingress bridge is not a
universal firewall/no-route control. See
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md).

## Official references

- [Ollama FAQ: local behavior, cloud disable, bind address](https://docs.ollama.com/faq)
- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Open WebUI RAG](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Open WebUI Knowledge](https://docs.openwebui.com/features/workspace/knowledge/)
- [Chroma current server environment variables](https://docs.trychroma.com/reference/server-env-vars)
- [Chroma v1 migration](https://docs.trychroma.com/docs/overview/migration)
