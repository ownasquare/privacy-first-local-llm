# Offline Loopback Gateway Completion Record

Date: 2026-07-17
Branch state: uncommitted work on `dev`, based on `cd3be07`

## Outcome

Cached offline mode now keeps Open WebUI and Ollama on internal Docker networks while restoring
host access to `127.0.0.1` for both APIs. `compose.offline.yaml` removes the application services'
direct port publications and starts an offline-only TCP relay from the already-cached, pinned Open
WebUI image. The relay forwards only these source-defined destinations:

- relay port `8080` to `open-webui:8080`;
- relay port `11434` to `ollama:11434`.

The relay has no environment variable or command-line control for upstream destinations. Its only
accepted command argument is health-check mode. That check now sends bounded HTTP requests through
both local relay listeners: Open WebUI `/health` must return HTTP 200 with `status` exactly `true`,
and Ollama `/api/version` must return HTTP 200 with a nonblank version string no longer than 128
characters. It reads at most 16 KiB plus one sentinel byte, validates only status and JSON shape,
and never writes response bodies.

## Why This Changed

On the validated Colima/Docker runtime, making `model-runtime` internal correctly denied
application-container egress but also made direct host publications on Open WebUI and Ollama
unreachable. That prevented the post-start private model provisioner from reaching Open WebUI.
The gateway separates host ingress from the internal application data plane without reconnecting
either application container to an egress-capable network.

## Security Boundary

`offline-loopback-gateway` is the only dual-homed service. It joins the internal `model-runtime`
network and `loopback-ingress`; Open WebUI joins only `model-runtime` and internal `rag-private`,
Ollama joins only `model-runtime`, and Chroma remains unexposed on `rag-private`.

The ingress bridge is deliberately non-internal so Docker can publish host loopback ports, but it
sets `com.docker.network.bridge.enable_ip_masquerade=false`. The gateway therefore can still have
a default route; this configuration is not claimed as a universal no-route guarantee. The primary
controls are fixed relay upstreams, a read-only filesystem, dropped Linux capabilities,
`no-new-privileges`, a 64-process limit, hard-coded `127.0.0.1` host bindings, internal application
networks, and a live direct-IP egress-denial probe for both Open WebUI and the gateway. The Docker
daemon, host browser, and other host processes remain separate proof boundaries.

## Affected Files

- `compose.offline.yaml`: application port resets, gateway service, and hardened ingress bridge.
- `compose.yaml` and `compose.host-ollama.yaml`: source-identified verifier image/build inputs.
- `src/local_llm_ops/offline_gateway.py`: fixed-destination Python standard-library TCP relay.
- `src/local_llm_ops/privacy.py`: safe parsing for the official Compose `!reset` tag.
- `src/local_llm_ops/verifier_identity.py`: framed SHA-256 identity over the verifier Dockerfile,
  locked requirements, and runtime verifier source.
- `bin/verifier-source-sha256`: redacted standalone identity interface for Make.
- `Makefile`: offline app/gateway egress proof, mode-transition orphan cleanup, complete down
  cleanup, mode-aware offline status/log surfaces, deterministic verifier build, and cached-image
  preflight.
- `tests/contract/test_compose_contract.py`: topology, bridge-hardening, egress, and cleanup
  contracts.
- `tests/contract/test_project_contract.py`: verifier identity operator-script presence.
- `tests/unit/test_offline_gateway.py`: immutable-route and fixed-listener checks.
- `tests/unit/test_privacy.py`: safe Compose reset-tag parsing coverage.
- `tests/unit/test_verifier_identity.py`: deterministic hash, mutation, and missing-input coverage.
- `tests/runtime/Dockerfile`: verifier source identity image label.
- `docs/superpowers/plans/2026-07-17-offline-loopback-gateway.md`: implementation plan.
- `docs/superpowers/plans/2026-07-17-offline-proof-hardening.md`: proof-hardening plan.

## Validation Evidence

Source and Compose proof:

