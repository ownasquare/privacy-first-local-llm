# Privacy-First Local LLM Workbench Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Build a reproducible, local-first chat and knowledge system using Ollama, Open WebUI, Ollama-hosted embeddings, and an external Chroma server, with explicit cost, privacy, lifecycle, and validation evidence.

**Architecture:** Open WebUI owns document ingestion, chunking, retrieval, citations, and the user experience. Ollama serves both the chat model and the embedding model; Chroma is an internal-only HTTP sidecar used by Open WebUI. A small Python operations toolkit creates configuration, audits privacy invariants, estimates real local costs, performs backups, and runs direct health/RAG component checks without introducing a second vector schema.

**Tech Stack:** Docker Compose, Ollama 0.32.1, Open WebUI 0.10.2, Chroma 1.5.9, Python 3.11+, pytest, Ruff, Continue.dev YAML.

---

## File map

- `compose.yaml`: normal loopback-only stack and model bootstrap profile.
- `compose.host-ollama.yaml`: native-host Ollama wiring and its distinct verifier.
- `compose.nvidia.yaml`, `compose.amd.yaml`: explicit Linux GPU overrides.
- `compose.offline.yaml`: cached runtime mode with an internal data network.
- `.env.example`: version, model, port, resource, and cost defaults with non-secret markers.
- `Makefile` and `bin/local-llm`: stable operator interface.
- `src/local_llm_ops/config.py`: dotenv parsing and configuration validation.
- `src/local_llm_ops/setup.py`: secret generation and data-directory initialization.
- `src/local_llm_ops/privacy.py`: static and resolved-Compose privacy policy audit.
- `src/local_llm_ops/cost.py`: electricity, hardware amortization, and API-equivalent calculations.
- `src/local_llm_ops/health.py`: bounded local HTTP checks with typed failures.
- `src/local_llm_ops/backup.py`: consistent, checksummed backup creation and guarded restore validation.
- `src/local_llm_ops/cli.py`: command routing and redacted output.
- `tests/unit/`: deterministic setup, privacy, cost, and backup tests.
- `tests/contract/`: Compose and documentation contract tests.
- `tests/runtime/`: opt-in Ollama, Chroma, Open WebUI, and component RAG checks.
- `knowledge/`: safe sample documents and instructions for UI ingestion.
- `.continue/config.yaml.example`: optional local chat, autocomplete, and embedding configuration.
- `docs/local-llm/`: architecture, privacy, cost, operations, testing, and completion evidence.

### Task 1: Lock configuration and privacy contracts

**Files:**
- Create: `pyproject.toml`
- Create: `tests/unit/test_config.py`
- Create: `tests/unit/test_privacy.py`
- Create: `tests/contract/test_project_contract.py`
- Create: `src/local_llm_ops/__init__.py`
- Create: `src/local_llm_ops/config.py`
- Create: `src/local_llm_ops/privacy.py`

- [x] **Step 1: Write failing configuration tests**

```python
def test_example_uses_local_models_and_loopback():
    values = load_dotenv(Path('.env.example'))
    assert values['CHAT_MODEL'] == 'qwen3:4b'
    assert values['EMBEDDING_MODEL'] == 'embeddinggemma'
    assert values['BIND_ADDRESS'] == '127.0.0.1'

def test_privacy_policy_rejects_public_bind():
    findings = audit_values({'BIND_ADDRESS': '0.0.0.0'})
    assert any(item.code == 'public-bind' for item in findings)
```

- [x] **Step 2: Run tests and confirm the imports fail**

Run: `python3 -m pytest tests/unit/test_config.py tests/unit/test_privacy.py -q`

Expected: collection fails because `local_llm_ops.config` and `local_llm_ops.privacy` do not exist.

- [x] **Step 3: Implement strict parsing and findings**

```python
@dataclass(frozen=True)
class Finding:
    code: str
    level: Literal['error', 'warning']
    message: str

def load_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        key, separator, value = line.partition('=')
        if not separator or not key.strip():
            raise ValueError(f'Invalid dotenv line for key position: {raw_line!r}')
        values[key.strip()] = value.strip().strip(chr(34)).strip(chr(39))
    return values
```

