# Removal and Data Retention

Stopping the workbench is intentionally different from deleting it.

| Goal | Action | Data kept |
| --- | --- | --- |
| Pause work | `make down` | All configuration, chats, documents, vectors, and models |
| Remove the application code | Stop, back up, then move the verified project directory to Trash | Any separately retained backup; native Ollama and editor data remain separate |
| Remove all related local data | Complete the inventory below and delete each exact location deliberately | Only the locations you explicitly retain |

There is no automated “purge everything” target. A broad cleanup command is too easy to point at
the wrong workspace or backup.

## Before removal

1. Export any conversation or document state you need through the supported UI.
2. Stop new chats and indexing, then run `make down`.
3. Create and validate a final backup if retention is required.
4. Confirm the exact project directory and backup destinations before moving anything to Trash.
5. Record whether you used container Ollama, native Ollama, Continue, or an external recovery copy.

## Project-managed locations

The repository contains or creates these private locations:

- `.env` — local credentials and settings;
- `data/open-webui/` — accounts, chats, uploads, and application state;
- `data/chroma/` — vectors, chunks, metadata, and Chroma state;
- `data/ollama/` — the container Ollama model store;
- `knowledge/inbox/` — staged private source files;
- `backups/`, `artifacts/`, and `state/` — recovery and operational records.

After a verified stop and retention decision, moving the **exact project directory** to the
operating system's Trash removes these project-managed copies. Empty the Trash only after checking
the retained backup. Do not use a recursive deletion command with a home directory, workspace
root, unresolved variable, wildcard, or guessed path.

## Data outside the project

- **Container images and build cache:** the container engine may retain downloaded images and
  caches after the project directory is gone. Inspect them by exact image name/digest and remove
  only artifacts not used by another project.
- **Native Ollama:** models pulled by native Ollama live in its own user-level store. Removing this
  repository does not remove them; use Ollama's documented inventory and exact model-removal flow.
- **Continue:** its extension, user configuration, and local index are outside this repository.
  Follow [Continue setup](CONTINUE.md#removal) and preserve unrelated editor settings.
- **External recovery copies:** encrypted archives remain wherever you placed them. Apply the
  retention policy separately and verify that the recovery secret is not stranded.
- **Browser data:** sessions and site storage may remain in the browser profile until cleared.

## Completion check

Removal is complete only when the intended code, project data, optional editor data, model stores,
browser state, container artifacts, and backup generations have each been marked **removed** or
**retained intentionally**. “Services are stopped” is not evidence that data was deleted, and
logical deletion is not a claim of physical-media erasure.