- focused unit/contract/privacy tests: `54 passed`;
- complete source suite after proof hardening: `145 passed`;
- Ruff focused lint: passed;
- Ruff focused formatting check: passed;
- strict static privacy audit: passed;
- resolved `compose.yaml` plus `compose.offline.yaml`, container-Ollama profile: passed.

Live local Colima proof using real cached project images, models, and persisted service data:

- `make up-offline`: all four application/gateway services became healthy; private model
  provisioning reported the existing managed model and completed successfully;
- host loopback health: Ollama and Open WebUI both passed through the gateway;
- runtime network readback: `model-runtime` was internal; Open WebUI had only `model-runtime` and
  `rag-private`; only the gateway also joined `loopback-ingress`;
- ingress readback: bridge IP masquerading was false and the default host bind was `127.0.0.1`;
- direct-IP outbound probes: denied from both `open-webui` and
  `offline-loopback-gateway`;
- cached offline component verifier: passed without pulls or builds;
- `make down`: removed the gateway container and `loopback-ingress`; targeted post-cleanup queries
  returned no matching resource, after which the healthy offline stack was restored.

This is local runtime evidence, not whole-workstation offline proof and not production proof. The
component verifier remains separate from browser-level citation and deletion acceptance.

## Source-Current Cached Verifier

The mutable `privacy-first-local-llm-verifier:local` cache is no longer accepted. Normal
`make verify` and `make verify-host` compute a deterministic SHA-256 from exactly:

- `tests/runtime/Dockerfile`;
- `tests/runtime/requirements.txt`;
- `tests/runtime/verify_stack.py`.

They build `privacy-first-local-llm-verifier:source-<sha256>` and write the same digest to the
`io.local-llm.verifier-source-sha256` image label. `make verify-offline-identity`, which runs before
the egress and component checks, requires both the deterministic tag and exact label. The offline
component start still uses `--no-build` and `--pull never`, and repeats the identity check before
running the verifier.

This prevents accidental use of a stale cached verifier after source changes. It is not
cryptographic anti-tamper against a privileged local Docker administrator, who can create or label
images and control the daemon. The proof is source-current cache identity under the local operator
trust boundary.

Source/build-only validation for this hardening pass:

- upstream gateway, verifier identity, privacy, and Compose focused suite: `81 passed`;
- strict privacy audit now rejects unsafe gateway ports, application port-reset drift, incorrect
  gateway/app network membership, shared ingress membership, enabled masquerading, and non-loopback
  default host binding;
- the source-current deterministic verifier image built without restarting or removing services;
- `make verify-offline-identity` accepted that image;
- the same target with an intentionally nonexistent verifier repository failed closed with exit 2.

## Final root lifecycle evidence

The root acceptance lane subsequently completed the live transition and left the healthy offline
stack running:

- `make up-offline` recreated Ollama, Chroma, Open WebUI, and the relay from cached artifacts; all
  four became healthy and post-start private model provisioning passed;
- `make verify-offline` accepted the exact source-current verifier image, denied outbound access
  for Open WebUI and the relay, and passed the cached component verifier without a pull or build;
- an explicit Open WebUI public-IP request failed with curl exit 7;
- an explicit relay public-IP request timed out with curl exit 28 after the bounded three-second
  connection attempt;
- live network inspection showed `model-runtime` and `rag-private` internal, only the relay on
  `loopback-ingress`, IP masquerading disabled there, and only the relay publishing
  `127.0.0.1:3000` and `127.0.0.1:11435`;
- a real browser query through the relay returned `heliotrope-7291` with the local citation and no
  think tag or external link;
- after deleting the source, a fresh attached-empty-knowledge query returned exactly `UNKNOWN`
  and displayed `No sources found`;
- both synthetic knowledge bases were deleted and the final workspace showed no knowledge.

These live results retain the security boundary above: they prove the tested application
containers and relay behavior on this Colima host, not a universal route/firewall guarantee and
not whole-workstation offline status. See
[`2026-07-17-final-runtime-acceptance.md`](2026-07-17-final-runtime-acceptance.md).