The privacy audit must require loopback binding, local model tags without `-cloud`, disabled Ollama cloud features, disabled OpenAI APIs, disabled web search/community sharing, offline Open WebUI mode, an internal-only Chroma port, and no committed `.env`.

- [x] **Step 4: Run focused tests**

Run: `python3 -m pytest tests/unit/test_config.py tests/unit/test_privacy.py -q`

Expected: all configuration and privacy tests pass.

### Task 2: Build idempotent local initialization

**Files:**
- Create: `.env.example`
- Create: `.gitignore`
- Create: `.dockerignore`
- Create: `src/local_llm_ops/setup.py`
- Create: `tests/unit/test_setup.py`

- [x] **Step 1: Write setup tests**

```python
def test_initialize_creates_private_env_without_secret_output(tmp_path, capsys):
    result = initialize(tmp_path, force=False)
    assert result.created is True
    assert (tmp_path / '.env').stat().st_mode & 0o777 == 0o600
    text = (tmp_path / '.env').read_text()
    assert 'GENERATE_' not in text
    assert 'WEBUI_SECRET_KEY=' in text
    assert 'WEBUI_ADMIN_PASSWORD=' in text
    assert 'WEBUI_SECRET_KEY' not in capsys.readouterr().out

def test_initialize_is_idempotent(tmp_path):
    first = initialize(tmp_path, force=False)
    second = initialize(tmp_path, force=False)
    assert first.created is True
    assert second.created is False
```

- [x] **Step 2: Run tests and confirm failure**

Run: `python3 -m pytest tests/unit/test_setup.py -q`

Expected: import failure for `local_llm_ops.setup`.

- [x] **Step 3: Implement setup**

```python
def initialize(root: Path, force: bool = False) -> SetupResult:
    destination = root / '.env'
    if destination.exists() and not force:
        return SetupResult(created=False, path=destination)
    rendered = (root / '.env.example').read_text(encoding='utf-8')
    rendered = rendered.replace('GENERATE_WEBUI_SECRET', secrets.token_hex(32))
    rendered = rendered.replace('GENERATE_ADMIN_PASSWORD', secrets.token_urlsafe(24))
    destination.write_text(rendered, encoding='utf-8')
    destination.chmod(0o600)
    for name in ('data/ollama', 'data/chroma', 'data/open-webui', 'backups', 'artifacts'):
        (root / name).mkdir(parents=True, exist_ok=True)
    return SetupResult(created=True, path=destination)
```

- [x] **Step 4: Verify setup tests and permissions**

Run: `python3 -m pytest tests/unit/test_setup.py -q`

Expected: all setup tests pass and captured output contains no generated values.

### Task 3: Compose the complete runtime topology

**Files:**
- Create: `compose.yaml`
- Create: `compose.nvidia.yaml`
- Create: `compose.amd.yaml`
- Create: `compose.offline.yaml`
- Create: `tests/contract/test_compose_contract.py`

- [x] **Step 1: Write Compose contract tests**

```python
def test_only_loopback_ui_and_ollama_are_published(compose):
    assert compose['services']['open-webui']['ports'] == ['127.0.0.1:3000:8080']
    assert compose['services']['ollama']['ports'] == ['127.0.0.1:11434:11434']
    assert 'ports' not in compose['services']['chroma']

def test_open_webui_uses_native_local_rag(compose):
    env = compose['services']['open-webui']['environment']
    assert env['VECTOR_DB'] == 'chroma'
    assert env['CHROMA_HTTP_HOST'] == 'chroma'
    assert env['RAG_EMBEDDING_ENGINE'] == 'ollama'
    assert env['RAG_OLLAMA_BASE_URL'] == 'http://ollama:11434'
```

- [x] **Step 2: Confirm contract failure before Compose files exist**

Run: `python3 -m pytest tests/contract/test_compose_contract.py -q`

