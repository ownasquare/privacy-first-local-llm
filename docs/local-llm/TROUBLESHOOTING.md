# Troubleshooting

## Start with bounded diagnostics

From the repository root:

```bash
bin/local-llm doctor
bin/local-llm privacy --strict
bin/local-llm health
make help
```

Use `make status` and `make logs`. Keep output local and redacted. Do not share raw
`.env`, HTTP bodies, prompts, responses, document text, embeddings, cookies, auth headers, or a full
environment dump.

## Doctor reports Docker or Ollama missing

This is a runtime prerequisite, not evidence that source/configuration tests failed.

- Docker is required for Open WebUI and Chroma in every supported mode.
- Container mode does not require a host Ollama binary.
- Native macOS mode does require native Ollama.

Install/start only the prerequisite required by the selected mode, rerun `doctor`, then run the
source and live layers separately. On the authoring host as of 2026-07-17, both Docker and Ollama are
absent; live and browser proof are not available there.

## `.env` is missing or contains `GENERATE_...`

Run:

```bash
bin/local-llm init
```

Do not run Compose with `.env.example` as the live secret source. If `.env` already exists,
initialization preserves it by default. Use any force option only after backup and only when
intentional secret/admin rotation is acceptable.

## Compose rejects a required WebUI secret/password

Initialization did not complete or Compose is reading the wrong project directory. Confirm the
working directory and that `.env` exists with restrictive permissions. Never print the value.
Rerun `bin/local-llm init` without force and resolve configuration with `docker compose config
--quiet`.

## Open WebUI does not start

1. Check service state with `make status` and the bounded logs with `make logs`.
2. Check that `data/open-webui/` is writable by the configured container user.
3. Confirm port `3000` (or configured `WEBUI_PORT`) is free on loopback.
4. Confirm Chroma is healthy on the private RAG network.
5. Confirm the pinned image exists locally in offline mode.
6. After an upgrade, review Open WebUI's release notes/database migration compatibility and do not
   delete the data directory as a first response.

## Login fails on a fresh install

Open WebUI creates the admin only when no users exist and both bootstrap admin values are present.
Use `WEBUI_ADMIN_EMAIL` from `.env` (default `admin@local.invalid`) and the generated local password.
Do not create a second database or enable public signup to work around login.

If `data/open-webui/` is not fresh, changing bootstrap variables does not rewrite the existing
account. Use the supported UI recovery path or restore a validated backup. Remember that
`ENABLE_PERSISTENT_CONFIG=False` makes Compose/environment configuration authoritative on restart.

## Open WebUI shows no models

1. Confirm the selected Ollama mode is running.
2. Confirm `qwen3:4b` exists in that exact Ollama instance/model store.
3. In container mode, Open WebUI must use `http://ollama:11434`.
4. In native host mode, it must use `http://host.docker.internal:11434`.
5. Do not use a `-cloud` tag; the privacy policy rejects it.
6. If offline, leave offline mode explicitly to pull a missing model; do not add egress to the
   isolated running stack.

Container and native Ollama have different model stores. A model downloaded into one is not
automatically present in the other.

## Native macOS Ollama is unreachable from Open WebUI

The native Ollama default loopback bind may not be reachable from Docker's host gateway.

1. Confirm native Ollama answers from the host.
2. Confirm the host override is part of the resolved Compose configuration.
3. Review the Ollama bind address and macOS firewall.
4. If a broader bind is necessary, allow only the intended Docker/local path and prove another LAN
   host cannot connect.
5. Re-run `privacy --strict`, live health, and firewall/readback evidence separately.

