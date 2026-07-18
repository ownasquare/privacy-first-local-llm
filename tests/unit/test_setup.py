import os
from pathlib import Path

import pytest

from local_llm_ops.config import ConfigError
from local_llm_ops.setup import (
    DATA_DIRECTORIES,
    ensure_standard_user_configuration,
    initialize,
)


def write_example(root: Path) -> None:
    (root / ".env.example").write_text(
        "WEBUI_SECRET_KEY=GENERATE_WEBUI_SECRET\n"
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n"
        "WEBUI_STANDARD_USER_NAME=Daily Workspace\n"
        "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n"
        "WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD\n"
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
    assert "WEBUI_STANDARD_USER_PASSWORD=" in rendered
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


def test_daily_user_config_is_generated_once_without_rewriting_existing_values(
    tmp_path: Path, capsys: object
) -> None:
    destination = tmp_path / ".env"
    original = b"EXISTING_VALUE=preserve-this-byte-for-byte\r\nNO_TRAILING_CHANGE=yes"
    destination.write_bytes(original)
    destination.chmod(0o640)

    first = ensure_standard_user_configuration(tmp_path)

    first_bytes = destination.read_bytes()
    assert first.created is True
    assert first.path == destination
    assert first_bytes.startswith(original + b"\n")
    assert b"WEBUI_STANDARD_USER_NAME=Daily Workspace\n" in first_bytes
    assert b"WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n" in first_bytes
    assert b"WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD" not in first_bytes
    assert first_bytes.count(b"WEBUI_STANDARD_USER_PASSWORD=") == 1
    assert destination.stat().st_mode & 0o777 == 0o600

    second = ensure_standard_user_configuration(tmp_path)

    assert second.created is False
    assert second.path == destination
    assert destination.read_bytes() == first_bytes
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "partial",
    [
        "WEBUI_STANDARD_USER_NAME=Daily Workspace\n",
        (
            "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n"
            "WEBUI_STANDARD_USER_PASSWORD=already-private\n"
        ),
    ],
)
def test_daily_user_config_rejects_partial_key_sets_without_modification(
    tmp_path: Path, partial: str
) -> None:
    destination = tmp_path / ".env"
    original = f"EXISTING_VALUE=preserved\n{partial}".encode()
    destination.write_bytes(original)

    with pytest.raises(ConfigError, match="complete set"):
        ensure_standard_user_configuration(tmp_path)

    assert destination.read_bytes() == original


def test_daily_user_config_rejects_symlinks_and_non_files(tmp_path: Path) -> None:
    target = tmp_path / "private-target"
    original = b"EXISTING_VALUE=preserved\n"
    target.write_bytes(original)
    destination = tmp_path / ".env"
    destination.symlink_to(target)

    with pytest.raises(ConfigError, match="must not be a symlink"):
        ensure_standard_user_configuration(tmp_path)

    assert target.read_bytes() == original

    destination.unlink()
    destination.mkdir()
    with pytest.raises(ConfigError, match="regular file"):
        ensure_standard_user_configuration(tmp_path)


def test_daily_user_config_replaces_only_the_password_marker(tmp_path: Path) -> None:
    destination = tmp_path / ".env"
    original_prefix = (
        "# GENERATE_STANDARD_USER_PASSWORD stays explanatory\n"
        "EXISTING_VALUE=GENERATE_STANDARD_USER_PASSWORD-is-not-the-marker\n"
        "WEBUI_STANDARD_USER_NAME=Daily Workspace\n"
        "WEBUI_STANDARD_USER_EMAIL=workspace@local.invalid\n"
    )
    destination.write_text(
        original_prefix + "WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD\n",
        encoding="utf-8",
    )

    result = ensure_standard_user_configuration(tmp_path)

    rendered = destination.read_text(encoding="utf-8")
    assert result.created is True
    assert rendered.startswith(original_prefix)
    assert "WEBUI_STANDARD_USER_PASSWORD=GENERATE_STANDARD_USER_PASSWORD\n" not in rendered
    assert rendered.count("WEBUI_STANDARD_USER_PASSWORD=") == 1
    assert destination.stat().st_mode & 0o777 == 0o600


def test_daily_user_config_secures_complete_existing_file_without_rewriting(
    tmp_path: Path,
) -> None:
    destination = tmp_path / ".env"
    original = (
        b"WEBUI_STANDARD_USER_NAME=Private Workspace\n"
        b"WEBUI_STANDARD_USER_EMAIL=daily@local.invalid\n"
        b"WEBUI_STANDARD_USER_PASSWORD=already-private\n"
    )
    destination.write_bytes(original)
    destination.chmod(0o644)

    result = ensure_standard_user_configuration(tmp_path)

    assert result.created is False
    assert destination.read_bytes() == original
    assert destination.stat().st_mode & 0o777 == 0o600


def test_daily_user_config_requires_an_existing_private_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="regular file"):
        ensure_standard_user_configuration(tmp_path)