Expected: tests fail because `compose.yaml` is missing.

- [x] **Step 3: Implement Compose services**

The normal stack must include:

```yaml
services:
  ollama:
    image: ${OLLAMA_IMAGE:-ollama/ollama:0.32.1}
    environment:
      OLLAMA_NO_CLOUD: '1'
      OLLAMA_MAX_LOADED_MODELS: '1'
      OLLAMA_NUM_PARALLEL: '1'
    ports:
      - '${BIND_ADDRESS:-127.0.0.1}:${OLLAMA_PORT:-11434}:11434'
  chroma:
    image: ${CHROMA_IMAGE:-chromadb/chroma:1.5.9}
    environment:
      CHROMA_PERSIST_PATH: /data
      CHROMA_ALLOW_RESET: 'false'
      CHROMA_LISTEN_ADDRESS: 0.0.0.0
      CHROMA_PORT: '8000'
  open-webui:
    image: ${OPEN_WEBUI_IMAGE:-ghcr.io/open-webui/open-webui:v0.10.2}
    environment:
      ENABLE_OPENAI_API: 'False'
      ENABLE_WEB_SEARCH: 'False'
      ENABLE_COMMUNITY_SHARING: 'False'
      OFFLINE_MODE: 'True'
      VECTOR_DB: chroma
      CHROMA_HTTP_HOST: chroma
      RAG_EMBEDDING_ENGINE: ollama
      RAG_OLLAMA_BASE_URL: http://ollama:11434
```

Add one-shot chat and embedding model pull services under the `bootstrap` profile, health checks for all three long-running services, restart policies, log rotation, persistent bind mounts, an egress-capable model plane, and an always-internal RAG plane. The offline override also marks the model plane internal after images and model blobs are cached, while `make up-offline` forbids implicit image pulls.

- [x] **Step 4: Run static Compose contract tests**

Run: `python3 -m pytest tests/contract/test_compose_contract.py -q`

Expected: all static topology and privacy assertions pass. If Docker Compose is installed, also run `docker compose config --quiet` and expect exit code 0.

### Task 4: Implement cost, health, and privacy operations

**Files:**
- Create: `src/local_llm_ops/cost.py`
- Create: `src/local_llm_ops/health.py`
- Create: `src/local_llm_ops/cli.py`
- Create: `bin/local-llm`
- Create: `Makefile`
- Create: `tests/unit/test_cost.py`
- Create: `tests/unit/test_health.py`
- Create: `tests/unit/test_cli.py`

- [x] **Step 1: Write deterministic calculation and HTTP tests**

```python
def test_cost_report_counts_non_cloud_costs():
    report = calculate_costs(hours=10, active_watts=80, electricity_rate=0.30,
                             hardware_cost=1600, hardware_years=4,
                             monthly_input_tokens=2_000_000,
                             monthly_output_tokens=500_000,
                             cloud_input_per_million=3.0,
                             cloud_output_per_million=15.0)
    assert report.electricity_cost == Decimal('0.2400')
    assert report.cloud_equivalent == Decimal('13.5000')
    assert report.local_total > report.electricity_cost

def test_health_rejects_non_loopback_url():
    with pytest.raises(ValueError, match='loopback'):
        check_json('https://example.com/health', timeout=1)
```

- [x] **Step 2: Run focused tests and confirm missing implementations**

Run: `python3 -m pytest tests/unit/test_cost.py tests/unit/test_health.py tests/unit/test_cli.py -q`

Expected: imports fail for the three operations modules.

- [x] **Step 3: Implement bounded operations**

Use `Decimal` for money, refuse negative inputs, report electricity and amortization separately, and label cloud figures as user-supplied comparisons. Health checks must allow only loopback host URLs from the host CLI, use explicit timeouts, parse JSON defensively, never retry non-transient 4xx responses, and never print response bodies.

The CLI commands are `init`, `doctor`, `health`, `privacy`, `cost`, `backup`, and `restore-check`. `bin/local-llm` resolves the repository root and invokes `python3 -m local_llm_ops.cli` with `PYTHONPATH=src`.

