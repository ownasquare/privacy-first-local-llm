"""Idempotent private project initialization."""

from __future__ import annotations

import os
import secrets
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

from local_llm_ops.config import ConfigError

DATA_DIRECTORIES = (
    "data/ollama",
    "data/chroma",
    "data/open-webui",
    "backups",
    "artifacts",
    "state",
)

SECRET_MARKERS = {
    "GENERATE_WEBUI_SECRET": lambda: secrets.token_hex(32),
    "GENERATE_ADMIN_PASSWORD": lambda: secrets.token_urlsafe(24),
    "GENERATE_STANDARD_USER_PASSWORD": lambda: secrets.token_urlsafe(24),
}

LOCAL_ID_MARKERS = {
    "GENERATE_LOCAL_UID": lambda: str(os.getuid()),
    "GENERATE_LOCAL_GID": lambda: str(os.getgid()),
}

STANDARD_USER_NAME_KEY = "WEBUI_STANDARD_USER_NAME"
STANDARD_USER_EMAIL_KEY = "WEBUI_STANDARD_USER_EMAIL"
STANDARD_USER_PASSWORD_KEY = "WEBUI_STANDARD_USER_PASSWORD"
STANDARD_USER_KEYS = (
    STANDARD_USER_NAME_KEY,
    STANDARD_USER_EMAIL_KEY,
    STANDARD_USER_PASSWORD_KEY,
)
STANDARD_USER_PASSWORD_MARKER = "GENERATE_STANDARD_USER_PASSWORD"
STANDARD_USER_NAME = "Daily Workspace"
STANDARD_USER_EMAIL = "workspace@local.invalid"


@dataclass(frozen=True)
class SetupResult:
    """Result metadata that never contains generated credential values."""

    created: bool
    path: Path


def _render_private_config(template: str, *, require_secret_markers: bool = True) -> str:
    rendered = template
    for marker, generator in SECRET_MARKERS.items():
        if marker not in rendered and require_secret_markers:
            raise ConfigError(f"Configuration template is missing required marker: {marker}")
        if marker in rendered:
            rendered = rendered.replace(marker, generator())
    for marker, generator in LOCAL_ID_MARKERS.items():
        if marker in rendered:
            rendered = rendered.replace(marker, generator())
    if "GENERATE_" in rendered:
        raise ConfigError("Configuration template contains an unsupported generation marker")
    return rendered


def _atomic_private_write(
    destination: Path,
    content: str,
    *,
    expected_identity: tuple[int, int] | None = None,
) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".env.", suffix=".tmp", dir=destination.parent, text=True
    )
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            descriptor = -1
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if destination.is_symlink():
            raise ConfigError("The private configuration file must not be a symlink")
        if destination.exists():
            current = destination.lstat()
            if not stat.S_ISREG(current.st_mode):
                raise ConfigError("The private configuration path must be a regular file")
            if (
                expected_identity is not None
                and (
                    current.st_dev,
                    current.st_ino,
                )
                != expected_identity
            ):
                raise ConfigError("The private configuration changed during validation")
        elif expected_identity is not None:
            raise ConfigError("The private configuration changed during validation")
        os.replace(temporary, destination)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary.exists():
            temporary.unlink()


def _read_existing_private_config(destination: Path) -> tuple[str, os.stat_result]:
    """Read one regular private file without following a final-component symlink."""

    if destination.is_symlink():
        raise ConfigError("The private configuration file must not be a symlink")
    try:
        initial = destination.lstat()
    except FileNotFoundError as exc:
        raise ConfigError("The private configuration path must be a regular file") from exc
    except OSError as exc:
        raise ConfigError("Unable to validate the existing private configuration") from exc
    if not stat.S_ISREG(initial.st_mode):
        raise ConfigError("The private configuration path must be a regular file")

    flags = os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(destination, flags)
    except OSError as exc:
        raise ConfigError("Unable to validate the existing private configuration") from exc
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode) or (
            opened.st_dev,
            opened.st_ino,
        ) != (initial.st_dev, initial.st_ino):
            raise ConfigError("The private configuration changed during validation")
        with os.fdopen(descriptor, "r", encoding="utf-8", newline="") as stream:
            descriptor = -1
            content = stream.read()
    except (OSError, UnicodeError) as exc:
        raise ConfigError("Unable to validate the existing private configuration") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    return content, opened


def _secure_existing_mode(destination: Path, expected_identity: tuple[int, int]) -> None:
    flags = os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(destination, flags)
    except OSError as exc:
        raise ConfigError("Unable to secure the existing private configuration") from exc
    try:
        current = os.fstat(descriptor)
        if (
            not stat.S_ISREG(current.st_mode)
            or (
                current.st_dev,
                current.st_ino,
            )
            != expected_identity
        ):
            raise ConfigError("The private configuration changed during validation")
        os.fchmod(descriptor, 0o600)
    except OSError as exc:
        raise ConfigError("Unable to secure the existing private configuration") from exc
    finally:
        os.close(descriptor)


