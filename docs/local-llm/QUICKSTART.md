# Quickstart

This guide starts the supported portable stack: Ollama, Open WebUI, and Chroma in containers with
application ports limited to your computer.

## 1. Check the host

You need:

- Git, Make, and Python 3.11 or newer;
- a running Docker-compatible engine;
- Docker Compose 2.33.1 or newer; and
- enough disk space for images, models, documents, vectors, and backups.

macOS users can use Docker Desktop or Colima. Linux users can start with the portable CPU path.
Windows has not yet been verified. Clone the repository—or download and extract its source
archive—then enter the project directory before running the commands below.

From the repository root, confirm the command surface:

```bash
make help
bin/local-llm doctor
```

`doctor` exits with status `2` when a required runtime is missing or too old. It does not install
system software for you.

## 2. Start the workbench

```bash
make first-run
```

This one command:

1. creates a private, untracked `.env` with random local credentials;
2. checks runtime prerequisites and the static privacy policy;
3. downloads the pinned container images and local models;
4. starts the portable stack; and
5. provisions the managed model and least-privilege daily account.

The initial download is the slow part. If you want to approve each stage separately, run:

```bash
make init
make doctor
make privacy
make bootstrap
make up
make health
```

Do not commit `.env` or copy its contents into logs, screenshots, or issues.

## 3. Open and sign in

```bash
make open
```

Sign in with these values from your local `.env`:

```text
WEBUI_STANDARD_USER_EMAIL
WEBUI_STANDARD_USER_PASSWORD
```

That standard account is the right default for chat and document work. Reserve
`WEBUI_ADMIN_EMAIL` and `WEBUI_ADMIN_PASSWORD` for settings, account maintenance, and model
administration.

The workbench home has two primary actions:

- **Start a chat** opens the local conversation workspace.
- **Work with documents** opens local knowledge management.

Its availability label means only that the interface answered a health request. It is not a
complete model, citation, or network-isolation result.

## 4. Verify a local chat

1. Choose the managed model named **Workspace**.
2. Ask a harmless question.
3. Confirm that a response arrives.
4. If you inspect technical details, confirm the model ID is
   `qwen3:4b-instruct-2507-q4_K_M`, with no `-cloud` suffix.

## 5. Verify document answers and citations

1. Open **Work with documents**.
2. Create a knowledge base named `local-acceptance`.
3. Upload `tests/fixtures/unique-facts.md`.
4. Attach the knowledge base to a new chat.
5. Ask: `What is the north-dome spectrograph calibration phrase? Cite the source.`
6. Require `heliotrope-7291` in the answer and open the visible citation to the fixture.

For the prompt-injection fixture and full acceptance boundary, see
[Testing and proof](TESTING.md).

## 6. Check or stop the stack

```bash
make health
make status
make down
```

`make down` stops services but preserves local data. Resume normal operation with:

```bash
make up
make open
```

## If something fails

- Run `bin/local-llm doctor` for missing prerequisites.
- Run `make status` to see which service is unhealthy.
- Use `make logs` only while diagnosing; stop it with Ctrl-C before sharing output.
- Retry `make up` after a temporary image/model download interruption.
- Do not delete `data/`, regenerate `.env`, or enable Open WebUI's administrator bypass as a
  first troubleshooting step.

See [Troubleshooting](TROUBLESHOOTING.md) or open a report using [Support](../../SUPPORT.md).

<details>
<summary>Advanced paths</summary>

- Native Apple Silicon acceleration: `make up-host`, then `make verify-host`.
- NVIDIA Linux: bootstrap first, then `make up-nvidia`.
- AMD ROCm Linux: bootstrap first, then `make up-amd`.
- Cached-offline operation: complete an online `make verify`, then follow the offline procedure in
  [Operations](OPERATIONS.md).
- VS Code assistance: follow [Continue setup](CONTINUE.md).

Each path changes a proof boundary; establish the portable baseline before opting in.

</details>
