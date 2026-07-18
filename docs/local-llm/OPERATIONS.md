# Operations Runbook

## Command contract

Run every command from the repository root. The supported interfaces are `bin/local-llm` for
policy/data operations and `make` for lifecycle wrappers:

```bash
bin/local-llm --help
make help
```

Inspect subcommand help before supplying overrides, for example:

```bash
bin/local-llm cost --help
bin/local-llm restore-check --help
```

Do not infer flags from this runbook if installed help differs. The CLI must keep output redacted:
it reports paths/status/codes, never generated secrets, prompt or response bodies, source chunks,
embeddings, or raw HTTP response bodies.

## First initialization

```bash
bin/local-llm init
bin/local-llm doctor
bin/local-llm privacy --strict
```

Expected behavior:

- `init` creates directories and a mode-restricted `.env` without printing secret values.
- Repeating `init` preserves a fully initialized `.env`. If the file still contains a
  `GENERATE_*` template marker, `init` replaces the template values atomically so placeholders
  cannot become live credentials. `bin/local-llm init --force` replaces valid existing bootstrap
  values and can invalidate sessions, so back up first.
- `doctor` classifies missing tools/services as prerequisites rather than source failures.
- `privacy --strict` exits nonzero for policy errors such as a public bind, cloud model tag,
  published Chroma port, enabled remote features, generation placeholders, or tracked `.env`.

## Routine start

1. Select `make up`, `make up-host`, `make up-nvidia`, `make up-amd`, or `make up-offline`.
2. Start only one mode/override combination.
3. Check service state with `make status`.
4. Run `make health` for bounded host-loopback checks.
5. Confirm the expected local chat model is selected in Open WebUI.

A healthy HTTP endpoint is not model readiness. After upgrades/restarts, run a real local chat and,
when knowledge is in scope, a known citation query.

## Routine stop

Use `make down`. A normal stop preserves `.env` and all `data/`
directories. Never add a volume/data deletion option to a routine stop command.

Before backup, upgrade, embedding change, or filesystem-level maintenance:

1. Stop ingestion and wait for active responses to finish.
2. Stop the stack cleanly.
3. Confirm no project service is still writing to `data/open-webui/`, `data/chroma/`, or
   `data/ollama/`.
4. Proceed with the operation.

## Health and readiness

```bash
bin/local-llm doctor
bin/local-llm health
bin/local-llm privacy --strict
```

| Result | Meaning | Next action |
| --- | --- | --- |
| Doctor source/config pass, runtime missing | Project can be inspected but not run | Install/start the named prerequisite |
| Health endpoint pass | Loopback endpoint returned bounded valid JSON | Still run model/RAG acceptance when relevant |
| Privacy audit pass | Static/resolved configuration meets encoded rules | Add live socket/egress/firewall evidence for runtime claim |
| Runtime verifier pass | Real component chat/embed/storage/health worked | Still run Open WebUI browser/citation acceptance |

The container verifier writes `artifacts/runtime-verification.json`; the native-host verifier
writes `artifacts/runtime-verification-host.json`. Both are redacted. Use `make verify` only for
container Ollama and `make verify-host` only for native Ollama; do not edit either artifact into a
stronger claim. See [Testing](TESTING.md).

## Bootstrap and model lifecycle

The first online bootstrap pulls container images and exact local model tags. Before entering
offline mode, verify both configured model tags are present and run live acceptance once.

When changing the chat model:

1. Review license, source, size, context, hardware fit, and tool behavior.
2. Update `.env.example`, local `.env`, Compose/bootstrap defaults, Continue example if relevant,
   `config/models.lock.yaml`, tests, and [Model inventory](MODEL-INVENTORY.md) coherently.
3. Pull the exact tag online and record the observed digest/identity.
4. Run source, runtime, and browser/RAG regressions.

When changing the embedding model, do all of the above **and perform a full reindex**. Never mix
vectors from the prior model with queries from the new model. Follow [RAG design](RAG-DESIGN.md).

## Cached offline transition

1. Complete online provisioning and one full acceptance pass.
2. Stop the normal stack.
3. Run `make up-offline`; it keeps `rag-private` internal and makes `model-runtime` internal.
4. Confirm previously cached chat and indexed RAG work.
5. Perform a deliberate egress-denial check from the container boundary.
6. Record whether native Ollama is in use. If it is, container isolation does not cover the native
   process; capture separate host firewall/network evidence.

