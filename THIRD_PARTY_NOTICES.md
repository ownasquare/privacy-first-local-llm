# Third-Party Notices

The MIT License in this repository applies only to project-owned source code and documentation.
It does not relicense third-party software, container images, extensions, or model weights.

This project downloads or connects to the components below but does not redistribute their images,
extensions, or model weights unless a release explicitly states otherwise. Each component remains
governed by its own license or terms. Review the license attached to the exact version or artifact
before redistribution or production use.

## Runtime components

- **Ollama 0.32.1** — [MIT License](https://github.com/ollama/ollama/blob/v0.32.1/LICENSE)
- **Chroma 1.5.9** — [Apache License 2.0](https://github.com/chroma-core/chroma/blob/1.5.9/LICENSE)
- **Open WebUI 0.10.2** —
  [Open WebUI License](https://github.com/open-webui/open-webui/blob/v0.10.2/LICENSE)

Open WebUI's license includes a branding condition. Do not alter, remove, obscure, or replace Open
WebUI branding unless the exact license permits it. The exception for deployments with no more
than 50 direct users in a rolling 30-day period applies only to that branding condition. This
project preserves Open WebUI attribution by default.

## Models

- **Qwen3-4B-Instruct-2507** —
  [Apache License 2.0](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/main/LICENSE)
- **Qwen2.5-Coder-1.5B** —
  [Apache License 2.0](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B/blob/main/LICENSE)
- **EmbeddingGemma** — [Gemma Terms of Use](https://ai.google.dev/gemma/terms)

EmbeddingGemma is subject to Google's Gemma Terms of Use and incorporated prohibited-use policy.
Anyone redistributing Gemma or a derivative must follow those distribution requirements, including
providing the agreement, applicable use restrictions, modification notices, and the required
notice for a non-hosted distribution:

> Gemma is provided under and subject to the Gemma Terms of Use found at
> ai.google.dev/gemma/terms

## Optional editor extension

- **Continue 1.2.22 for VS Code** —
  [Apache License 2.0](https://github.com/continuedev/continue/blob/v1.2.22-vscode/LICENSE)

Continue is installed separately. Its hosted services, telemetry, and any configured model provider
may have additional policies or terms.

## Release review

Before a release bundles any third-party artifact:

1. verify the license from the exact tag or artifact digest;
2. include every required license, notice, and attribution;
3. mark modifications where the applicable license requires it; and
4. recheck model-use and redistribution restrictions.
