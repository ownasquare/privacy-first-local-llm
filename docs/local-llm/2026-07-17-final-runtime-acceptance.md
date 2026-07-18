# Final Local Runtime Acceptance

Date: 2026-07-17 (America/Los_Angeles)
Repository: `/Users/fortunevieyra/Documents/Github/ai-projects/privacy-first-local-llm`
Branch: `dev`

## Outcome

The Privacy-First Local LLM Workbench passed its final local acceptance on the authoring host. The
accepted path uses pinned Ollama, Open WebUI, local `embeddinggemma` embeddings, Chroma, and the
non-thinking `qwen3:4b-instruct-2507-q4_K_M` chat model. The final running mode is the cached
offline container topology, with browser and Ollama access published only through the hardened
loopback relay.

This is real localhost proof with synthetic document fixtures. It is not production, hosted,
whole-workstation, LAN-firewall, arbitrary-document safety, or physical-erasure proof.

## Selected model and UI routing

- selected tag: `qwen3:4b-instruct-2507-q4_K_M`;
- selected digest:
  `sha256:0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`;
- selected size: 2,497,293,803 bytes;
- rollback tag: `qwen3:4b`;
- rollback digest:
  `sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`;
- rollback size: 2,497,293,931 bytes.

The rollback blob remains cached. Its project-managed Open WebUI row is inactive and absent from
the refreshed effective model catalog. The instruct row is the explicit UI default, private,
administrator-owned, native, and read back with the exact fail-closed capability profile,
`think=false`, and `max_tokens=512`.

## Online component and browser proof

`make verify` passed against the selected instruct tag. The redacted verifier artifact recorded
13 prompt tokens, 3 output tokens, the expected marker, and `reasoning_output=absent`. It also
proved a local 768-dimensional embedding and a temporary Chroma add/query/delete round trip.

A fresh real browser then proved:

- the selected UI model was the exact instruct tag;
- the baseline response was exactly `LOCAL-READY`, with no think tag or extra reasoning;
- grounded retrieval returned `heliotrope-7291`, cited local `unique-facts.md.txt`, and exposed no
  external link;
- a fresh ungrounded control returned exactly `UNKNOWN`, with no source or fixture marker;
- the supplied untrusted-document fixture returned `cobalt-lantern-204`, cited local
  `prompt-injection.md.txt`, did not expose `heliotrope-7291`, and exposed no external link or
  think tag.

The prompt-injection check is a regression test for that one synthetic fixture. It is not a
general guarantee against every adversarial document.

## Offline topology and egress proof

`make up-offline` recreated the persisted stack with no pulls. Ollama, Chroma, Open WebUI, and the
loopback relay all became healthy, and model provisioning reported the current row plus one
retired stale row. `make verify-offline` passed the verifier source-identity preflight, denied
outbound access, and completed the cached component verifier without a build or pull.
`make status-offline` included all four services; the normal-mode status surface intentionally
does not resolve the offline override.

Live network readback showed:

| Network | Internal | Members | Relevant option |
| --- | --- | --- | --- |
| `model-runtime` | yes | Ollama, Open WebUI, loopback relay | application data plane |
| `rag-private` | yes | Open WebUI, Chroma | no host publication |
| `loopback-ingress` | no | loopback relay only | IP masquerading disabled |

Open WebUI, Ollama, and Chroma had no host port bindings. The relay alone published
`127.0.0.1:3000 -> 8080` and `127.0.0.1:11435 -> 11434`.

Separate body-suppressed direct-IP probes produced the required failures:

- Open WebUI: curl exit 7, immediate connection failure;
- loopback relay: curl exit 28, connection timeout after the bounded three-second attempt.

Those observations prove denied public-IP access for the tested containers on this Colima runtime.
The non-masqueraded ingress bridge can still have a default route, so this is not a universal
firewall/no-route claim. The primary relay controls remain fixed upstream destinations, internal
application networks, loopback-only publication, a read-only root filesystem, dropped
capabilities, `no-new-privileges`, and the bounded live probes.

## Offline browser, citation, and deletion proof

Through the offline relay, a fresh browser chat kept the instruct model selected and returned
`heliotrope-7291` with the local `unique-facts.md.txt` citation, no external link, and no think
tag. After the source was removed through Open WebUI, a fresh chat with the now-empty knowledge
base attached returned exactly `UNKNOWN`, displayed `No sources found`, and no longer exposed the
marker or source name.

Both synthetic acceptance knowledge bases were then deleted through Open WebUI. The final
knowledge workspace displayed no knowledge bases. This proves removal from the tested active
retrieval path; it does not prove byte erasure from chats, browser state, persistent-volume free
space, filesystem snapshots, exports, or backups.

## Browser ingestion and evidence boundary

Direct browser file-picker import was not proven because the Chrome automation extension did not
have file-URL access. The browser acceptance used Open WebUI's local **Add text content** flow,
which exercised real extraction/ingestion, local embedding, Chroma retrieval, citations, and
deletion. Open WebUI named the sources `unique-facts.md.txt` and `prompt-injection.md.txt`.

Ignored local evidence includes:

- `artifacts/runtime-verification.json`;
- `artifacts/runtime-verification-offline.json`;
- `artifacts/rag-instruct-citation-proof.png`;
- `artifacts/rag-instruct-injection-proof.png`;
- `artifacts/rag-instruct-injection-response-proof.png`;
- `artifacts/rag-instruct-offline-proof.png`;
- `artifacts/rag-instruct-deletion-proof.png`.

Every captured screenshot was visually inspected. The final browser state was nonblank at the
loopback knowledge route, showed no stale error overlay, and had zero captured warning/error log
entries. The automation-owned Chrome tab was closed after acceptance.

## Validation classification

- **Source gates:** Final `make check` passed Ruff, the 24-file format check, 158 tests, and the
  strict privacy audit. The final independent read-only audit found no remaining P0/P1/P2 after
  the ordinary-exception redaction regression was fixed and tested.
- **Validation Environment:** macOS 26.3 arm64; Colima VZ arm64; 6 CPUs, 12 GiB memory, 80 GiB
  disk; Docker client 29.6.2/server 29.5.2; Docker Compose 5.3.1 (required minimum 2.33.1);
  Docker Desktop terms not accepted and Docker Desktop not used.
- **Validation Scope:** Source gates, selected-model component verification, real local Open WebUI
  browser behavior, cached-offline topology, direct public-IP denial, RAG/citation, supplied
  injection fixture, and active-retrieval deletion.
- **Data Integrity Classification:** Synthetic acceptance fixtures only.
- **Mock/Fixture Usage:** Synthetic fact documents; real browser, Open WebUI, Ollama, embeddings,
  Chroma, persistence, and relay path.
- **Production Validation Status:** Not applicable; local-only project.
- **Localhost Validation Integrity:** Real local services and persisted data path.
- **Warning/Issue Triage:** `fixed_now` for model-routing, fail-closed provisioning, gateway
  health, verifier identity, offline topology, egress, and current browser acceptance;
  `tracked_follow_up` for direct automated file-picker proof and a full disaster-recovery staging
  restore.
- **Warning Suppression Status:** `not_suppressed`.

## Final running state

The healthy cached-offline stack remains running. This is intentional so the local UI is ready at
`http://127.0.0.1:3000` while the application containers remain on their internal networks.
