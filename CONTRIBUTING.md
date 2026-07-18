# Contributing

Thanks for helping make private local AI easier to run and understand. Changes should keep the
core workflow—chat and document questions—simple while preserving explicit privacy boundaries.

## Start here

1. Read the [Quickstart](docs/local-llm/QUICKSTART.md) and
   [privacy threat model](docs/local-llm/PRIVACY-THREAT-MODEL.md).
2. Open an issue before a large behavior, dependency, data-format, or network-boundary change.
3. Create a focused branch and avoid mixing unrelated cleanup into the same pull request.
4. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then install the locked
   development tools with `make sync`.
5. Run `make check` before opening a pull request.

Never commit `.env`, `data/`, `backups/`, local documents, model blobs, runtime artifacts, or logs
containing prompts or credentials.

## Change expectations

- Keep Open WebUI, Ollama, and Chroma versions explicit.
- Keep normal published ports on exact IPv4 loopback and Chroma unexposed.
- Preserve signup, remote-provider, web-access, telemetry, and cloud-model restrictions unless a
  reviewed design intentionally changes the product boundary.
- Do not describe static checks as live proof, browser checks as network proof, or estimated energy
  as measured wall power.
- Update user documentation when a command, workflow, state location, or limitation changes.
- Add a decision record for changes to trust boundaries, persistence, RAG ownership, model pins, or
  the everyday product surface.

See [Extending the project](docs/local-llm/EXTENDING.md) for the repository map and invariants.

## Validation

Run the smallest relevant checks while working, then the full source suite:

```bash
make check
```

For Compose changes, render every affected mode. For runtime changes, report which live mode was
exercised. For UI changes, check keyboard behavior, focus, reduced motion, desktop/tablet/mobile
layouts, and light/dark themes. The document citation flow remains a real browser acceptance step.

Pull requests should state:

- the user problem being solved;
- the files and behavior changed;
- the proof layers actually exercised;
- remaining risks or untested host modes; and
- any migration, reindex, backup, or rollback requirement.

## Style

- Python targets 3.11 and is formatted and linted with Ruff.
- Prefer plain language and small interfaces over additional dashboards or settings.
- Use accessible native controls before custom interaction patterns.
- Keep documentation concise; use links and disclosure sections for optional depth.

## License

By contributing, you agree that project-owned contributions may be distributed under this
repository's [MIT License](LICENSE). Do not contribute third-party code, model files, or assets
unless their license and required notices are understood and included.