- [x] **Step 4: Run operations tests**

Run: `python3 -m pytest tests/unit/test_cost.py tests/unit/test_health.py tests/unit/test_cli.py -q`

Expected: all operations tests pass.

### Task 5: Add consistent backup and guarded restore validation

**Files:**
- Create: `src/local_llm_ops/backup.py`
- Create: `tests/unit/test_backup.py`
- Create: `docs/local-llm/BACKUP-RESTORE.md`

- [x] **Step 1: Write backup tests**

```python
def test_backup_writes_manifest_and_checksum(tmp_path):
    archive = create_backup(project_root=fixture_project(tmp_path), output_dir=tmp_path / 'out')
    assert archive.mode & 0o777 == 0o600
    manifest = inspect_backup(archive)
    assert manifest.schema_version == 1
    assert manifest.sha256

def test_restore_check_rejects_modified_archive(tmp_path):
    archive = create_backup(project_root=fixture_project(tmp_path), output_dir=tmp_path / 'out')
    archive.write_bytes(archive.read_bytes() + b'changed')
    with pytest.raises(BackupIntegrityError):
        validate_restore(archive)
```

- [x] **Step 2: Confirm tests fail**

Run: `python3 -m pytest tests/unit/test_backup.py -q`

Expected: import failure for `local_llm_ops.backup`.

- [x] **Step 3: Implement archive safety**

Create a gzipped tar containing `.env`, `data/open-webui`, `data/chroma`, `data/ollama`, `state`, and model/config lock files. Reject symlinks and paths escaping the project root. Write a sidecar manifest with timestamp, file list, per-file SHA-256, archive SHA-256, and project versions. Restore validation must reject absolute paths, parent traversal, checksum mismatch, and an unsupported schema before any extraction. Actual extraction is deliberately excluded from the CLI and must occur only in an empty, isolated staging destination after validation.

- [x] **Step 4: Run backup tests**

Run: `python3 -m pytest tests/unit/test_backup.py -q`

Expected: backup creation, checksum, traversal rejection, and restore validation tests pass.

### Task 6: Prove direct local RAG components and supply fixtures

**Files:**
- Create: `tests/runtime/Dockerfile`
- Create: `tests/runtime/requirements.txt`
- Create: `tests/runtime/verify_stack.py`
- Create: `tests/fixtures/unique-facts.md`
- Create: `tests/fixtures/prompt-injection.md`
- Create: `knowledge/README.md`
- Create: `knowledge/inbox/.gitkeep`

- [x] **Step 1: Add contract tests for runtime verifier wiring and redaction**

```python
def test_live_verifier_is_opt_in_and_redacted_by_contract():
    verifier = compose['services']['verifier']
    assert verifier['profiles'] == ['verify']
    script = Path('tests/runtime/verify_stack.py').read_text()
    assert 'not Open WebUI black-box citation proof' in script
```

- [x] **Step 2: Implement the opt-in verifier**

The verifier waits with capped exponential backoff, verifies Ollama tags, calls `/api/embed`, runs a Chroma temporary collection add/query/delete cycle with the same vector, checks Open WebUI `/health`, and records a redacted JSON artifact. It must delete the temporary collection in `finally`, avoid logging prompts or document bodies, and exit nonzero when any layer is unavailable.

- [x] **Step 3: Run source-level verifier contracts**

Run: `python3 -m pytest tests/contract/test_compose_contract.py -q`

Expected: profile isolation, container/native endpoint separation, cleanup intent, and redaction contracts pass without claiming a live run.

- [x] **Step 4: Classify live verifier truthfully against available prerequisites**

Run: `make bootstrap`, `make up`, and `make verify` for container Ollama, or `make up-host` and `make verify-host` for native Ollama.

Expected: Ollama generation and embeddings, Chroma round-trip, and Open WebUI health pass. On a machine without Docker/Ollama, record this layer as not run rather than passed.

