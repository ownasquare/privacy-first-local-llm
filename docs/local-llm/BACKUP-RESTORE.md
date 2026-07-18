# Backup and Restore

## Recovery contract

A valid backup consists of two private files in `backups/`:

```text
local-llm-backup-<UTC timestamp>.tar.gz
local-llm-backup-<UTC timestamp>.tar.gz.manifest.json
```

The archive is mode `0600`. The sidecar manifest records schema version, archive name and SHA-256,
creation time, public version/model metadata, and each archived regular file's path, size, and
SHA-256. It contains metadata, not file contents, but filenames and version inventory may still be
sensitive.

Checksums detect corruption or modification. They do not encrypt the backup, authenticate its
creator, or prove the snapshot was logically consistent.

## Included state

When present, the backup tool includes:

- `.env`;
- `data/open-webui/`;
- `data/chroma/`;
- `data/ollama/`;
- `state/`;
- `config/models.lock.yaml`;
- `config/rag.defaults.yaml`;
- compatible legacy lock files if present.

This preserves application, vector, model, and configuration state as one recovery set. It does
not include arbitrary files from `knowledge/inbox/`, external browser/download state, Docker image
layers, native macOS Ollama's separate model store, or external backup/snapshot systems. Add those
to the operator's broader recovery plan when applicable.

## Create a consistent backup

1. Stop new chats and uploads; wait for active work to finish.
2. Stop the project stack with `make down`.
3. Confirm no project process is writing the three `data/` trees.
4. Create the backup:

```bash
make backup
```

5. Note the printed archive path without opening or logging its contents.
6. Validate it immediately:

```bash
make restore-check BACKUP=backups/local-llm-backup-YYYYMMDDTHHMMSSZ.tar.gz
```

7. Move/copy the archive **and its manifest** to encrypted, access-controlled storage.
8. Restart the selected runtime mode and run a health/readiness check.

The implementation hashes files before/during archive creation and fails if an individual input
changes while it is being archived. Stopping the stack is still required for cross-file logical
consistency between Open WebUI and Chroma.

## What restore-check proves

`restore-check` performs no extraction. It rejects:

- a missing/invalid sidecar or unsupported manifest schema;
- archive-name or archive-checksum mismatch;
- absolute, parent-traversal, Windows-drive, backslash, empty, or duplicate member paths;
- symlinks, hard links, directories, and other non-regular members;
- members absent from the manifest or manifest records absent from the archive;
- file size or SHA-256 mismatch;
- unreadable/truncated tar data.

A passing check means the archive matches its sidecar and satisfies extraction-safety policy. It
does not prove the original data was healthy, a password is known, versions are compatible, disk
space is sufficient, or a restored application can answer a cited question.

## Restore drill

Use a disposable, access-controlled staging directory or host. Do not overwrite the active project
in place.

1. Verify the archive and manifest are both present and remain mode-restricted.
2. Run `restore-check` against the exact archive.
3. Compare manifest versions with [Model inventory](MODEL-INVENTORY.md) and the target runtime.
4. Create a fresh staging project with enough disk space and no production/real-data services
   running.
5. Extract only the validated archive into that empty staging project using a trusted local
   extraction tool that preserves the validated relative paths. The project intentionally keeps
   validation separate from extraction so an automated test never overwrites live data.
6. Confirm `.env` remains `0600`, all paths stay inside staging, and no symlink/device/special file
   appeared.
7. Start the matching pinned runtime in an isolated local environment.
8. Verify admin login, representative chat history, local model inventory, Chroma health, and the
   unique-fact browser/citation path.
9. Verify deletion/retention expectations and native Ollama state separately if that mode was used.
10. Destroy the staging copy securely or retain it under an explicit policy.

The current CLI intentionally exposes no extraction or apply command. This prevents an automated
test or casual operator action from overwriting live data. Any future automated restore must require
an empty/staging destination, a preceding successful `restore-check`, and two explicit apply and
confirmation guards; it must never become part of routine automated validation.

