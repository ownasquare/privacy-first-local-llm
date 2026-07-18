from pathlib import Path
from types import SimpleNamespace

import pytest

from local_llm_ops import cli
from local_llm_ops.cli import main
from local_llm_ops.continue_egress import ContinueEgressResult, EndpointAggregate
from local_llm_ops.webui import ProvisionResult, UserProvisionResult


def write_example(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / ".env.example").write_text(
        "WEBUI_SECRET_KEY=GENERATE_WEBUI_SECRET\n"
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n"
        "WEBUI_STANDARD_USER_NAME=Daily Workspace\n"
        "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n"
        "WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD\n"
        "BIND_ADDRESS=127.0.0.1\n"
        "CHAT_MODEL=qwen3:4b\n"
        "EMBEDDING_MODEL=embeddinggemma\n",
        encoding="utf-8",
    )


def test_init_output_is_redacted(tmp_path: Path, capsys: object) -> None:
    write_example(tmp_path)

    assert main(["--root", str(tmp_path), "init"]) == 0

    output = capsys.readouterr().out
    assert "initialized" in output.lower()
    assert "WEBUI_" not in output
    assert "GENERATE_" not in output


def test_cost_command_labels_cloud_numbers_as_comparison(tmp_path: Path, capsys: object) -> None:
    write_example(tmp_path)

    assert (
        main(
            [
                "--root",
                str(tmp_path),
                "cost",
                "--hours",
                "10",
                "--active-watts",
                "80",
                "--electricity-rate",
                "0.30",
                "--hardware-cost",
                "1600",
                "--hardware-years",
                "4",
                "--monthly-input-tokens",
                "2000000",
                "--monthly-output-tokens",
                "500000",
                "--cloud-input-per-million",
                "3",
                "--cloud-output-per-million",
                "15",
            ]
        )
        == 0
    )

    output = capsys.readouterr().out.lower()
    assert "electricity" in output
    assert "hardware amortization" in output
    assert "user-supplied api price comparison" in output


def test_restore_check_reports_integrity_without_file_contents(
    tmp_path: Path, capsys: object
) -> None:
    project = tmp_path / "project"
    write_example(project)
    assert main(["--root", str(project), "init"]) == 0
    capsys.readouterr()

    assert main(["--root", str(project), "backup"]) == 0
    backup_output = capsys.readouterr().out
    archive = next((project / "backups").glob("*.tar.gz"))

    assert "PRIVATE_VALUE" not in backup_output
    assert main(["--root", str(project), "restore-check", str(archive)]) == 0
    restore_output = capsys.readouterr().out
    assert "valid" in restore_output.lower()
    assert "PRIVATE_VALUE" not in restore_output


def test_doctor_probes_container_runtime_components(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "models.lock.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/runtime/{name}")
    probes: list[tuple[str, ...]] = []

    def command_succeeds(arguments: tuple[str, ...], *, timeout: float = 5) -> bool:
        probes.append(tuple(arguments))
        return True

    monkeypatch.setattr(cli, "_command_succeeds", command_succeeds)
    monkeypatch.setattr(cli, "_read_compose_version", lambda docker: (5, 3, 1))

    assert main(["--root", str(tmp_path), "doctor"]) == 0
    output = capsys.readouterr().out
    assert "Docker daemon available" in output
    assert "Docker Compose 5.3.1 available (minimum 2.33.1)" in output
    assert "Docker Buildx plugin available" in output
    assert probes == [
        ("/runtime/docker", "version"),
        ("/runtime/docker", "buildx", "version"),
    ]


def test_doctor_rejects_unsupported_compose_version(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "models.lock.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/runtime/{name}")
    monkeypatch.setattr(cli, "_command_succeeds", lambda arguments, timeout=5: True)
    monkeypatch.setattr(cli, "_read_compose_version", lambda docker: (2, 32, 4))

    assert main(["--root", str(tmp_path), "doctor"]) == 2
    output = capsys.readouterr().out
    assert "Docker Compose 2.32.4 unsupported; require >= 2.33.1" in output
    assert "Docker Compose >= 2.33.1 is required" in output


