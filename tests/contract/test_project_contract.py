from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_required_project_surfaces_exist() -> None:
    required = (
        "README.md",
        "LICENSE",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SUPPORT.md",
        "THIRD_PARTY_NOTICES.md",
        "SECURITY.md",
        "AGENTS.md",
        ".env.example",
        "compose.yaml",
        "compose.offline.yaml",
        "Makefile",
        "bin/local-llm",
        "bin/verifier-source-sha256",
        ".continueignore",
        ".continue/config.yaml.example",
        "src/local_llm_ops/benchmark.py",
        "src/local_llm_ops/continue_egress.py",
        "docs/local-llm/ARCHITECTURE.md",
        "docs/local-llm/QUICKSTART.md",
        "docs/local-llm/PRIVACY-THREAT-MODEL.md",
        "docs/local-llm/COST-PRIVACY.md",
        "docs/local-llm/RAG-DESIGN.md",
        "docs/local-llm/OPERATIONS.md",
        "docs/local-llm/BACKUP-RESTORE.md",
        "docs/local-llm/TESTING.md",
        "docs/local-llm/TROUBLESHOOTING.md",
        "docs/local-llm/MODEL-INVENTORY.md",
        "docs/local-llm/CONTINUE.md",
        "docs/local-llm/EXTENDING.md",
        "docs/local-llm/RELEASES.md",
        "docs/local-llm/UNINSTALL.md",
        "docs/local-llm/decisions/0005-companion-product-home.md",
        "docs/local-llm/2026-07-18-phase-2-product-home.md",
        "docs/images/private-workbench.png",
        "ui/workbench/index.html",
        "ui/workbench/styles.css",
        "ui/workbench/app.js",
        "ui/workbench/mark.svg",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/pull_request_template.md",
        ".github/workflows/ci.yml",
    )
    missing = [name for name in required if not (ROOT / name).is_file()]
    assert not missing, f"Missing required files: {missing}"


def test_generated_secrets_are_excluded_from_git() -> None:
    ignore_lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in ignore_lines
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "WEBUI_SECRET_KEY=GENERATE_WEBUI_SECRET" in example
    assert "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD" in example
    assert "WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD" in example
    assert "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid" in example


