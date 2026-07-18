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
make first-run
```

That target is the supported portable first run. Operators who want to approve each stage may run
`make init`, `make doctor`, `make privacy`, `make bootstrap`, `make up`, and `make health` in that
order.

Expected behavior:

- `init` creates directories and a mode-restricted `.env` without printing secret values.
- Repeating `init` preserves a fully initialized `.env`. If the file still contains a
  `GENERATE_*` template marker, `init` replaces the template values atomically so placeholders
  cannot become live credentials. `bin/local-llm init --force` replaces valid existing bootstrap
  values and can invalidate sessions, so back up first.
- `doctor` classifies missing tools/services as prerequisites rather than source failures and
  exits `2` for required runtime issues, including Docker Compose older than `2.33.1`.
- `privacy --strict` exits nonzero for policy errors such as a public bind, cloud model tag,
  published Chroma port, enabled remote features, generation placeholders, or tracked `.env`.

## Routine start

1. Select `make up`, `make up-host`, `make up-nvidia`, `make up-amd`, or `make up-offline`.
2. Start only one mode/override combination.
3. Allow the target to run `bin/local-llm provision-models` and then
   `bin/local-llm provision-user` after service health. Model provisioning authenticates only to
   loopback, reads only the configured `CHAT_MODEL`, and creates or reconciles a private active
   workspace record. It sets the selected default, persists the exact authenticated-user read
   grant, and soft-disables stale private/native rows bearing this project's marker; model blobs
   remain in Ollama. User provisioning creates or confirms the least-privilege daily account,
   requires `role=user`, disables its call/STT/TTS permissions, and requires the selected model to
   appear in that account's effective catalog.
4. Check service state with `make status` for normal modes or `make status-offline` for cached
   offline mode; the latter includes the fixed loopback relay.
5. Run `make health` for bounded host-loopback checks.
6. Run `make open` to health-check and open the task-oriented Private Workbench home. Use the direct
   Open WebUI root only when you need its full chat or administration surface.
7. Sign in with the standard-account values stored in `.env`. Confirm the friendly `Workspace`
   model is selected and still maps to the expected locked local chat model. Reserve the
   administrator account for maintenance.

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
3. Run `make up-offline`; it makes both application networks internal, resets direct application
   publications, and starts the fixed loopback relay.
4. Run `make verify-offline`; it must accept the source-current cached verifier identity before
   component work and must not build or pull.
5. Confirm host loopback access traverses the relay and previously cached chat/indexed RAG work.
6. Require deliberate public-IP requests to fail from both Open WebUI and the relay. Keep those
   observations separate: the relay's non-masqueraded ingress bridge is not a universal firewall.
7. Record whether native Ollama is in use. If it is, container isolation does not cover the native
   process; capture separate host firewall/network evidence.

The target passes `--pull never`; a missing image must fail locally rather than contact a registry.
The verifier image tag and label must match the deterministic hash of the current verifier
Dockerfile, locked requirements, and verifier source or `make verify-offline` fails before use.
To update, leave offline mode deliberately, back up, pull reviewed versions/models, validate, and
then re-enter offline mode. Do not silently allow fallback egress when a cached artifact is missing.

## Administrator operations

- The generated admin account exists only on a fresh Open WebUI database and is seeded from
  `.env`. Signup remains disabled.
- Automatic model provisioning keeps `BYPASS_ADMIN_ACCESS_CONTROL=False`. It uses the administrator
  account as the model-record owner rather than bypassing per-model checks, creates no anonymous
  or public grant, and never registers `EMBEDDING_MODEL` as a chat model. It persists one exact
  read grant for authenticated users, using Open WebUI's dedicated model-access route when the
  general model-update route does not retain the ACL. The selected explicit
  Qwen3 Instruct-2507 artifact is non-thinking by design; the managed `think=false` value remains a
  defense-in-depth request control. The default visible response budget stays capped at 512 tokens
  for bounded latency and local resource use. Open WebUI's browser streaming contract remains
  enabled.
- The managed capability profile enables only file upload/context, citations, and status updates.
  It disables vision, web search, image generation, code interpreter, terminal, built-in tools,
  and usage reporting. `usage=false` is deliberate: the local deployment fails closed rather than
  relying on a version-dependent default. This prevents a null capability record from falling
  back to Open WebUI's broad default tool set and avoids injecting its large tool prompt into the
  4B local model. Reconciliation preserves unrelated metadata and parameters, but replaces the
  capability object with the exact allowlist. Unknown or future capability keys therefore cannot
  remain truthy by inheritance.
- Every create/update is followed by a fresh exact GET readback covering ID, administrator owner,
  native/private shape, name, management marker, active state, managed parameters, access grant,
  and capability object. Stale project-managed rows are discovered across both native and
  paginated custom inventories, soft-disabled with their own readback, and required to disappear
  from a refreshed administrator catalog. User provisioning separately signs in as the daily
  account and requires its refreshed `/api/models` catalog to contain every selected model.
  Unrelated rows and cached Ollama blobs are not removed.
- The command emits only created/updated/existing/retired counts. It never prints credentials, bearer
  tokens, or raw response bodies, and it rejects non-loopback destinations before sending
  credentials. Its HTTP client ignores inherited proxy settings and refuses redirects so local
  credentials cannot be forwarded away from the checked loopback destination. Session tokens with
  control characters, whitespace, or excessive length are rejected, and request-construction,
  opener, and protocol failures are converted to fixed redacted errors.
- `ENABLE_PERSISTENT_CONFIG=False` means environment/Compose values win on restart. Admin UI
  changes to persistent configuration can appear active but disappear after restart.
- The quiet default profile disables unused global surfaces and sets ordinary-user chat
  STT/TTS/call permissions false. Remote audio-provider credentials remain unconfigured. The
  administrator exception is an accepted, version-specific residual surface; follow the
  voice-control decision below rather than describing the admin chrome as fully decluttered or
  voice as globally disabled.
- `bin/local-llm provision-user` is idempotent and never rotates an existing account password. If
  the protected `.env` value no longer matches the stored account, reconcile the password through
  the supported administrator UI; do not enable signup or bypass access control.
- Change the administrator password through the supported UI. Keep the local `.env` bootstrap
  value and recovery expectations synchronized under an explicit procedure; do not print either.
- If that password drifts, services can be healthy while the post-start provisioning command exits
  nonzero. Reconcile the protected `.env` value through the supported account procedure; do not
  work around the failure by enabling the admin access-control bypass.
- The reconciler refuses to overwrite a record owned by another account, an inactive record, a
  shared record, or a different custom-model shape. Resolve those states explicitly in Workspace
  rather than turning provisioning into an access-control bypass.
- Treat `WEBUI_SECRET_KEY` rotation as a session-invalidating maintenance event: stop, back up,
  rotate, restart, sign in again, and test.

See the official
[Open WebUI environment reference](https://docs.openwebui.com/reference/env-configuration/)
for administrator bootstrap and persistent-config behavior.

### Administrator voice-control decision (Open WebUI v0.10.2)

Open WebUI v0.10.2 has no supported global voice kill switch. Its UI and audio backend exempt the
administrator/root-equivalent role from ordinary-user STT, TTS, and call permission flags, so the
upstream administrator controls remain visible even when those ordinary-user permissions are
false. An empty STT-engine setting selects the built-in Whisper path; it is not a disable value.
With the current offline/Hugging Face restrictions and no cached Whisper model, that path has no
available transcription model, but this condition is not accepted as a permanent kill switch.

The decision is to retain the supported upstream administrator UI, keep ordinary-user voice
permissions false, and use a standard user for daily chat. Reserve the administrator account for
maintenance. Do not hide controls with DOM/CSS injection and do not carry a private Open WebUI fork
solely for this cosmetic difference. Re-evaluate this decision against upstream UI and backend
behavior whenever the pinned Open WebUI version changes.

## Continue.dev privacy and upgrade procedure

The accepted editor integration is `continue.continue@1.2.22` in real Visual Studio Code with a
mode-`0600` user YAML defining only three Ollama providers on `http://127.0.0.1:11435`. Treat any
extension install or upgrade as a new host-side trust review:

1. Use real Visual Studio Code, not a similarly named Cursor CLI, and open only this non-sensitive
   synthetic project for acceptance.
2. Review the exact release notes, extension manifest, permissions, settings defaults, and model
   provider changes before installing or allowing an upgrade.
3. Confirm anonymous telemetry is false, codebase indexing is paused on start, Tab Autocomplete and
   Next Edit are false, the inline tip is hidden, and Continue quick fixes and console integration
   are disabled.
4. Keep automatic updates disabled for this extension only, verify the exact installed version, and
   repeat this review before deliberately changing that pin. Do not disable unrelated extension
   updates globally.
5. Confirm `~/.continue/config.yaml` is mode `0600`, contains only the chat/edit/apply,
   autocomplete, and embed Ollama roles, and contains no cloud provider, API key, MCP server, docs
   crawler, or reranker.
6. Review `.continueignore` after repository layout changes. Keep credentials, environment files,
   application data, state, backups, artifacts, test results, and caches outside automatic indexing.
7. During a deliberate networked maintenance window, cache only reviewed model and extension
   artifacts. Return the application stack to its accepted cached-offline mode afterward.
8. Run a harmless local chat through the extension UI, smoke the exact local autocomplete and
   embedding endpoints as needed, and then leave autocomplete disabled unless the operator has
   explicitly accepted its continuous editor context exposure.
9. Record provider configuration proof separately from network proof. The host VS Code extension
   remains outside the container egress boundary; without host-level monitoring, report its egress
   result as bounded rather than comprehensively isolated.

Do not treat `.continueignore` as content redaction or access control. Explicitly selected, pasted,
or attached editor content can still be sent to the configured local model.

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

Use `make status` and the bounded `make logs` target for normal modes. Use
`make status-offline` and `make logs-offline` in cached offline mode so the relay is included.
Capture only the minimum window needed.
Before sharing:

- remove credentials, cookies, authorization headers, `.env`, prompt/response text, document
  content, embeddings, filenames when sensitive, user email, and host identifiers;
- preserve error codes, service name, pinned versions, timestamps, and sanitized reproduction;
- do not enable verbose/audit logging with real data merely to get more output;
- do not print a raw environment or HTTP body.

The Compose logging policy rotates container logs (`10m`, three files) but rotation is not content
redaction. Open WebUI audit logging is disabled by default in this private single-user profile.

## Capacity and performance

`make benchmark` is the repeatable pointer for the fixed public synthetic workload. It writes the
redaction-safe local artifact under `artifacts/`; estimated energy uses an explicit active-wattage
assumption and is not measured wall power. Keep observed numbers in the dated Phase 3 acceptance
record rather than copying them into this runbook. See
[`2026-07-18-phase-3-acceptance.md`](2026-07-18-phase-3-acceptance.md).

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
6. Re-run all four proof layers and document residual risk before returning to use.

Never upload the affected corpus or secrets to an external diagnostic service without explicit
authorization and a new disclosure decision.