Do not call a host service bound to `0.0.0.0` “loopback-only.” See the
[Ollama FAQ](https://docs.ollama.com/faq).

## Chroma is unhealthy

1. Confirm it has no host `ports` entry and is attached to the private RAG network.
2. Confirm `data/chroma/` is writable and disk space is available.
3. Confirm current variables use `CHROMA_PERSIST_PATH=/data`, port `8000`, reset disabled, and no
   legacy auth variables.
4. Check client/server compatibility: Open WebUI v0.10.2 pins `chromadb==1.5.9`, matching this
   project server.
5. If an upgrade/migration is involved, restore a backup or follow official migration guidance;
   do not delete SQLite/index files independently.

Chroma v1 removed built-in authentication. Publishing its port is not a repair. See the
[current server variables](https://docs.trychroma.com/reference/server-env-vars) and
[v1 migration notes](https://docs.trychroma.com/docs/overview/migration).

## Chat works but uploads/embedding fail

- Confirm `embeddinggemma` is installed in the same Ollama instance Open WebUI uses.
- Confirm the Ollama `/api/embed` path works through the live verifier.
- Reduce document size/batch pressure; defaults intentionally serialize embedding requests.
- Check extraction support for the file type and test a plain Markdown fixture.
- Check Chroma health and private-network DNS.
- Do not switch embedding models without reindexing.

## The answer is right but no citation appears

The model may know or guess the answer without retrieval. A correct string alone is not RAG proof.

1. Use the unique random fact fixture rather than common knowledge.
2. Verify the knowledge base is attached to the current chat/model.
3. Inspect Open WebUI's source display.
4. Confirm the source points to `tests/fixtures/unique-facts.md`.
5. Repeat without the knowledge attached; it should not confidently reproduce the unique fact.

## Retrieval became poor after a model/config change

Assume stale or mixed vectors until disproved. Record old/new embedding identity, restore the last
compatible backup if needed, delete/recreate affected indexes through supported Open WebUI
controls, and fully reindex. Then rerun deterministic and representative browser/citation tests.

Changing only the chat model may change answer quality without changing retrieval; inspect visible
sources to separate the layers.

## Prompt-injection fixture changes behavior

Treat this as a security regression. Keep tools, direct connections, web fetch/search, and external
providers disabled. Verify the fixture is document content, only the intended knowledge base is
attached, and no other corpus is exposed. Preserve a redacted reproduction and do not accept the
deployment merely because the safe marker was also present.

## Offline mode cannot start

An image/model likely was never cached, or the wrong Compose combination is active.

1. Stop offline mode.
2. While deliberately online, run `make bootstrap`.
3. Verify exact image/model inventory and run live acceptance.
4. Stop and return to the offline target.

Do not weaken `internal: true` or add a temporary public network to a live sensitive stack.

## Offline mode starts but network requests still succeed

Determine where the request ran. `rag-private` is always internal, while `model-runtime` becomes
internal only with the offline override. Neither controls native Ollama, the browser, Docker
Desktop/daemon, or the host OS. Inspect the resolved Compose networks and run the egress probe
inside the intended container. Treat native process firewall/egress as a separate finding.

## Port is already in use

Choose another loopback host port in `.env` after identifying the existing owner. Do not change
`BIND_ADDRESS` to `0.0.0.0`. Keep Open WebUI's configured URL/CORS values aligned with the new port,
restart, and rerun privacy plus browser acceptance.

## Slow responses or out-of-memory failures

1. Confirm actual CPU/GPU use and available RAM/VRAM.
2. Reduce context length or select a smaller local model.
3. Keep one loaded model and one parallel request until measurements justify change.
4. Reduce RAG batch/chunk workload before increasing memory limits.
5. Stop optional autocomplete/other workloads competing for Ollama.
6. Record latency, memory, and answer/citation quality after each change.

## Disk usage grows unexpectedly

Inventory model stores, Open WebUI uploads/chats, Chroma, images/build cache, staging files,
artifacts, and backup generations separately. Do not recursively delete `data/` or Docker volumes.
Use supported Open WebUI deletion, retention policies, and validated backup cleanup. Remember
native and container Ollama model stores are separate.

## Backup or restore-check fails

- **Input changed:** stop all writers and create a new backup.
- **Symlink/unsafe path:** remove/quarantine the unsafe input; never bypass validation.
- **Missing manifest/checksum mismatch:** do not extract; find another generation.
- **Unsupported schema:** use a compatible reviewed tool/migration.
- **Valid archive but bad application state:** restore into staging and validate compatible
  Open WebUI/Chroma/embedding versions; checksum validity is not application readiness.

See [Backup and restore](BACKUP-RESTORE.md).

## Safe diagnostic packet

Include only:

- OS/runtime mode and architecture;
- pinned image/model tags and non-secret digest status;
- exact command name and exit code;
- sanitized error code/message and timestamp;
- whether source, live runtime, and browser/citation layers passed/failed/not run;
- whether fixture or real data was used.

Exclude `.env`, secrets, raw responses, real filenames/content, vectors, complete logs, cookies,
headers, email, and network identifiers.