The target passes `--pull never`; a missing image must fail locally rather than contact a registry.
To update, leave offline mode deliberately, back up, pull reviewed versions/models, validate, and
then re-enter offline mode. Do not silently allow fallback egress when a cached artifact is missing.

## Administrator operations

- The generated admin account exists only on a fresh Open WebUI database and is seeded from
  `.env`. Signup remains disabled.
- `ENABLE_PERSISTENT_CONFIG=False` means environment/Compose values win on restart. Admin UI
  changes to persistent configuration can appear active but disappear after restart.
- Change the administrator password through the supported UI. Keep the local `.env` bootstrap
  value and recovery expectations synchronized under an explicit procedure; do not print either.
- Treat `WEBUI_SECRET_KEY` rotation as a session-invalidating maintenance event: stop, back up,
  rotate, restart, sign in again, and test.

See the official
[Open WebUI environment reference](https://docs.openwebui.com/reference/env-configuration/)
for administrator bootstrap and persistent-config behavior.

## Knowledge operations

- Upload through **Workspace → Knowledge**; `knowledge/inbox/` is not watched.
- Attach only the knowledge needed for the current workflow.
- After ingestion, run a known-answer/citation check.
- Delete through Open WebUI's file/knowledge controls, then confirm retrieval no longer returns the
  document. Manage the inbox, chats, snapshots, and backups separately.
- Reindex after any embedding identity or preprocessing change.

## Backup schedule

Back up before first real data, before upgrades/model changes, after meaningful knowledge/account
changes, and at the recovery-point interval appropriate to the corpus. Stop/quiesce the stack,
then:

```bash
make backup
```

Immediately run the `restore-check` command printed/documented for the resulting archive, then move
both archive and manifest to an encrypted destination. See [Backup and restore](BACKUP-RESTORE.md).

## Cost review

Update dated assumptions in `.env` and run:

```bash
make cost
```

Review electricity, hardware amortization, storage growth, downloads, and operator time. The
reported hosted API number is a user-supplied scenario comparison, never an automatic savings
claim. See [Cost and privacy](COST-PRIVACY.md).

## Logs and diagnostics

Use `make status` and the bounded `make logs` target. Capture only the minimum window needed.
Before sharing:

- remove credentials, cookies, authorization headers, `.env`, prompt/response text, document
  content, embeddings, filenames when sensitive, user email, and host identifiers;
- preserve error codes, service name, pinned versions, timestamps, and sanitized reproduction;
- do not enable verbose/audit logging with real data merely to get more output;
- do not print a raw environment or HTTP body.

The Compose logging policy rotates container logs (`10m`, three files) but rotation is not content
redaction. Open WebUI audit logging is disabled by default in this private single-user profile.

## Capacity and performance

Conservative defaults allow one loaded model and one parallel request. If requests queue or the
host swaps:

1. Reduce context, document batch size, or model size before raising concurrency.
2. Confirm which process owns RAM/VRAM and whether Ollama actually uses the intended accelerator.
3. Change one parameter at a time and record latency/quality/memory.
4. Re-run chat and RAG acceptance; faster settings are not accepted if grounding regresses.

Do not remove memory limits to make a health check green without understanding host capacity.

## Upgrade procedure

1. Read upstream release and security notes.
2. Back up and validate the archive.
3. Update one coherent lock set; record tags and, after pull, observed digests.
4. Resolve Compose and run source-level tests/audits.
5. Pull while online; never test a missing artifact by weakening offline isolation.
6. Run live runtime verification.
7. Run browser chat, upload/citation, deletion, and prompt-injection checks.
8. Re-enter offline mode and prove egress denial if that is the operating profile.
9. Keep the prior validated backup until the new version meets retention criteria.

Open WebUI/Chroma client-server compatibility is part of this lock set. Open WebUI v0.10.2 pins
`chromadb==1.5.9`; see its
[dependency manifest](https://raw.githubusercontent.com/open-webui/open-webui/v0.10.2/pyproject.toml).

## Incident response

For suspected exposure or compromise:

1. Stop affected services and network access without deleting evidence.
2. Record sanitized time, scope, versions, and affected data locations.
3. Rotate the administrator password and WebUI secret from a trusted host; invalidate sessions.
4. Quarantine compromised backups/images/models and inspect host/browser/extension access.
5. Restore only from a validated pre-incident archive into a clean staging environment.
6. Re-run all three proof layers and document residual risk before returning to use.

Never upload the affected corpus or secrets to an external diagnostic service without explicit
authorization and a new disclosure decision.