def test_doctor_rejects_unsupported_python_version(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "models.lock.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    monkeypatch.setattr(cli, "_current_python_version", lambda: (3, 10))
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/runtime/{name}")
    monkeypatch.setattr(cli, "_command_succeeds", lambda arguments, timeout=5: True)
    monkeypatch.setattr(cli, "_read_compose_version", lambda docker: (5, 3, 1))

    assert main(["--root", str(tmp_path), "doctor"]) == 2
    output = capsys.readouterr().out
    assert "Python 3.10 unsupported; require >= 3.11.0" in output
    assert "Python >= 3.11.0 is required" in output
    assert "[ok] Python 3.10" not in output


def test_compose_version_reader_accepts_current_major(
    monkeypatch: object,
) -> None:
    def run(arguments: tuple[str, ...], **options: object) -> object:
        assert arguments == ("/runtime/docker", "compose", "version", "--short")
        assert options["stderr"] == cli.subprocess.DEVNULL
        return cli.subprocess.CompletedProcess(arguments, 0, stdout="5.3.1\n")

    monkeypatch.setattr(cli.subprocess, "run", run)

    assert cli._read_compose_version("/runtime/docker") == (5, 3, 1)


def test_provision_models_uses_only_chat_model_and_redacts_output(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / ".env").write_text(
        "WEBUI_ADMIN_EMAIL=admin@local.invalid\n"
        "WEBUI_ADMIN_PASSWORD=private-password\n"
        "BIND_ADDRESS=127.0.0.1\n"
        "WEBUI_PORT=3000\n"
        "CHAT_MODEL=qwen3:4b\n"
        "EMBEDDING_MODEL=embedding-private-marker\n",
        encoding="utf-8",
    )
    captured: dict[str, object] = {}

    def fake_provision_chat_models(**options: object) -> ProvisionResult:
        captured.update(options)
        return ProvisionResult(created=("qwen3:4b",), updated=(), existing=())

    monkeypatch.setattr(cli, "provision_chat_models", fake_provision_chat_models)

    assert main(["--root", str(tmp_path), "provision-models"]) == 0

    output = capsys.readouterr().out
    assert captured["base_url"] == "http://127.0.0.1:3000"
    assert captured["email"] == "admin@local.invalid"
    assert captured["password"] == "private-password"
    assert captured["model_ids"] == ("qwen3:4b",)
    assert "created=1" in output
    assert "updated=0" in output
    assert "existing=0" in output
    assert "retired=0" in output
    assert "private-password" not in output
    assert "admin@local.invalid" not in output
    assert "qwen3:4b" not in output
    assert "embedding-private-marker" not in output


def test_provision_user_backfills_configuration_and_reports_only_access_boundary(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / ".env").write_text(
        "WEBUI_ADMIN_EMAIL=admin@local.invalid\n"
        "WEBUI_ADMIN_PASSWORD=private-admin-password\n"
        "WEBUI_STANDARD_USER_NAME=Daily Workspace\n"
        "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n"
        "WEBUI_STANDARD_USER_PASSWORD=private-user-password\n"
        "BIND_ADDRESS=127.0.0.1\n"
        "WEBUI_PORT=3000\n",
        encoding="utf-8",
    )
    captured: dict[str, object] = {}
    backfills: list[Path] = []

    def fake_provision_standard_user(**options: object) -> UserProvisionResult:
        captured.update(options)
        return UserProvisionResult(
            created=True,
            role="user",
            call_enabled=False,
            stt_enabled=False,
            tts_enabled=False,
        )

    monkeypatch.setattr(
        cli,
        "ensure_standard_user_configuration",
        lambda root: backfills.append(root) or SimpleNamespace(created=False, path=root / ".env"),
    )
    monkeypatch.setattr(cli, "provision_standard_user", fake_provision_standard_user)

    assert main(["--root", str(tmp_path), "provision-user"]) == 0

    output = capsys.readouterr().out
    assert backfills == [tmp_path.resolve()]
    assert captured == {
        "base_url": "http://127.0.0.1:3000",
        "admin_email": "admin@local.invalid",
        "admin_password": "private-admin-password",
        "user_name": "Daily Workspace",
        "user_email": "workspace@local.invalid",
        "user_password": "private-user-password",
        "model_ids": ("qwen3:4b",),
        "timeout": 10.0,
    }
    assert "created=1 role=user call=off stt=off tts=off" in output
    for private_value in (
        "private-admin-password",
        "private-user-password",
        "admin@local.invalid",
        "workspace@local.invalid",
        "Daily Workspace",
    ):
        assert private_value not in output


def test_observe_continue_egress_writes_only_sanitized_result(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    result = ContinueEgressResult(
        recorded_at="2026-07-18T12:00:00Z",
        samples_requested=3,
        samples_observed=3,
        process_count=2,
        process_roles={"extension_host": 1, "renderer": 1},
        pid_set_stable=True,
        endpoint_buckets={
            "exact_relay": EndpointAggregate(bytes_in=40, bytes_out=60, positive_rows=1),
            "other_loopback": EndpointAggregate(),
            "non_loopback": EndpointAggregate(),
            "unknown_interface": EndpointAggregate(),
        },
        verdict="pass_bounded_observation",
    )
    observed_samples: list[int] = []
    written: list[tuple[Path, ContinueEgressResult]] = []
    monkeypatch.setattr(
        cli,
        "observe_continue_egress",
        lambda *, samples: observed_samples.append(samples) or result,
    )
    monkeypatch.setattr(
        cli,
        "write_continue_egress_artifact",
        lambda path, observed: written.append((path, observed)) or path,
    )

    assert (
        main(
            [
                "--root",
                str(tmp_path),
                "observe-continue-egress",
                "--samples",
                "3",
                "--artifact",
                "artifacts/phase-4-egress.json",
            ]
        )
        == 0
    )

    assert observed_samples == [3]
    assert written == [(tmp_path / "artifacts/phase-4-egress.json", result)]
    output = capsys.readouterr().out
    assert "verdict=pass_bounded_observation" in output
    assert "samples=3/3" in output
    assert "relay_bytes=100" in output
    assert "non_loopback_bytes=0" in output
    assert "phase-4-egress.json" in output


def test_open_uses_exact_loopback_product_home_without_exposing_config(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / ".env").write_text(
        "BIND_ADDRESS=127.0.0.1\nWEBUI_PORT=4311\nPRIVATE_MARKER=do-not-print\n",
        encoding="utf-8",
    )
    opened: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new=0: opened.append(url) or True)

    assert main(["--root", str(tmp_path), "open"]) == 0
    assert opened == ["http://127.0.0.1:4311/static/workbench/index.html"]
    output = capsys.readouterr().out
    assert "Private Workbench opened." in output
    assert "do-not-print" not in output


def test_open_reports_a_safe_manual_url_when_browser_launch_fails(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new=0: False)

    assert main(["--root", str(tmp_path), "open"]) == 1
    output = capsys.readouterr().err
    assert "http://127.0.0.1:3000/static/workbench/index.html" in output


def test_benchmark_routes_fixed_local_configuration_and_redacts_output(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / ".env").write_text(
        "BIND_ADDRESS=127.0.0.1\n"
        "OLLAMA_PORT=11435\n"
        "CHAT_MODEL=qwen3:4b-instruct-2507-q4_K_M\n"
        "OLLAMA_CONTEXT_LENGTH=8192\n"
        "COMPOSE_PROJECT_NAME=privacy-first-local-llm\n"
        "PRIVATE_MARKER=do-not-print-benchmark\n",
        encoding="utf-8",
    )
    captured: dict[str, object] = {}
    report = SimpleNamespace(
        measured_runs=3,
        median_latency_ms=1234.5,
        p95_latency_ms=1456.7,
        median_output_tokens_per_second=17.25,
        peak_observed_service_memory_mib=512.5,
        estimated_watt_hours=0.0823,
    )

    def fake_run_benchmark(**options: object) -> object:
        captured.update(options)
        return report

    written: list[tuple[object, Path]] = []
    monkeypatch.setattr(cli, "run_benchmark", fake_run_benchmark)
    monkeypatch.setattr(
        cli,
        "write_benchmark_artifact",
        lambda value, path: written.append((value, path)),
    )
    monkeypatch.setattr(cli, "observe_project_service_memory", lambda **_options: 512 * 1024)

    assert (
        main(
            [
                "--root",
                str(tmp_path),
                "benchmark",
                "--runs",
                "3",
                "--output-tokens",
                "96",
                "--estimated-active-watts",
                "80",
                "--artifact",
                "artifacts/performance.json",
            ]
        )
        == 0
    )

    assert captured["base_url"] == "http://127.0.0.1:11435"
    assert captured["model"] == "qwen3:4b-instruct-2507-q4_K_M"
    assert captured["context_tokens"] == 8192
    assert captured["runs"] == 3
    assert captured["output_tokens"] == 96
    assert captured["estimated_active_watts"] == 80.0
    assert callable(captured["memory_observer"])
    assert written == [(report, tmp_path / "artifacts/performance.json")]
    output = capsys.readouterr().out
    for label in (
        "Measured runs: 3",
        "Median latency: 1234.500 ms",
        "P95 latency: 1456.700 ms",
        "Median output rate: 17.250 tokens/s",
        "Peak observed service memory: 512.500 MiB",
        "Estimated energy: 0.082300 Wh (estimated, not measured)",
        "Artifact: artifacts/performance.json",
    ):
        assert label in output
    assert "do-not-print-benchmark" not in output
    assert "qwen3" not in output


def test_benchmark_requires_explicit_energy_assumption(tmp_path: Path) -> None:
    write_example(tmp_path)

    with pytest.raises(SystemExit):
        main(["--root", str(tmp_path), "benchmark"])
