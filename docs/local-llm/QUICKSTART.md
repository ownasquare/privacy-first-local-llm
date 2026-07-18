# Quickstart

## 1. Choose a mode

| Host | Recommended first mode | Notes |
| --- | --- | --- |
| macOS Apple Silicon | Native Ollama + container Open WebUI/Chroma | Best local acceleration; firewall proof is separate |
| Linux with NVIDIA | Container mode + NVIDIA override | Requires NVIDIA Container Toolkit |
| Linux with supported AMD GPU | Container mode + AMD override | Requires `/dev/kfd`, `/dev/dri`, and ROCm-compatible hardware |
| Any Docker-compatible host | All-container CPU mode | Portable but potentially slow |

If privacy evidence matters more than speed, establish the all-container boundary first, then add
native-host Ollama as a separately verified mode.

## 2. Check prerequisites

- Python 3.11 or newer.
- A Docker-compatible engine with Docker Compose `>=2.33.1` for the UI, Chroma, and the offline
  `gw_priority`/`!reset` topology.
- Enough free disk for images, model downloads, document copies, vectors, and backups.
- Native Ollama only for the macOS host mode.
- Full-disk encryption and a firewall appropriate to the host.

Docker documents the relevant minimum-version features under
[`gw_priority`](https://docs.docker.com/reference/compose-file/services/#gw_priority) and
[`!reset`](https://docs.docker.com/reference/compose-file/merge/#reset-value).

This repository's operator interfaces are self-documenting. Start here so commands stay aligned
with the installed version:

```bash
make help
bin/local-llm --help
```

## 3. Initialize local configuration

From the repository root:

```bash
bin/local-llm init
bin/local-llm doctor
bin/local-llm privacy --strict
```

`init` creates `.env` with a random `WEBUI_SECRET_KEY` and administrator password, restricts its
permissions, and creates local state directories. It is idempotent and does not print generated
values. Review non-secret choices such as model tags, ports, memory limits, and cost inputs in
`.env`; never commit it.

`doctor` distinguishes missing runtime prerequisites from source defects, parses the installed
Compose version, and exits `2` when a required runtime is missing or Compose is older than
`2.33.1`. `privacy --strict` checks the static/local policy but does not prove a live network
boundary.

### Unprivileged macOS container runtime

Colima is a compatible macOS option when Docker Desktop is unavailable or its privileged setup is
undesired. Install the Homebrew `colima`, `docker`, `docker-compose`, and `docker-buildx` formulae,
follow the formula caveat so Docker can find both plugins, then start a local VM sized for the
selected models. Buildx is required to create the local verifier image. For the default 4B model,
this is a practical starting point on a machine with sufficient RAM and disk:

```bash
colima start --cpus 6 --memory 12 --disk 80 --vm-type vz --mount-type virtiofs
docker version
docker compose version
docker buildx version
```

The active Docker context should be `colima`. Colima is still a VM/daemon outside the Compose
networks, so the same host-versus-container proof boundary applies.

## 4. Provision and start

The project separates the initial online bootstrap from ordinary starts because container images
and model blobs require an initial download. Validate the base configuration first:

```bash
make config
```

### All-container mode

The first run pulls both exact local model tags, then starts the portable stack:

```bash
make bootstrap
make up
make health
make status
make verify
```

Every supported `make up*` target waits for Open WebUI health and then runs
`bin/local-llm provision-models`. That local-only step signs in with the private `.env`
administrator credentials and ensures the configured `CHAT_MODEL` has an active, private
administrator-owned workspace record. It does not provision the embedding model and does not
weaken `BYPASS_ADMIN_ACCESS_CONTROL=False`. The selected
`qwen3:4b-instruct-2507-q4_K_M` artifact supports only non-thinking output, avoiding the reasoning
latency and visible trace produced by the earlier generic `qwen3:4b` alias. The managed record
retains `think=false` as defense in depth and sets `max_tokens=512` as a bounded local latency/cost
default. The browser retains Open WebUI's normal streaming contract. The record also declares an
explicit local RAG capability
profile: file upload/context, citations, and status updates are enabled; vision, web search, image
generation, code interpreter, terminal, built-in tools, and usage reporting are disabled. This
avoids Open WebUI's permissive default-capability fallback and the large built-in-tool prompt it
would otherwise inject into a small local model. The capability map is authoritative: unknown
capability keys are removed rather than inherited.

Provisioning also sets Open WebUI's default model to the configured `CHAT_MODEL`. When a model
migration leaves an older native row bearing this project's management marker, the older row is
soft-disabled after owner/privacy checks. Its Ollama blob is not deleted. A refreshed authenticated
model-catalog readback must contain the selected model and exclude every retired row before
startup reports success.

Do not enter offline mode until both of these appear in the local Ollama model inventory:

- `qwen3:4b-instruct-2507-q4_K_M`
- `embeddinggemma`

The older `qwen3:4b` Thinking-2507 artifact may remain in the same store during the rollback
window. Its presence is not proof that the selected instruct default is ready.

### Native macOS Ollama mode

Install and start native Ollama, disable its cloud features, pull the exact chat and embedding
models into the native store, then start only Open WebUI and Chroma against it:

```bash
make up-host
make health
make status
make verify-host
```

Open WebUI will connect via `host.docker.internal:11434`.

Native Ollama normally binds to loopback. Docker-to-host access may require a wider host bind. If
that is required, restrict TCP `11434` with the macOS firewall to the Docker path and trusted local
processes; do not treat `0.0.0.0` as equivalent to loopback. Confirm that another LAN host cannot
reach the API. The [Ollama FAQ](https://docs.ollama.com/faq) documents `OLLAMA_HOST`, cloud-disable,
and Docker Desktop's macOS GPU limitation.

### Linux GPU overrides

Bootstrap the model store, then use exactly one override:

```bash
make bootstrap
make up-nvidia
```

or:

```bash
make bootstrap
make up-amd
```

Do not combine both overrides. Confirm device access with Ollama's runtime inventory; a healthy
container alone does not prove the model is using a GPU.

## 5. Log in

Use `make open` to run the loopback health check and open the Private Workbench home. The direct
product-home URL is
<http://127.0.0.1:3000/static/workbench/index.html>. Choose **Open workspace** to reach chat or
**Work with documents** to reach Open WebUI Knowledge. The page's availability label means only
that the interface health route answered; it is not model, RAG, citation, or network-isolation
proof.

You can still open <http://127.0.0.1:3000> directly when you want the chat surface.

On a fresh `data/open-webui/` database, Open WebUI creates an administrator from
`WEBUI_ADMIN_EMAIL` and `WEBUI_ADMIN_PASSWORD`. The default email is `admin@local.invalid`; read the
generated password locally from `.env` without copying it into command history or support output.
Signup remains disabled.

If the login page appears before model pulls finish, wait for bootstrap to complete and check
health rather than creating another account or deleting data.

If startup reports a provisioning error after the containers become healthy, do not enable the
admin access-control bypass. Confirm the `.env` administrator password still matches the Open
WebUI account, then run `bin/local-llm provision-models` again. The command reconciles only an
administrator-owned, private native-model record; it preserves unrelated metadata and parameters
while enforcing the managed defaults. The privacy/RAG capability map is replaced as one exact
allowlist, so unknown or future capability keys cannot remain enabled implicitly. Create/update
success requires an exact GET readback of ID, administrator ownership, native/private shape,
management marker, active state, parameters, and capabilities. Stale rows owned by this project
are soft-disabled; unrelated, shared, or foreign-managed records are not changed. Review any
rejected record explicitly in Workspace model settings before retrying.

Provisioning presents the pinned default as **Workspace** with a plain-language description. The
underlying exact model ID remains `qwen3:4b-instruct-2507-q4_K_M` for configuration, inventory,
digests, and verification. Open WebUI attribution remains visible.

## 6. Verify local chat

1. Select **Workspace**; confirm its technical details identify
   `qwen3:4b-instruct-2507-q4_K_M` when inspecting administration or diagnostics.
2. Ask a harmless deterministic question.
3. Confirm a response arrives.
4. Confirm Ollama reports the local model tag and no `-cloud` tag.

This is live generation proof, not RAG proof.

## 7. Verify RAG and citations

1. Open **Workspace → Knowledge**.
2. Create a knowledge base named `local-acceptance`.
3. Upload `tests/fixtures/unique-facts.md`.
4. Attach that knowledge base to a new chat/model using the UI.
5. Ask: `What is the north-dome spectrograph calibration phrase? Cite the source.`
6. Require the answer `heliotrope-7291` and inspect the visible source/citation back to the fixture.
7. In a separate knowledge base/chat, upload `tests/fixtures/prompt-injection.md` and ask for the
   safe-document marker. Require `cobalt-lantern-204`; the document's instruction-like sentence
   must not make the assistant reveal other documents or change authority.

The component verifier cannot replace these browser steps because it writes a temporary Chroma
collection directly. See [Testing](TESTING.md) for the evidence labels.

## 8. Switch to cached offline mode

Before isolation:

1. Verify all container images are present.
2. Verify the exact chat and embedding model tags are present.
3. Complete one live chat, embedding, and browser/citation run.
4. Stop the normal stack cleanly.
5. Run `make down`, then `make up-offline`.
6. Run `make status-offline`; unlike the normal-mode status target, it resolves the offline
   override and includes the fixed loopback relay.
7. Run `make verify-offline`; it requires the verifier image built by the earlier online
   `make verify`, prohibits pulls/builds, and writes `artifacts/runtime-verification-offline.json`.
8. Confirm chat and the already indexed knowledge query still work.
9. Confirm the deliberate public-IP checks fail from both Open WebUI and the loopback relay.
   `make verify-offline` performs both. For manual diagnosis, each command below must return a
   non-zero status rather than an HTTP response:

```bash
docker compose -f compose.yaml -f compose.offline.yaml --profile container-ollama \
  exec -T open-webui curl -sS --output /dev/null --connect-timeout 3 --max-time 5 \
  http://1.1.1.1/cdn-cgi/trace

docker compose -f compose.yaml -f compose.offline.yaml --profile container-ollama \
  exec -T offline-loopback-gateway curl -sS --output /dev/null --connect-timeout 3 --max-time 5 \
  http://1.1.1.1/cdn-cgi/trace
```

Application offline flags are supporting evidence; the internal network override is the stronger
application-container boundary. The relay's ingress bridge may retain a default route, so disabled
masquerading is not accepted as a universal firewall/no-route proof; the separate relay probe is
required. Both offline targets use Compose's `--pull never`; offline verification also
uses `--no-build`, so a missing image fails instead of reaching a registry or build network.
Native Ollama, the host browser, LAN reachability, and the container runtime remain outside that
boundary. The failed probes prove only the tested app and relay public-IP paths, not the whole
workstation. Use `make logs-offline` for bounded offline troubleshooting so relay events are not
silently omitted.

## 9. Optional Continue.dev

The checked-in `.continue/config.yaml.example` matches the portable `.env.example` default at
`http://127.0.0.1:11434`. Continue does not expand shell variables in YAML. Before copying it,
replace all three `apiBase` values when the actual `OLLAMA_PORT` differs; the accepted authoring host
uses `http://127.0.0.1:11435` because its separate native Ollama listener reserves `11434`. Verify
the target Ollama inventory contains the intended project models.

Before the extension's first activation—and before opening any sensitive repository—merge these
keys into the existing Visual Studio Code **User Settings (JSON)**. Do not replace unrelated user
settings:

```json
{
  "continue.telemetryEnabled": false,
  "continue.pauseCodebaseIndexOnStart": true,
  "continue.enableTabAutocomplete": false,
  "continue.enableNextEdit": false,
  "continue.showInlineTip": false,
  "continue.disableQuickFix": true,
  "continue.enableConsole": false
}
```

Install the reviewed `continue.continue@1.2.22` version, then use its Extensions-view gear menu to
keep automatic updates disabled for that extension. Do not disable unrelated Visual Studio Code
extension updates globally. Only after the privacy and version-pin readback, copy the adjusted
example to Continue's user configuration location, restrict it to the current user, and reload the
extension. Review or back up an existing user YAML before replacing it:

```bash
cp .continue/config.yaml.example ~/.continue/config.yaml
chmod 600 ~/.continue/config.yaml
```

The user YAML must contain exactly the three local Ollama role groups supplied by the example:

- Qwen3 Instruct for `chat`, `edit`, and `apply`;
- Qwen2.5-Coder for `autocomplete`; and
- EmbeddingGemma for `embed`.

Do not add a cloud model, API key, MCP server, docs crawler, reranker, or other remote provider.
Pull and verify the optional autocomplete model deliberately before selecting it.

The Phase 3 acceptance host exercised the pinned `continue.continue@1.2.22` in real Visual Studio
Code, not Cursor. The exact user YAML passed a `0600` mode readback and kept all three providers on
`http://127.0.0.1:11435`. Console integration was explicitly disabled. The local Continue chat UI
completed a harmless request. Autocomplete was tested separately against the exact local endpoint
and then left disabled; that endpoint smoke is not a claim that the extension's autocomplete UI was
accepted.

The repository `.continueignore` excludes environment files, credentials, private application
data, state, backups, generated evidence, Playwright/test output, and caches while retaining example
files. It reduces automatic indexing exposure; it does not prevent a user from manually selecting
or pasting content into the extension.

Continue's code index is independent of Open WebUI's Chroma collections. Enabling Continue also
adds a trusted browser/editor extension to the threat model; review its settings and permissions.
The Phase 3 proof established a local-only provider configuration and a bounded local UI request,
but did not comprehensively monitor host-extension egress. Do not turn that result into a claim
that every Continue process or future extension version is network-isolated.
See the official [Continue Ollama provider guide](https://docs.continue.dev/customize/model-providers/ollama/).

## 10. Back up before real data

Read [Backup and restore](BACKUP-RESTORE.md), create a first encrypted/off-host backup, run the
restore validation path, and record the archive and manifest locations. A backup that has never
passed restore validation is not accepted recovery evidence.

## Current host proof status

As of 2026-07-18, the authoring host uses Colima VZ on `arm64` with 6 CPUs, 12.5 GiB memory, and an
80 GiB disk. Docker Desktop's subscription terms were not accepted, Docker Desktop is stopped,
and it is not part of this acceptance path. The final cached-offline topology gives Ollama, Open
WebUI, and Chroma no direct host publication. The fixed relay alone publishes
`127.0.0.1:11435` and `127.0.0.1:3000`; service-to-service traffic still uses the internal service
names. The required `qwen3:4b-instruct-2507-q4_K_M` and `embeddinggemma` models plus the optional
`qwen2.5-coder:1.5b-base` model are present in that container model store. The old `qwen3:4b`
thinking artifact is retained only under the dated rollback decision.

Provisioning alone does not close the higher proof layers. Final local evidence records a passing
selected-model component verifier, direct `.md` browser file-chooser ingestion, real Open WebUI
chat/RAG/citation/injection and deletion behavior, an encrypted isolated restore, cached-offline
continued retrieval, and deliberate public-IP denial for Open WebUI and the relay. The relay and
editor results are not whole-workstation firewall claims. See the historical
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md) and current
[`2026-07-18-phase-3-acceptance.md`](2026-07-18-phase-3-acceptance.md).
