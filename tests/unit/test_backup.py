import json
import os
from pathlib import Path

import pytest

from local_llm_ops.backup import (
    BackupIntegrityError,
    BackupSafetyError,
    create_backup,
    inspect_backup,
    validate_archive_path,
    validate_restore,
)


def fixture_project(root: Path) -> Path:
    (root / "data/open-webui").mkdir(parents=True)
    (root / "data/chroma").mkdir(parents=True)
    (root / "data/ollama").mkdir(parents=True)
    (root / "state").mkdir()
    (root / ".env").write_text("PRIVATE_VALUE=not-printed\n", encoding="utf-8")
    (root / "data/open-webui/state.db").write_bytes(b"webui")
    (root / "data/chroma/index.bin").write_bytes(b"chroma")
    (root / "data/ollama/model.lock").write_bytes(b"ollama")
    (root / "state/runtime.json").write_text("{}", encoding="utf-8")
    (root / "model-lock.json").write_text('{"chat":"qwen3:4b"}', encoding="utf-8")
    return root


def test_backup_writes_private_archive_manifest_and_checksums(tmp_path: Path) -> None:
    project = fixture_project(tmp_path / "project")

    archive = create_backup(project, tmp_path / "out", timestamp="20260717T120000Z")
    manifest = inspect_backup(archive)

    assert archive.stat().st_mode & 0o777 == 0o600
    assert manifest.schema_version == 1
    assert len(manifest.sha256) == 64
    assert {item.path for item in manifest.files} >= {
        ".env",
        "data/open-webui/state.db",
        "data/chroma/index.bin",
        "data/ollama/model.lock",
    }
    assert validate_restore(archive) == manifest


def test_restore_check_rejects_modified_archive(tmp_path: Path) -> None:
    project = fixture_project(tmp_path / "project")
    archive = create_backup(project, tmp_path / "out")

    with archive.open("ab") as stream:
        stream.write(b"changed")

    with pytest.raises(BackupIntegrityError, match="checksum"):
        validate_restore(archive)


@pytest.mark.parametrize("name", ["/etc/passwd", "../escape", "safe/../../escape", "C:/escape"])
def test_restore_path_validation_rejects_escape(name: str) -> None:
    with pytest.raises(BackupSafetyError):
        validate_archive_path(name)


def test_backup_rejects_symlinks(tmp_path: Path) -> None:
    project = fixture_project(tmp_path / "project")
    target = project / "outside.txt"
    target.write_text("outside", encoding="utf-8")
    os.symlink(target, project / "data/chroma/link.txt")

    with pytest.raises(BackupSafetyError, match="symlink"):
        create_backup(project, tmp_path / "out")


def test_restore_rejects_unsupported_manifest_schema(tmp_path: Path) -> None:
    project = fixture_project(tmp_path / "project")
    archive = create_backup(project, tmp_path / "out")
    manifest_path = archive.with_suffix(archive.suffix + ".manifest.json")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["schema_version"] = 999
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(BackupIntegrityError, match="schema"):
        validate_restore(archive)