def _standard_user_assignments(content: str) -> dict[str, str]:
    assignments: dict[str, str] = {}
    for line_number, raw_line in enumerate(content.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, raw_value = raw_line.partition("=")
        key = key.strip()
        if not separator or key not in STANDARD_USER_KEYS:
            continue
        if key in assignments:
            raise ConfigError(f"Duplicate standard-user configuration key at line {line_number}")
        value = raw_value.strip()
        if value[:1] in {chr(34), chr(39)} and value[-1:] == value[:1]:
            value = value[1:-1]
        assignments[key] = value
    return assignments


def _replace_standard_password_marker(content: str, password: str) -> str:
    rendered: list[str] = []
    replaced = False
    for line in content.splitlines(keepends=True):
        body = line
        ending = ""
        for candidate in ("\r\n", "\n", "\r"):
            if body.endswith(candidate):
                body = body[: -len(candidate)]
                ending = candidate
                break
        key, separator, raw_value = body.partition("=")
        if separator and key.strip() == STANDARD_USER_PASSWORD_KEY:
            left_padding = raw_value[: len(raw_value) - len(raw_value.lstrip())]
            right_padding = raw_value[len(raw_value.rstrip()) :]
            value = raw_value.strip()
            quote = value[:1] if value[:1] in {chr(34), chr(39)} else ""
            unquoted = value[1:-1] if quote and value[-1:] == quote else value
            if unquoted == STANDARD_USER_PASSWORD_MARKER:
                rendered.append(
                    f"{key}={left_padding}{quote}{password}{quote}{right_padding}{ending}"
                )
                replaced = True
                continue
        rendered.append(line)
    if not replaced:
        raise ConfigError("The standard-user password marker could not be replaced safely")
    return "".join(rendered)


def ensure_standard_user_configuration(root: Path) -> SetupResult:
    """Backfill one generated daily-user credential set into an existing private file.

    Existing configuration bytes are retained as an exact prefix when the key set is absent.
    Generated values remain in the mode-0600 destination and are never returned.
    """

    destination = root.resolve() / ".env"
    content, metadata = _read_existing_private_config(destination)
    assignments = _standard_user_assignments(content)
    present = set(assignments)
    required = set(STANDARD_USER_KEYS)
    if present and present != required:
        raise ConfigError("Standard-user configuration keys must be present as a complete set")

    if not present:
        separator = "" if not content or content.endswith(("\n", "\r")) else "\n"
        password = secrets.token_urlsafe(24)
        rendered = (
            content
            + separator
            + f"{STANDARD_USER_NAME_KEY}={STANDARD_USER_NAME}\n"
            + f"{STANDARD_USER_EMAIL_KEY}={STANDARD_USER_EMAIL}\n"
            + f"{STANDARD_USER_PASSWORD_KEY}={password}\n"
        )
        _atomic_private_write(
            destination,
            rendered,
            expected_identity=(metadata.st_dev, metadata.st_ino),
        )
        return SetupResult(created=True, path=destination)

    if assignments[STANDARD_USER_PASSWORD_KEY] == STANDARD_USER_PASSWORD_MARKER:
        rendered = _replace_standard_password_marker(content, secrets.token_urlsafe(24))
        _atomic_private_write(
            destination,
            rendered,
            expected_identity=(metadata.st_dev, metadata.st_ino),
        )
        return SetupResult(created=True, path=destination)

    _secure_existing_mode(destination, (metadata.st_dev, metadata.st_ino))
    return SetupResult(created=False, path=destination)


def initialize(root: Path, force: bool = False) -> SetupResult:
    """Create private configuration and persistent data directories.

    Existing complete configuration is preserved unless ``force`` is explicit.
    An existing placeholder-bearing file is repaired atomically so the runtime
    can never silently continue with generation markers.
    """

    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name in DATA_DIRECTORIES:
        (root / name).mkdir(parents=True, exist_ok=True)

    destination = root / ".env"
    if destination.is_symlink():
        raise ConfigError("The private configuration file must not be a symlink")
    if destination.exists() and not force:
        if not destination.is_file():
            raise ConfigError("The private configuration path must be a regular file")
        try:
            existing = destination.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError("Unable to validate the existing private configuration") from exc
        if "GENERATE_" not in existing:
            return SetupResult(created=False, path=destination)
        repaired = _render_private_config(existing, require_secret_markers=False)
        _atomic_private_write(destination, repaired)
        return SetupResult(created=True, path=destination)

    template_path = root / ".env.example"
    try:
        template = template_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Unable to read configuration template: {template_path}") from exc
    _atomic_private_write(destination, _render_private_config(template))
    return SetupResult(created=True, path=destination)
