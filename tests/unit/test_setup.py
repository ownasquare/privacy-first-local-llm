import os
from pathlib import Path

import pytest

from local_llm_ops.config import ConfigError
from local_llm_ops.setup import DATA_DIRECTORIES, initialize


def write_example(root: Path) -> None:
    (root / ".env.example").write_text(
        "WEBUI_SECRET_KEY=GENERATE_WEBUI_SECRET\n"
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n"
        "LOCAL_UID=GENERATE_LOCAL_UID\n"
        "LOCAL_GID=GENERATE_LOCAL_GID\n"
        "BIND_ADDRESS=127.0.0.1\n",
        encoding="utf-8",
    )


def test_initialize_creates_private_env_without_secret_output(
    tmp_path: Path, capsys: object
) -> None:
    write_example(tmp_path)

    result = initialize(tmp_path)

    destination = tmp_path / ".env"
    assert result.created is True
    assert result.path == destination
    assert destination.stat().st_mode & 0o777 == 0o600
    rendered = destination.read_text(encoding="utf-8")
    assert "GENERATE_" not in rendered
    assert "WEBUI_SECRET_KEY=" in rendered
    assert "WEBUI_ADMIN_PASSWORD=" in rendered
    assert f"LOCAL_UID={os.getuid()}" in rendered
    assert f"LOCAL_GID={os.getgid()}" in rendered
    assert "WEBUI_" not in capsys.readouterr().out
    assert all((tmp_path / name).is_dir() for name in DATA_DIRECTORIES)


def test_initialize_is_idempotent_and_preserves_existing_value(tmp_path: Path) -> None:
    write_example(tmp_path)
    first = initialize(tmp_path)
    initial_bytes = first.path.read_bytes()

    second = initialize(tmp_path)

    assert second.created is False
    assert second.path.read_bytes() == initial_bytes


def test_initialize_force_replaces_configuration(tmp_path: Path) -> None:
    write_example(tmp_path)
    first = initialize(tmp_path)
    first_bytes = first.path.read_bytes()

    second = initialize(tmp_path, force=True)

    assert second.created is True
    assert second.path.read_bytes() != first_bytes
    assert second.path.stat().st_mode & 0o777 == 0o600


def test_initialize_atomically_repairs_existing_generation_markers(
    tmp_path: Path, capsys: object
) -> None:
    write_example(tmp_path)
    destination = tmp_path / ".env"
    destination.write_text(
        "WEBUI_SECRET_KEY=existing-private-value\n"
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n"
        "LOCAL_UID=GENERATE_LOCAL_UID\n"
        "LOCAL_GID=GENERATE_LOCAL_GID\n",
        encoding="utf-8",
    )
    destination.chmod(0o644)

    result = initialize(tmp_path)

    rendered = destination.read_text(encoding="utf-8")
    assert result.created is True
    assert "GENERATE_" not in rendered
    assert "WEBUI_SECRET_KEY=existing-private-value" in rendered
    assert f"LOCAL_UID={os.getuid()}" in rendered
    assert f"LOCAL_GID={os.getgid()}" in rendered
    assert destination.stat().st_mode & 0o777 == 0o600
    assert capsys.readouterr().out == ""


def test_initialize_rejects_unknown_existing_marker_without_modifying_file(
    tmp_path: Path, capsys: object
) -> None:
    write_example(tmp_path)
    destination = tmp_path / ".env"
    original = b"PRIVATE_VALUE=GENERATE_UNKNOWN_VALUE\n"
    destination.write_bytes(original)

    with pytest.raises(ConfigError, match="unsupported generation marker"):
        initialize(tmp_path)

    assert destination.read_bytes() == original
    assert capsys.readouterr().out == ""
