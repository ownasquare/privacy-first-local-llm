# Troubleshooting

## Start with bounded diagnostics

From the repository root:

```bash
bin/local-llm doctor
bin/local-llm privacy --strict
bin/local-llm health
make help
```

Use `make status` and `make logs` for normal modes. Use `make status-offline` and
`make logs-offline` when the cached offline profile is active so the relay is not omitted. Keep
output local and redacted. Do not share raw
`.env`, HTTP bodies, prompts, responses, document text, embeddings, cookies, auth headers, or a full
environment dump.

## Doctor reports Docker or Ollama missing

This is a runtime prerequisite, not evidence that source/configuration tests failed.

- Docker is required for Open WebUI and Chroma in every supported mode.
- Container mode does not require a host Ollama binary.
- Native macOS mode does require native Ollama.

If doctor reports Docker Compose as unsupported, install Compose `>=2.33.1`. Older releases do not
meet the offline topology contract for `gw_priority` and `!reset`; do not edit those controls away
to make configuration rendering pass. Doctor returns exit `2` for missing or incompatible required
runtime prerequisites, distinct from exit `1` for a source/configuration defect.

Install or start only the prerequisite required by the selected mode, rerun `doctor`, then run the
source and live layers separately. A passing diagnostic does not replace live health or browser
acceptance.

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

1. Check service state with `make status` and bounded logs with `make logs`; substitute
   `make status-offline` and `make logs-offline` in cached offline mode.
2. Check that `data/open-webui/` is writable by the configured container user.
3. Confirm port `3000` (or configured `WEBUI_PORT`) is free on loopback.
4. Confirm Chroma is healthy on the private RAG network.
5. Confirm the pinned image exists locally in offline mode.
6. After an upgrade, review Open WebUI's release notes/database migration compatibility and do not
   delete the data directory as a first response.

## Login returns HTTP 500 and logs show a SQLite disk I/O error

Confirm the error in bounded Open WebUI logs, check available host/runtime storage, and confirm
`data/open-webui/` remains writable. If the other project services are healthy, restart only Open
WebUI for the active mode:

```bash
# Portable or GPU mode
docker compose -f compose.yaml restart open-webui

# Cached-offline mode
docker compose -f compose.yaml -f compose.offline.yaml restart open-webui
```

Wait for `make health` to pass, then run `bin/local-llm provision-models` twice and
`make provision-user`. The second model run should report `updated=0` and `existing=1`; the daily
account must report `role=user call=off stt=off tts=off`. If the I/O error returns, stop writes,
preserve a redacted diagnostic, validate storage/runtime health, and take a backup before deeper
repair. Do not delete or replace the SQLite database as a shortcut.

## Login fails on a fresh install

Use the daily-account values `WEBUI_STANDARD_USER_EMAIL` and `WEBUI_STANDARD_USER_PASSWORD` from
the private `.env` for normal chat and document work. Every supported start target runs
`bin/local-llm provision-user`; run it directly if account provisioning was interrupted. A
successful command reports only `created`, `role=user`, and disabled call/STT/TTS states.

Open WebUI creates the administrator only when no users exist and both bootstrap administrator
values are present. Use `WEBUI_ADMIN_EMAIL` only for maintenance. Do not create a second database,
enable public signup, or enable the administrator access-control bypass to work around login.

If `data/open-webui/` is not fresh, changing bootstrap variables does not rewrite the existing
account. The provisioner does not rotate an existing daily-user password. Use the supported
administrator UI recovery path or restore a validated backup. Remember that
`ENABLE_PERSISTENT_CONFIG=False` makes Compose/environment configuration authoritative on restart.

## Open WebUI shows no models

1. Confirm the selected Ollama mode is running.
2. Confirm `qwen3:4b-instruct-2507-q4_K_M` exists in that exact Ollama instance/model store.
3. In container mode, Open WebUI must use `http://ollama:11434`.
4. In native host mode, it must use `http://host.docker.internal:11434`.
5. Do not use a `-cloud` tag; the privacy policy rejects it.
6. If offline, leave offline mode explicitly to pull a missing model; do not add egress to the
   isolated running stack.

Container and native Ollama have different model stores. A model downloaded into one is not
automatically present in the other.

If the administrator sees **Workspace** but the daily account does not, run
`bin/local-llm provision-models` and then `bin/local-llm provision-user`. The first command persists
and reads back the exact authenticated-user model grant, using Open WebUI's dedicated access route
when necessary. The second signs in as the standard account and requires the selected ID in its
effective model catalog. Do not replace that check by using the administrator for daily work,
making the model anonymous, or enabling `BYPASS_ADMIN_ACCESS_CONTROL`.

## A fresh chat selects the old `qwen3:4b` model

Run `bin/local-llm provision-models` against the healthy loopback WebUI. The command must confirm
the exact instruct row, soft-disable stale rows carrying this project's marker, set the selected
default, and refresh the authenticated effective catalog. A successful migration reports at least
one confirmed retired row while keeping the old Ollama blob cached.

Do not delete model data as the first response. If reconciliation fails, inspect whether the stale
row is owned by another account, shared, non-native, or managed by another project; the provisioner
refuses to mutate those states. Reload or start a fresh browser chat only after provisioning
success confirms the selected ID is present and the stale ID is absent from the effective catalog.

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
internal only with the offline override. The host browser is expected to reach the UI through the
fixed loopback relay. The relay alone also joins `loopback-ingress`, whose disabled masquerading is
not a universal no-route guarantee, so a default route by itself is not the proof boundary.

Inspect the resolved networks and port bindings. Open WebUI must join only `model-runtime` and
`rag-private`; the relay must join only `model-runtime` and `loopback-ingress`; no application
service may publish a port directly. Run the egress probe inside both Open WebUI and the relay and
require the public-IP request to fail. If either succeeds, stop using offline mode, preserve the
exact body-suppressed exit evidence, and repair the topology instead of filtering the warning.
Neither network controls native Ollama, the browser, the Docker-compatible runtime VM/daemon, or
the host OS; treat those as separate findings.

## Port is already in use

Choose another loopback host port in `.env` after identifying the existing owner. Keep
`BIND_ADDRESS` exactly `127.0.0.1`; aliases such as `localhost`, `::1`, or another `127/8` address
are intentionally rejected so normal publication, offline-relay publication, health, and model
provisioning cannot drift. Keep Open WebUI's configured URL/CORS values aligned with the new port,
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
- whether source, live runtime, browser/citation, and offline-network layers passed/failed/not
  run;
- whether fixture or real data was used.

Exclude `.env`, secrets, raw responses, real filenames/content, vectors, complete logs, cookies,
headers, email, and network identifiers.