Observed on the authoring host: Docker and Ollama were absent, so this layer was recorded as not
run and remains an inventory item in the continuation handoff.

### Task 7: Add optional Continue.dev integration and operator documentation

**Files:**
- Create: `.continue/config.yaml.example`
- Create: `README.md`
- Create: `SECURITY.md`
- Create: `docs/local-llm/ARCHITECTURE.md`
- Create: `docs/local-llm/QUICKSTART.md`
- Create: `docs/local-llm/PRIVACY-THREAT-MODEL.md`
- Create: `docs/local-llm/COST-PRIVACY.md`
- Create: `docs/local-llm/RAG-DESIGN.md`
- Create: `docs/local-llm/OPERATIONS.md`
- Create: `docs/local-llm/TESTING.md`
- Create: `docs/local-llm/TROUBLESHOOTING.md`
- Create: `docs/local-llm/decisions/0001-native-open-webui-rag.md`
- Create: `docs/local-llm/decisions/0002-network-isolation.md`
- Create: `docs/local-llm/decisions/0003-version-and-model-pinning.md`

- [x] **Step 1: Write documentation contract tests**

```python
def test_readme_names_real_costs_and_proof_boundaries():
    readme = Path('README.md').read_text()
    for phrase in ('electricity', 'hardware', 'initial download', 'live runtime proof'):
        assert phrase in readme.lower()

def test_continue_is_local_only():
    config = Path('.continue/config.yaml.example').read_text()
    assert 'provider: ollama' in config
    assert 'http://127.0.0.1:11434' in config
    assert 'apiKey' not in config
```

- [x] **Step 2: Write concise operator docs**

Document the one-command bootstrap, native Apple Silicon mode, Docker CPU mode, Linux GPU overrides, initial admin access, upload-and-cite flow, model changes and mandatory reindexing, health/readiness distinction, backup/restore, complete data inventory, zero-cloud-token-charge claim boundary, and runtime validation status.

- [x] **Step 3: Run documentation contracts**

Run: `python3 -m pytest tests/contract/test_project_contract.py -q`

Expected: required docs, links, privacy language, cost caveats, Continue configuration, and proof labels all pass.

### Task 8: Validate, document completion, and hand off

**Files:**
- Create: `docs/local-llm/2026-07-17-build-completion.md`
- Create: `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc`

- [x] **Step 1: Run the complete available suite**

Run: `python3 -m pytest -q`

Expected: all source-level unit and contract tests pass; live tests skip only when their explicit opt-in flag or runtime dependencies are absent.

- [x] **Step 2: Run static quality gates**

Run: `uv run ruff check src tests` and `uv run ruff format --check src tests`.

Expected: no lint or format failures.

- [x] **Step 3: Run project audits**

Run: `bin/local-llm privacy --strict`, `bin/local-llm doctor`, and, when available, `docker compose config --quiet`.

Expected: the strict privacy audit passes. Doctor may report Docker/Ollama as missing on this host and must classify those as runtime prerequisites, not source defects.

- [x] **Step 4: Write truthful completion evidence**

Record every changed file group, exact validation command and result, pinned versions, local/source/live proof boundaries, runtime prerequisites, no-deploy status, and the next acceptance sequence in `docs/local-llm/2026-07-17-build-completion.md`.

- [x] **Step 5: Create the 12-section continuation package**

Read the home post-chat handoff rule in full, inventory remaining integration items with the required per-item fields, and write the required `.mdc` under `docs/handoffs/` with confidence and freshness tags. Because this is a single-project thread, that file is the repo-local mirror and must be linked in the final response.

## Self-review result

- Spec coverage: Ollama runtime, Open WebUI interface, local Ollama embeddings, external Chroma, optional Continue.dev, privacy controls, cost accounting, lifecycle tooling, tests, and documentation each map to a task.
- Placeholder scan: every task names exact files, commands, expected results, and implementation behavior.
- Type consistency: `Finding`, `SetupResult`, cost report values, health checks, backup manifest, and CLI command names are consistent across tests and implementations.