## Exercised encrypted restore drill: 2026-07-18

This is the accepted evidence record for one full, isolated restore rehearsal. It supplements the
procedure above; it does not turn `restore-check` into an extraction command or authorize restoring
over the active path.

### Snapshot and validation evidence

- FileVault was disabled on the test host, so a plaintext staging directory under
  `/private/tmp` was rejected. The operator instead created a one-time AES-256 encrypted APFS
  sparse bundle at
  `/Users/fortunevieyra/Documents/Github/ai-projects/.privacy-first-local-llm-restore-drill-20260718T102800Z.sparsebundle`.
  Its random 48-byte secret was held by the controller and supplied to `hdiutil` over standard
  input. The workflow did not intentionally write it to a file, argument, environment value, log,
  stdout, or stderr; this does not prove absence from OS paging, swap, or crash state.
- The image was initially mounted at
  `/Volumes/privacy-first-local-llm-restore-drill-20260718T102800Z`.
  `hdiutil info -plist` reported `image-encrypted=true`; the mount was writable, owned by the
  current user, and mode `0700`.
- Only this project was quiesced before the backup. The archive and manifest were created directly
  inside the encrypted mount and were both mode `0600`.
- Archive:
  `local-llm-backup-20260718T111410Z.tar.gz`, 5,778,437,366 bytes,
  SHA-256 `970c8f5f99522df9b5367a9a1bb344df452775ee2484dc2839ef6b04bbfe4840`.
  Its manifest was 27,824 bytes.
- `bin/local-llm restore-check` accepted all 138 regular files without extraction. The subsequent
  empty-destination staging extraction matched all 138 manifest hashes, found zero unsafe archive
  entries, preserved `.env` as `0600`, and found zero symlinks, devices, sockets, FIFOs, or paths
  escaping the staging root.
- Staging application source came from `git archive HEAD`, keeping the restore destination
  isolated from the working tree.

### Colima host-share failure and corrected mount

The first staging start from `/Volumes` failed because the Colima Virtualization.framework
(`vz`) VM did not share that host path. The relay's single-file bind appeared inside the VM as a
directory and restarted with:

```text
python3: can't find '__main__' module in '/opt/local-llm/offline_gateway.py'
```

The restored Ollama inventory also appeared empty for the same host-path visibility reason. This
was a staging mount-boundary failure, not evidence of archive corruption. The exact staging project
was stopped before retrying.

The same still-encrypted image was then remounted under Colima's shared workspace at
`/Users/fortunevieyra/Documents/Github/ai-projects/.privacy-first-local-llm-restore-drill-20260718T102800Z-mount`.
The corrected mount remained current-user-owned and mode `0700`, and
`hdiutil info -plist` again reported `image-encrypted=true`.

### Successful isolated acceptance

- Compose project: `privacy-first-local-llm-restore-drill`.
- Loopback endpoints: Open WebUI at `127.0.0.1:3100` and the Ollama offline relay at
  `127.0.0.1:11445`. No other staging service published a host port.
- Runtime mode: base plus offline Compose files, the `container-ollama` profile, a private
  restored `.env` plus a public-only staging override, and `--pull never`.
- All four staging services became healthy and the WebUI health endpoint returned HTTP 200.
- The four-entry Ollama inventory matched the snapshot. The application model digest prefixes were
  `85462619ee72` for embeddings, `0edcdef34593` for the active instruct model, and
  `359d7dd4bcda` for the retained rollback model; the unrelated pre-existing fourth model was
  preserved but not exercised.
- Authenticated login succeeded. The restored synthetic collection, uploaded file, and preserved
  cited chat were present. A fresh post-restore question returned the expected synthetic fact with
  a local source citation, no web link, and no visible reasoning trace.
- Stable staging knowledge, files, and chat routes produced no captured console errors.
- Both staging synthetic chats, the collection, and its uploaded-file record were deleted through
  the UI before staging teardown.

