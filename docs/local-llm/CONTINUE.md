# Optional Continue.dev setup

Continue adds local editor chat, edit/apply, autocomplete, and embeddings to Visual Studio Code.
It is optional: the Private Workbench and Open WebUI document workflow do not depend on it.

Continue has its own code index and extension permissions. It does not share Open WebUI's Chroma
collections.

## Before installation

1. Complete the normal `make first-run` path.
2. Confirm the intended Ollama endpoint is loopback-only.
3. Confirm the chat, autocomplete, and embedding model tags are present.
4. Review the extension version and disable automatic updates for that extension.
5. Open a non-sensitive test repository first.

The reviewed acceptance version is `continue.continue@1.2.22`. A newer version requires a fresh
settings, permission, provider, and egress review.

## Privacy-focused VS Code settings

Merge these keys into Visual Studio Code **User Settings (JSON)**. Preserve unrelated settings.

```json
{
  "continue.telemetryEnabled": false,
  "continue.pauseCodebaseIndexOnStart": true,
  "continue.enableTabAutocomplete": false,
  "continue.enableNextEdit": false,
  "continue.showInlineTip": false,
  "continue.disableQuickFix": true,
  "continue.enableConsole": false
}
```

Autocomplete and indexing are deliberately off at first. Enable one feature at a time after its
local provider and data boundary have been reviewed.

## Local provider configuration

Review `.continue/config.yaml.example`. It defines exactly three Ollama role groups:

- Qwen3 Instruct for `chat`, `edit`, and `apply`;
- Qwen2.5-Coder for `autocomplete`;
- EmbeddingGemma for `embed`.

Continue does not expand shell variables in YAML. Replace each `apiBase` value when the active
Ollama loopback port differs from the example. Normal container mode commonly uses
`http://127.0.0.1:11434`; the cached-offline relay may use the configured alternate port.

Back up an existing Continue configuration, then copy the reviewed example:

```bash
cp .continue/config.yaml.example "$HOME/.continue/config.yaml"
chmod 600 "$HOME/.continue/config.yaml"
```

Do not add:

- a hosted model or API key;
- an MCP server;
- a documentation crawler;
- a remote reranker;
- a cloud embedding provider;
- a non-loopback `apiBase`.

## Repository exclusions

The tracked `.continueignore` excludes:

- `.env` and credential-like files;
- private Open WebUI, Chroma, and Ollama data;
- backups and state manifests;
- generated evidence and test output;
- caches and local tool state.

Exclusions reduce automatic indexing exposure. They do not stop someone from manually selecting,
opening, or pasting sensitive content into the extension.

## Verify

1. Reload the Continue extension.
2. Confirm the configuration shows only the three local Ollama providers.
3. Confirm telemetry, indexing-on-start, autocomplete, and next-edit remain off.
4. Send one harmless request from a non-sensitive test file.
5. Confirm the response comes from the selected local model.
6. If egress evidence is required, run:

```bash
make observe-continue-egress
```

The observer records endpoint buckets and byte counts, not prompts or file contents. Its passing
warm observation proves the bounded Continue extension-host sample only. Startup traffic, other
extensions, the browser, Visual Studio Code as a whole, and the workstation remain separate proof
boundaries.

## Removal

To stop using Continue:

1. disable or uninstall the extension;
2. close the project window;
3. remove or archive its user configuration and local index according to your retention policy;
4. confirm no Continue extension host remains active;
5. leave unrelated Visual Studio Code settings and extensions unchanged.

See the official [Continue Ollama provider guide](https://docs.continue.dev/customize/model-providers/ollama/)
for provider syntax. Apply this project's stricter local-only boundary when upstream examples show
remote services.
