# Release Policy

## Maturity

The project is a public beta. The portable container path is the supported onboarding baseline.
Native GPU, cached-offline, Continue, recovery, and hardware power-measurement paths require
separate host-specific validation.

## Versioning

Project-owned source follows Semantic Versioning:

- patch releases fix compatible behavior or documentation;
- minor releases add compatible workflows or supported modes; and
- major releases may change commands, state formats, privacy boundaries, or migration requirements.

Release tags use `vMAJOR.MINOR.PATCH`, such as `v0.1.0`, and must match `pyproject.toml` and the
changelog entry.

Pinned third-party versions and models have their own release cycles and licenses. A project
version does not imply that every upstream component follows the same compatibility policy.

## Release contents

Source releases include project-owned code, configuration, tests, UI assets, and documentation.
They do not include `.env`, local data, backups, runtime artifacts, container images, extensions,
or model weights. If a future release bundles a third-party artifact, its exact license, notices,
digest, and redistribution terms must be reviewed first.

Distribute this application as a GitHub source checkout, GitHub source archive, or the generated
source distribution. The operator command expects the adjacent Compose, configuration, UI, and
documentation files. Do not publish the generated wheel to PyPI or describe `pip install` as a
supported installation path unless those repository assets become a tested installed resource.

## Required release checks

1. Confirm the version, changelog, pinned images, and model inventory.
2. Run `make check` and build the source distribution with `uv build --sdist`.
3. Render the base, host-Ollama, offline, NVIDIA, and AMD Compose configurations.
4. Complete portable runtime health and component verification.
5. Complete the real chat and document/citation browser workflow.
6. When offline mode is claimed, run the source-current cached verifier and both bounded egress
   probes.
7. Recheck backup restoration when persistence or state formats changed.
8. Verify that public files contain no credentials, private artifacts, or maintainer-specific
   absolute paths.
9. Review [Third-party notices](../../THIRD_PARTY_NOTICES.md) against exact upstream tags.

Each release note must distinguish source checks, live runtime checks, browser proof, offline proof,
and any host mode that was not exercised.

## Upgrade and rollback

Read the changelog and upstream notes before upgrading. Back up local state, record current image
and model digests, change one dependency family at a time, and repeat the relevant proof layers.
Changing the embedding model requires a complete document reindex; never mix old and new vector
spaces. Keep the prior known-good version available until the review window closes.
