# ADR 0002: Use Layered Network Isolation

- Status: Accepted
- Date: 2026-07-17
- Decision owners: Project maintainers

## Context

The UI must be reachable from the local browser and optional Continue.dev must be able to reach
Ollama. Chroma v1 no longer provides built-in authentication implementations. Initial provisioning
requires registry/model downloads, while cached operation should support a stronger no-egress
container boundary. Native macOS Ollama is useful for Apple Silicon but runs outside Compose.

A single flat bridge would give Chroma unnecessary reachability to the model/bootstrap network and
make the offline boundary harder to state precisely.

## Decision

Use two Compose networks:

1. **`rag-private`** is always `internal: true`. It connects only the RAG peers that need it:
   Chroma, Open WebUI, and the opt-in verifier. Chroma has no host port.
2. **`model-runtime`** connects Ollama, model pull jobs, Open WebUI, and the verifier. It allows
   bootstrap egress in normal mode and becomes `internal: true` under `compose.offline.yaml` after
   images/models are cached.

Publish Open WebUI and container Ollama only on `127.0.0.1`. Do not publish Chroma. Keep application
controls—Ollama cloud disabled, external APIs/search/fetch/telemetry disabled, and Open WebUI
offline flags—as defense in depth rather than the sole network proof.

Native macOS Ollama is a separate boundary: Open WebUI connects through
`host.docker.internal:11434`, and the Ollama host bind/firewall/egress must be proved independently.
Container-only offline evidence does not cover it.

## Consequences

Benefits:

- Chroma is unreachable from host/LAN through a published port and cannot initiate ordinary
  internet traffic through its private network;
- model download capability is isolated to the network that needs it;
- offline mode is an explicit topology change, not only an application preference;
- claims can distinguish RAG-private, container-offline, loopback, and native-host boundaries.

Costs and risks:

- Open WebUI and verifier attach to both networks, so compromise of either remains a bridge risk;
- Docker daemon/root can inspect or alter all networks and data;
- host port publication and `internal` network behavior require live verification on the actual
  Docker platform;
- native host mode may require a wider Ollama bind than default loopback and therefore a firewall;
- browser, Docker daemon, OS services, and extensions remain outside Compose isolation.

## Rejected alternatives

### Application flags only

Rejected because `OFFLINE_MODE`, disabled features, and `OLLAMA_NO_CLOUD` can drift or be bypassed by
other process behavior. Network policy provides a stronger container boundary.

### One Compose network

Rejected because it grants unnecessary connectivity and cannot keep Chroma permanently isolated
while allowing only the bootstrap/model plane temporary egress.

### Chroma host publication plus legacy auth variables

Rejected because current Chroma v1 removed built-in authentication implementations; legacy auth
variables are not a valid control.

### Public/LAN bind for convenience

Rejected because the project has no reviewed TLS gateway, identity provider, authorization model,
rate limiting, or internet-facing threat model.

## Required proof

- Source-level: Compose contracts show loopback publications, no Chroma port, the two networks, and
  their internal settings/override.
- Live runtime: expected peers connect, Chroma is unreachable from host/LAN, loopback UI/Ollama work,
  and an offline container egress probe fails.
- Native-host: separate Ollama bind/firewall and peer-denial evidence.
- Browser/citation: product workflow still succeeds under the selected topology.

## Revisit when

The project becomes multi-host/multi-user, Chroma moves outside Compose, remote access is required,
or Docker networking behavior/platform changes. That requires a new authenticated/TLS gateway and
threat model rather than changing `BIND_ADDRESS` casually.

## References

- [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Chroma server environment variables](https://docs.trychroma.com/reference/server-env-vars)
- [Chroma v1 migration and authentication removal](https://docs.trychroma.com/docs/overview/migration)
- [Ollama FAQ](https://docs.ollama.com/faq)

