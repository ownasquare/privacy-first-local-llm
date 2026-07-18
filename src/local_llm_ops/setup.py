"""Idempotent private project initialization."""

from __future__ import annotations

import os
import secrets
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
}

LOCAL_ID_MARKERS = {
    "GENERATE_LOCAL_UID": lambda: str(os.getuid()),
    "GENERATE_LOCAL_GID": lambda: str(os.getgid()),
}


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


def _atomic_private_write(destination: Path, content: str) -> None:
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
        os.replace(temporary, destination)
        destination.chmod(0o600)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary.exists():
            temporary.unlink()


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
