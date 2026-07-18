"""Checksummed local backups and extraction-free restore validation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tarfile
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from local_llm_ops.config import ConfigError, load_dotenv, public_version_values

SCHEMA_VERSION = 1
BUFFER_SIZE = 1024 * 1024
BACKUP_TARGETS = (
    ".env",
    "data/open-webui",
    "data/chroma",
    "data/ollama",
    "state",
    "config/models.lock.yaml",
    "config/rag.defaults.yaml",
    "model-lock.json",
    "config-lock.json",
)


class BackupError(RuntimeError):
    """Base class for backup failures."""


class BackupSafetyError(BackupError):
    """Raised when a path or archive member violates the safety policy."""


class BackupIntegrityError(BackupError):
    """Raised when archive or manifest integrity cannot be proven."""


@dataclass(frozen=True)
class BackupFile:
    """Manifest metadata for one archived regular file."""

    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class BackupManifest:
    """Sidecar manifest; it contains metadata but never file contents."""

    schema_version: int
    created_at: str
    archive: str
    sha256: str
    files: tuple[BackupFile, ...]
    versions: dict[str, str]


def _sha256_stream(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    while chunk := stream.read(BUFFER_SIZE):
        digest.update(chunk)
    return digest.hexdigest()


def _sha256_path(path: Path) -> str:
    with path.open("rb") as stream:
        return _sha256_stream(stream)


def _relative_file(project_root: Path, path: Path) -> BackupFile:
    if path.is_symlink():
        raise BackupSafetyError("Backup inputs must not contain symlinks")
    try:
        resolved = path.resolve(strict=True)
        relative = resolved.relative_to(project_root)
    except (OSError, ValueError) as exc:
        raise BackupSafetyError("Backup input escapes the project root") from exc
    if not resolved.is_file():
        raise BackupSafetyError("Backup inputs must be regular files")
    return BackupFile(
        path=relative.as_posix(),
        size=resolved.stat().st_size,
        sha256=_sha256_path(resolved),
    )


def _collect_files(project_root: Path) -> tuple[BackupFile, ...]:
    records: dict[str, BackupFile] = {}
    for name in BACKUP_TARGETS:
        target = project_root / name
        if not target.exists() and not target.is_symlink():
            continue
        if target.is_symlink():
            raise BackupSafetyError("Backup inputs must not contain symlinks")
        if target.is_file():
            record = _relative_file(project_root, target)
            records[record.path] = record
            continue
        if not target.is_dir():
            raise BackupSafetyError("Backup inputs must be files or directories")
        for candidate in sorted(target.rglob("*")):
            if candidate.is_symlink():
                raise BackupSafetyError("Backup inputs must not contain symlinks")
            if candidate.is_dir():
                continue
            record = _relative_file(project_root, candidate)
            records[record.path] = record
    return tuple(records[path] for path in sorted(records))


def _normalize_tar_info(info: tarfile.TarInfo) -> tarfile.TarInfo:
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    info.mode = 0o600
    return info


def _write_archive(project_root: Path, destination: Path, files: Iterable[BackupFile]) -> None:
    with tarfile.open(destination, mode="w:gz", compresslevel=9) as archive:
        for record in files:
            source = project_root / record.path
            if source.is_symlink() or not source.is_file():
                raise BackupSafetyError("Backup input changed type during archive creation")
            if _sha256_path(source) != record.sha256:
                raise BackupIntegrityError("Backup input changed during archive creation")
            info = _normalize_tar_info(archive.gettarinfo(str(source), arcname=record.path))
            with source.open("rb") as stream:
                archive.addfile(info, stream)
            if _sha256_path(source) != record.sha256:
                raise BackupIntegrityError("Backup input changed during archive creation")


def _manifest_path(archive: Path) -> Path:
    return archive.with_suffix(archive.suffix + ".manifest.json")


def _atomic_private_json(path: Path, payload: dict[str, object]) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent, text=True
    )
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            descriptor = -1
            json.dump(payload, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        path.chmod(0o600)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary.exists():
            temporary.unlink()


def _project_versions(project_root: Path) -> dict[str, str]:
    try:
        values = load_dotenv(project_root / ".env.example")
    except ConfigError:
        return {}
    return public_version_values(values)


def create_backup(
    project_root: Path,
    output_dir: Path,
    *,
    timestamp: str | None = None,
) -> Path:
    """Create a private tar archive and checksummed sidecar manifest."""

    project_root = project_root.resolve(strict=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    if output_dir.is_symlink():
        raise BackupSafetyError("Backup output directory must not be a symlink")

    timestamp = timestamp or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", timestamp):
        raise ValueError("Backup timestamp must use YYYYMMDDTHHMMSSZ")
    archive = output_dir / f"local-llm-backup-{timestamp}.tar.gz"
    manifest_path = _manifest_path(archive)
    if archive.exists() or manifest_path.exists():
        raise FileExistsError("Backup destination already exists")

    files = _collect_files(project_root)
    if not files:
        raise BackupError("No backup inputs were found")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".local-llm-backup.", suffix=".tar.gz.tmp", dir=output_dir
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        _write_archive(project_root, temporary, files)
        temporary.chmod(0o600)
        os.replace(temporary, archive)
        archive.chmod(0o600)
        manifest = BackupManifest(
            schema_version=SCHEMA_VERSION,
            created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            archive=archive.name,
            sha256=_sha256_path(archive),
            files=files,
            versions=_project_versions(project_root),
        )
        payload = asdict(manifest)
        payload["files"] = [asdict(item) for item in files]
        _atomic_private_json(manifest_path, payload)
        validate_restore(archive)
    except Exception:
        archive.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        raise
    finally:
        temporary.unlink(missing_ok=True)
    return archive


def _required_text(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise BackupIntegrityError("Backup manifest has an invalid field")
    return value


def inspect_backup(archive: Path) -> BackupManifest:
    """Read and validate the sidecar manifest schema without opening the tar."""

    manifest_path = _manifest_path(archive)
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupIntegrityError("Backup manifest is missing or invalid") from exc
    if not isinstance(payload, dict):
        raise BackupIntegrityError("Backup manifest must contain an object")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise BackupIntegrityError("Backup manifest uses an unsupported schema")
    files_payload = payload.get("files")
    if not isinstance(files_payload, list):
        raise BackupIntegrityError("Backup manifest file list is invalid")
    files: list[BackupFile] = []
    seen: set[str] = set()
    for item in files_payload:
        if not isinstance(item, dict):
            raise BackupIntegrityError("Backup manifest file record is invalid")
        path_value = item.get("path")
        size_value = item.get("size")
        digest_value = item.get("sha256")
        if (
            not isinstance(path_value, str)
            or not isinstance(size_value, int)
            or size_value < 0
            or not isinstance(digest_value, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest_value)
            or path_value in seen
        ):
            raise BackupIntegrityError("Backup manifest file record is invalid")
        validate_archive_path(path_value)
        seen.add(path_value)
        files.append(BackupFile(path=path_value, size=size_value, sha256=digest_value))
    versions_payload = payload.get("versions", {})
    if not isinstance(versions_payload, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in versions_payload.items()
    ):
        raise BackupIntegrityError("Backup manifest version metadata is invalid")
    return BackupManifest(
        schema_version=SCHEMA_VERSION,
        created_at=_required_text(payload, "created_at"),
        archive=_required_text(payload, "archive"),
        sha256=_required_text(payload, "sha256"),
        files=tuple(files),
        versions=dict(versions_payload),
    )


def validate_archive_path(name: str) -> PurePosixPath:
    """Validate an archive member name against absolute and traversal paths."""

    if not name or "\\" in name or re.match(r"^[A-Za-z]:", name):
        raise BackupSafetyError("Archive contains an unsafe path")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise BackupSafetyError("Archive contains an unsafe path")
    return path


def validate_restore(archive: Path) -> BackupManifest:
    """Prove archive and member integrity without extracting any content."""

    archive = archive.resolve(strict=True)
    manifest = inspect_backup(archive)
    if manifest.archive != archive.name:
        raise BackupIntegrityError("Backup manifest archive name does not match")
    if not re.fullmatch(r"[0-9a-f]{64}", manifest.sha256):
        raise BackupIntegrityError("Backup manifest archive checksum is invalid")
    if _sha256_path(archive) != manifest.sha256:
        raise BackupIntegrityError("Backup archive checksum does not match")

    expected = {record.path: record for record in manifest.files}
    seen: set[str] = set()
    try:
        with tarfile.open(archive, mode="r:gz") as tar:
            for member in tar:
                path = validate_archive_path(member.name).as_posix()
                if not member.isfile() or member.issym() or member.islnk():
                    raise BackupSafetyError("Archive contains a non-regular member")
                if path in seen or path not in expected:
                    raise BackupIntegrityError("Archive member list does not match manifest")
                record = expected[path]
                if member.size != record.size:
                    raise BackupIntegrityError("Archive member size does not match manifest")
                stream = tar.extractfile(member)
                if stream is None or _sha256_stream(stream) != record.sha256:
                    raise BackupIntegrityError("Archive member checksum does not match manifest")
                seen.add(path)
    except (tarfile.TarError, EOFError, OSError) as exc:
        raise BackupIntegrityError("Backup archive is unreadable") from exc
    if seen != set(expected):
        raise BackupIntegrityError("Backup archive is missing manifest members")
    return manifest
