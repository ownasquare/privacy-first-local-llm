# Support

## Before opening an issue

1. Read the [Quickstart](docs/local-llm/QUICKSTART.md) and
   [Troubleshooting](docs/local-llm/TROUBLESHOOTING.md).
2. Run `bin/local-llm doctor`, `make health`, and the status command for your active mode.
3. Search existing issues for the exact error and component version.
4. Retry only the failed, documented step; do not delete local data as a first response.

## What to include

- operating system and CPU architecture;
- Docker-compatible runtime and Compose versions;
- project version or commit;
- selected runtime mode;
- exact reproduction steps;
- expected and actual behavior; and
- the smallest redacted error excerpt that shows the failure.

Never include `.env`, passwords, secret keys, prompts, documents, chat exports, embeddings,
backups, full logs, personal paths, public IP addresses, or private model metadata. Replace local
paths and account names with neutral placeholders before posting.

Use the bug template for defects and the feature template for proposals. Questions about upstream
Open WebUI, Ollama, Chroma, Continue, or a model's behavior may need to be reported to that project
after this repository's configuration has been ruled out.

## Security reports

Do not open a public issue for a vulnerability or accidental data exposure. Follow the private
reporting guidance in [SECURITY.md](SECURITY.md).

Community support is best-effort. This public beta does not include response-time guarantees or
support for public internet exposure, mutually untrusted users, or regulated-data compliance.
