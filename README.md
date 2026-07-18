# Privacy-First Local LLM Workbench

Run a private, ChatGPT-style workspace on your own computer. Chat with a local model, ask
questions about your documents with visible citations, and keep the normal workflow independent
of hosted model APIs.

The project combines [Ollama](https://docs.ollama.com/),
[Open WebUI](https://docs.openwebui.com/), and
[Chroma](https://docs.trychroma.com/) behind a small set of repeatable commands. A calm companion
home keeps the two main tasks—chat and document work—easy to find without exposing infrastructure
details in the everyday interface.

> **Public beta:** the portable container path is the supported starting point. macOS and Linux
> are covered; native GPU modes and cached-offline operation are advanced paths. Windows has not
> yet been verified.

![Private Workbench desktop view](docs/images/private-workbench.png)

## What you can do

- **Start a private chat** with a local Qwen model through Open WebUI.
- **Work with documents** using local embeddings, Chroma retrieval, and source citations.
- **Use a daily account** without exposing administration controls during normal work.
- **Inspect privacy and cost boundaries** with built-in checks and plain-language reports.
- **Switch to cached-offline mode** after images and models have been downloaded and verified.
- **Add local coding help** with the optional Continue extension.

## Requirements

- Git, Make, and Python 3.11 or newer.
- A Docker-compatible engine and Docker Compose 2.33.1 or newer.
- Enough disk space for container images, models, document copies, vectors, and backups.
- Full-disk encryption and a host firewall appropriate for your machine.

Docker Desktop and Colima are both compatible on macOS. Linux users can start with the portable
CPU mode, then opt into the NVIDIA or AMD override after the baseline works. Use GitHub's
**Code → Clone** or **Download ZIP**, enter the project directory, and run the commands below.
This is a source-distributed application, not a standalone `pip` package; keep the repository files
together and use its maintained commands.

## First run

From the repository root:

```bash
make first-run
make open
```

`make first-run` creates a private `.env`, checks the machine and local-only configuration,
downloads the pinned images and models, starts the portable stack, and verifies service health.
The first download can take a while.

Sign in with the **daily workspace** email and password stored locally in `.env`:

```text
WEBUI_STANDARD_USER_EMAIL
WEBUI_STANDARD_USER_PASSWORD
```

Use the administrator account only for settings, models, accounts, and maintenance. Never paste
either password—or the contents of `.env`—into an issue or support request.

If you prefer to review each step before anything starts, follow the
[Quickstart](docs/local-llm/QUICKSTART.md).

## Everyday workflow

Run `make open` and choose one of two tasks:

1. **Start a chat** opens the authenticated Open WebUI chat workspace.
2. **Work with documents** opens the local knowledge area.

For document questions:

1. Create a knowledge base in **Workspace → Knowledge**.
2. Upload a supported document and wait for indexing to finish.
3. Attach that knowledge base to a chat, ask a focused question, and inspect the cited source.

Open WebUI owns this native RAG flow. `knowledge/inbox/` is a private staging folder, not a watched
upload directory. Deleting a staged file does not delete Open WebUI's uploaded copy or Chroma
vectors.

## Useful commands

| Command | Purpose |
| --- | --- |
| `make help` | Show the maintained command surface. |
| `make open` | Check health and open the simple workbench home. |
| `make health` | Check the loopback Ollama and Open WebUI endpoints. |
| `make status` | Show the normal stack state. |
| `make check` | Run source tests, formatting checks, and the static privacy contract. |
| `make cost` | Show a transparent local-cost estimate from your inputs. |
| `make backup` | Create a checksummed private backup after writes are stopped. |
| `make down` | Stop services without deleting local data. |

`bin/local-llm --help` exposes the same operational capabilities in more detail.

<details>
<summary>Optional runtime modes</summary>

- **Native macOS Ollama:** `make up-host` uses native Ollama for Apple Silicon acceleration. A
  Docker-to-host connection is a separate firewall and bind-address boundary.
- **NVIDIA:** bootstrap first, then run `make up-nvidia` on a correctly configured Linux host.
- **AMD ROCm:** bootstrap first, then run `make up-amd` on supported Linux hardware.
- **Cached offline:** complete online bootstrap and verification first, then use
  `make up-offline`, `make status-offline`, and `make verify-offline`.

See [Operations](docs/local-llm/OPERATIONS.md) before changing modes.

</details>

<details>
<summary>Optional Continue setup</summary>

Continue can connect VS Code to the same local Ollama service for chat, editing, autocomplete, and
embeddings. It has a separate index and does not share Open WebUI's Chroma collections. Follow
[Continue setup](docs/local-llm/CONTINUE.md), including the telemetry setting and local traffic
check, before enabling it.

</details>

## What “local” means here

The default configuration keeps published application ports on `127.0.0.1`, leaves Chroma on an
internal container network, disables signup and hosted model features, and uses local generation
and embeddings. Cached-offline mode adds internal application networks and a fixed loopback relay.

Those controls do **not** make the whole computer offline, encrypt application data, protect a
compromised host, or prove that every browser extension is private. The project deliberately keeps
four proof layers separate:

| Proof | Establishes | Does not establish |
| --- | --- | --- |
| Source-level checks | Pinned configuration and static invariants | A healthy live runtime |
| Runtime checks | Local component generation, embedding, and retrieval | The full browser workflow |
| Browser checks | Upload, retrieval, answer, and visible citation | Correctness for every document |
| Offline checks | Denied tested egress paths for the app and relay | A whole-device firewall |

Read the [privacy threat model](docs/local-llm/PRIVACY-THREAT-MODEL.md) before using sensitive data.

## Cost boundary

Local inference avoids a hosted per-token API bill, but it is not free. Electricity, hardware,
RAM/GPU capacity, storage, downloads, backups, and maintenance all have costs. `make cost` uses
your own assumptions; `make benchmark` reports performance and an **estimated** energy scenario,
not measured wall power. See [Cost and privacy](docs/local-llm/COST-PRIVACY.md).

## Components

| Component | Role | Pinned default |
| --- | --- | --- |
| Ollama | Local generation and embeddings | `0.32.1` |
| Open WebUI | Authentication, chat, ingestion, retrieval, citations | `v0.10.2` |
| Chroma | Local vector store | `1.5.9` |
| Chat model | Daily conversation and document answers | `qwen3:4b-instruct-2507-q4_K_M` |
| Embedding model | Local document/query vectors | `embeddinggemma` |

The repository downloads these dependencies; it does not relicense them. Open WebUI and
EmbeddingGemma have important custom terms. Review [Third-party notices](THIRD_PARTY_NOTICES.md)
before redistribution or a multi-user deployment.

## Project layout

```text
compose*.yaml          Runtime modes and isolation overrides
bin/local-llm          Human-facing operations command
src/local_llm_ops/     Tested operational logic
ui/workbench/          Small same-origin companion home
config/                Pinned models and RAG defaults
tests/                 Unit, contract, fixture, and configuration checks
docs/local-llm/        User, operator, security, and extension guides
```

To add a runtime, model, or workflow without weakening the privacy contract, start with
[Extending the project](docs/local-llm/EXTENDING.md).

## Project guides

- [Quickstart](docs/local-llm/QUICKSTART.md)
- [Operations](docs/local-llm/OPERATIONS.md)
- [Document/RAG design](docs/local-llm/RAG-DESIGN.md)
- [Backup and restore](docs/local-llm/BACKUP-RESTORE.md)
- [Removal and data retention](docs/local-llm/UNINSTALL.md)
- [Testing and proof](docs/local-llm/TESTING.md)
- [Troubleshooting](docs/local-llm/TROUBLESHOOTING.md)
- [Release policy](docs/local-llm/RELEASES.md)
- [Security policy](SECURITY.md)
- [Support](SUPPORT.md)

## Contributing and license

Small, focused changes are welcome. Read [Contributing](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md), run `make check`, and state which proof layer your change
actually exercised.

Project-owned source and documentation are available under the [MIT License](LICENSE).
Third-party software, extensions, container images, and model weights remain under their own
licenses or terms. See [Third-party notices](THIRD_PARTY_NOTICES.md).