def test_sensitive_runtime_inputs_are_ignored(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text(
        (ROOT / ".gitignore").read_text(encoding="utf-8"), encoding="utf-8"
    )
    sensitive = (
        ".env",
        "knowledge/inbox/private.pdf",
        "state/runtime.json",
        "state/manifests/runtime.json",
        "artifacts/performance-baseline.json",
    )
    retained = ("knowledge/inbox/.gitkeep", "state/manifests/.gitkeep")
    for name in (*sensitive, *retained):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()

    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    for name in sensitive:
        result = subprocess.run(
            ["git", "-C", str(tmp_path), "check-ignore", "--quiet", "--no-index", name],
            check=False,
        )
        assert result.returncode == 0, f"Expected Git to ignore {name}"
    for name in retained:
        result = subprocess.run(
            ["git", "-C", str(tmp_path), "check-ignore", "--quiet", "--no-index", name],
            check=False,
        )
        assert result.returncode == 1, f"Expected Git to retain {name}"

    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "knowledge/inbox" in dockerignore
    assert "state" in dockerignore


def test_continue_configuration_has_no_remote_provider_or_key() -> None:
    config = (ROOT / ".continue/config.yaml.example").read_text(encoding="utf-8")
    assert config.count("provider: ollama") == 3
    assert config.count("http://127.0.0.1:11434") == 3
    assert "apiKey" not in config
    assert "https://" not in config
    assert "rerank" not in config


def test_benchmark_surface_is_redaction_safe_and_repeatable() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    cli = (ROOT / "src/local_llm_ops/cli.py").read_text(encoding="utf-8")
    benchmark = (ROOT / "src/local_llm_ops/benchmark.py").read_text(encoding="utf-8")

    assert "benchmark: ##" in makefile
    assert "--estimated-active-watts 80" in makefile
    assert "benchmark_parser = subparsers.add_parser" in cli
    assert '"benchmark", help=' in cli.replace("\n", " ")
    for invariant in (
        '"stream": False',
        '"think": False',
        '"temperature": 0',
        '"num_predict": output_tokens',
        '"estimated_not_measured"',
        '"not_run"',
        "ProxyHandler({})",
    ):
        assert invariant in benchmark


def test_daily_user_and_continue_egress_operator_surfaces_exist() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    cli = (ROOT / "src/local_llm_ops/cli.py").read_text(encoding="utf-8")
    observer = (ROOT / "src/local_llm_ops/continue_egress.py").read_text(encoding="utf-8")

    assert "provision-user: init ##" in makefile
    assert "observe-continue-egress: ##" in makefile
    assert '"provision-user", help=' in cli.replace("\n", " ")
    assert '"observe-continue-egress", help=' in cli.replace("\n", " ")
    for invariant in (
        '"/usr/bin/nettop"',
        '"127.0.0.1"',
        "11435",
        '"pass_bounded_observation"',
        "raw",
    ):
        assert invariant in observer


def test_readme_states_costs_and_proof_boundaries() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    for phrase in (
        "electricity",
        "hardware",
        "first download",
        "source-level",
        "live runtime",
        "browser",
    ):
        assert phrase in readme


def test_public_onboarding_and_source_distribution_metadata_are_coherent() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quickstart = (ROOT / "docs/local-llm/QUICKSTART.md").read_text(encoding="utf-8")
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    releases = (ROOT / "docs/local-llm/RELEASES.md").read_text(encoding="utf-8")

    assert "make first-run" in readme
    assert "make first-run" in quickstart
    assert "first-run: ##" in makefile
    assert "WEBUI_STANDARD_USER_EMAIL" in readme
    assert 'readme = "README.md"' in project
    assert 'license = "MIT"' in project
    assert 'Homepage = "https://github.com/ownasquare/privacy-first-local-llm"' in project
    assert 'Issues = "https://github.com/ownasquare/privacy-first-local-llm/issues"' in project
    assert "[project.scripts]" not in project
    assert "run: make check" in ci
    assert "run: uv build --sdist" in ci
    assert "not a standalone `pip` package" in readme
    assert "Do not publish the generated wheel to PyPI" in releases


def test_public_sources_do_not_expose_private_or_cross_project_identifiers() -> None:
    excluded_directories = {
        ".git",
        ".venv",
        ".pytest_cache",
        ".ruff_cache",
        "artifacts",
        "backups",
        "build",
        "data",
        "dist",
        "state",
    }
    public_suffixes = {
        ".css",
        ".html",
        ".js",
        ".md",
        ".mdc",
        ".py",
        ".toml",
        ".yaml",
        ".yml",
    }
    private_home = re.compile(r"/(?:" + "Users|home" + r")/[A-Za-z0-9._-]+")
    forbidden_names = (
        "fortune" + "vieyra",
        "bel" + "aded.com",
        "ticket" + "tune",
        "atlas-agent-" + "smoke",
    )
    failures: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in excluded_directories for part in path.parts):
            continue
        if path.name != "Makefile" and path.suffix not in public_suffixes:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        has_forbidden_name = any(name.lower() in text.lower() for name in forbidden_names)
        if private_home.search(text) or has_forbidden_name:
            failures.append(str(path.relative_to(ROOT)))
    assert not failures, "Private or cross-project identifiers in public sources: " + ", ".join(
        failures
    )


def test_documentation_links_resolve_locally() -> None:
    documents = [
        *sorted(ROOT.glob("*.md")),
        *sorted((ROOT / "docs/local-llm").rglob("*.md")),
    ]
    failures: list[str] = []
    for document in documents:
        text = document.read_text(encoding="utf-8")
        for raw_target in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
            target = raw_target.split("#", 1)[0]
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (document.parent / target).resolve()
            if not resolved.exists():
                failures.append(f"{document.relative_to(ROOT)} -> {raw_target}")
    assert not failures, "Broken local links: " + ", ".join(failures)


def test_completion_docs_state_runtime_proof_boundaries() -> None:
    completion_docs = list((ROOT / "docs/local-llm").glob("*completion*.md"))
    assert completion_docs, "Expected at least one completion document"
    for document in completion_docs:
        text = document.read_text(encoding="utf-8").lower()
        for boundary in ("live runtime:", "browser/citation:", "offline network:"):
            assert boundary in text, f"{document.name} must state the {boundary} proof boundary"


def test_offline_observability_targets_include_the_gateway_override() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "status-offline: ##" in makefile
    assert "logs-offline: ##" in makefile
    assert "$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama ps" in makefile
    assert (
        "$(COMPOSE) $(BASE) -f compose.offline.yaml --profile container-ollama logs "
        "--follow --tail=200" in makefile
    )