### Teardown and active recovery

The staging containers and network were removed. Colima's Virtualization.framework process still
held the encrypted image through file sharing after container teardown, so an ordinary detach
initially reported the image busy. Before stopping Colima, the operator confirmed that the only
four running Docker containers belonged to the active local-LLM project and that no unrelated
Docker workload was running.

The active project was stopped, Colima was stopped, and the encrypted image detached normally
without a force option. The operator verified that the image was no longer attached, removed the
exact staging mountpoint and sparse bundle, verified both were absent, restarted Colima, and
restarted the active project in cached-offline mode. The active synthetic collection, upload, and
chat were also deleted; a new unscoped chat did not retrieve the deleted synthetic fact. Final
`make health` and `make verify-offline` checks passed.

The one-time encrypted image, archive, manifest, and extracted staging copy were deliberately
destroyed after acceptance. That drill generation is not a retained recovery point and cannot be
used for a future restore.

### Explicit proof exclusions

This drill did **not** prove:

- overwrite or disaster recovery into the active data path; the active installation remained a
  separate recovery target throughout;
- recovery from an off-device or cloud backup, an external backup-service lifecycle, or a retained
  recovery generation;
- crash-consistent capture with live writers; the project was intentionally quiesced;
- restoration of the native macOS Ollama store; the drill used container Ollama;
- compatibility with different Open WebUI, Chroma, Ollama, model, or embedding versions;
- recovery of browser state, `knowledge/inbox/`, or any path excluded by the documented backup
  contract;
- handling of real user documents or conversations; acceptance used synthetic fixtures only;
- resilience to host loss, disk failure, lost encryption credentials, or an interrupted image
  detach.

## Disaster recovery to the active path

Only after a successful staging drill:

1. Stop the active stack and take a final incident/current-state snapshot if safe.
2. Move the current project data aside to a dated, access-controlled quarantine path; do not mix
   restored and current Open WebUI/Chroma directories.
3. Restore the verified set atomically as practical.
4. Reapply correct owner and restrictive permissions without making data world-readable.
5. Start the matching versions and models.
6. Run source/config audit, live runtime verification, and browser/citation acceptance separately.
7. Record which backup was used, why, validation result, runtime versions, data loss window, and
   quarantine/retention decision.

Rollback by stopping the failed restored stack and returning to the untouched quarantined set. Do
not repeatedly merge database directories.

## Embedding compatibility

The backup binds Chroma vectors to the embedding model and Open WebUI configuration recorded at the
time of creation. If the target intentionally uses another embedding model/revision, first restore
the compatible snapshot, then follow the full reindex process in [RAG design](RAG-DESIGN.md).
Never query restored old vectors with a new embedding model and call degraded retrieval a restore
success.

## Retention and encryption

- Keep at least one recent backup off the primary disk when the data warrants recovery.
- Use an encrypted destination; archive mode `0600` is not encryption.
- Separate backup access from routine application access where possible.
- Rotate backups under a documented recovery-point/retention schedule.
- Delete expired backups, manifests, filesystem snapshots, and staging restores together.
- Periodically perform a full staging restore, not only checksum validation.
- Do not sync private archives to a cloud destination without an explicit disclosure/encryption
  decision.

## Failure handling

| Failure | Response |
| --- | --- |
| Missing manifest | Treat archive as unverified; recover the matching sidecar or create a new backup |
| Checksum mismatch | Quarantine both files; do not extract; restore from another generation |
| Input changed during backup | Stop writers and create a fresh backup; do not keep partial output |
| Unsafe member/path | Treat as tampered/unsupported; do not bypass validation |
| Version/schema unsupported | Use a compatible tool/runtime or an explicit reviewed migration |
| Login works but RAG fails | Check Open WebUI/Chroma consistency and embedding identity; do not mix datasets |
| Native Ollama model missing | Restore/repull native model state separately; the container data path is different |
