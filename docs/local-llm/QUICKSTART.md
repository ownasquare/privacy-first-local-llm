# Quickstart

## 1. Choose a mode

| Host | Recommended first mode | Notes |
| --- | --- | --- |
| macOS Apple Silicon | Native Ollama + container Open WebUI/Chroma | Best local acceleration; firewall proof is separate |
| Linux with NVIDIA | Container mode + NVIDIA override | Requires NVIDIA Container Toolkit |
| Linux with supported AMD GPU | Container mode + AMD override | Requires `/dev/kfd`, `/dev/dri`, and ROCm-compatible hardware |
| Any Docker host | All-container CPU mode | Portable but potentially slow |

If privacy evidence matters more than speed, establish the all-container boundary first, then add
native-host Ollama as a separately verified mode.

## 2. Check prerequisites

- Python 3.11 or newer.
- Docker Engine/Desktop with Compose v2 for the UI and Chroma.
- Enough free disk for images, model downloads, document copies, vectors, and backups.
- Native Ollama only for the macOS host mode.
- Full-disk encryption and a firewall appropriate to the host.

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

`doctor` distinguishes missing runtime prerequisites from source defects. `privacy --strict`
checks the static/local policy but does not prove a live network boundary.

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

Do not enter offline mode until both of these appear in the local Ollama model inventory:

- `qwen3:4b`
- `embeddinggemma`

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

Open <http://127.0.0.1:3000>.

On a fresh `data/open-webui/` database, Open WebUI creates an administrator from
`WEBUI_ADMIN_EMAIL` and `WEBUI_ADMIN_PASSWORD`. The default email is `admin@local.invalid`; read the
generated password locally from `.env` without copying it into command history or support output.
Signup remains disabled.

If the login page appears before model pulls finish, wait for bootstrap to complete and check
health rather than creating another account or deleting data.

## 6. Verify local chat

1. Select `qwen3:4b`.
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
6. Confirm chat and the already indexed knowledge query still work.
7. Confirm a deliberate container egress check fails.

Application offline flags are supporting evidence; the internal network override is the stronger
container boundary. The offline target also uses Compose's `--pull never`, so a missing image
fails instead of reaching a registry. Native Ollama and the host browser remain outside that
boundary.

## 9. Optional Continue.dev

Copy `.continue/config.yaml.example` to Continue's user configuration location and restart the
extension. Every configured provider points to `http://127.0.0.1:11434` and contains no API key.
Pull the optional autocomplete model before selecting it.

Continue's code index is independent of Open WebUI's Chroma collections. Enabling Continue also
adds a trusted browser/editor extension to the threat model; review its settings and permissions.
See the official [Continue Ollama provider guide](https://docs.continue.dev/customize/model-providers/ollama/).

## 10. Back up before real data

Read [Backup and restore](BACKUP-RESTORE.md), create a first encrypted/off-host backup, run the
restore validation path, and record the archive and manifest locations. A backup that has never
passed restore validation is not accepted recovery evidence.

## Current host proof status

As of 2026-07-17 on the authoring host, neither Docker nor Ollama is installed. The commands above
are the acceptance sequence; live runtime and browser/citation layers are not claimed as passed on
this host.
