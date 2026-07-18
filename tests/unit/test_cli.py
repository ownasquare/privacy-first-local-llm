from pathlib import Path

from local_llm_ops import cli
from local_llm_ops.cli import main
from local_llm_ops.webui import ProvisionResult


def write_example(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / ".env.example").write_text(
        "WEBUI_SECRET_KEY=GENERATE_WEBUI_SECRET\n"
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n"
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
