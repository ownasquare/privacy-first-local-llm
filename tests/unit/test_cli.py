from pathlib import Path

from local_llm_ops.cli import main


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
