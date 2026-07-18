"""Strict, dependency-free configuration loading."""

from __future__ import annotations

import re
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from pathlib import Path

KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ConfigError(ValueError):
    """Raised when local configuration is missing or ambiguous."""


def load_dotenv(path: Path) -> dict[str, str]:
    """Load a simple dotenv file without interpolation or environment access.

    The parser intentionally supports only deterministic ``KEY=value`` records.
    Shell expansion, multiline values, inline comments, and duplicate keys are
    rejected or left literal rather than interpreted.
    """

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ConfigError(f"Unable to read configuration file: {path}") from exc

    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not KEY_PATTERN.fullmatch(key):
            raise ConfigError(f"Invalid dotenv assignment at line {line_number}")
        if key in values:
            raise ConfigError(f"Duplicate dotenv key {key!r} at line {line_number}")

        value = value.strip()
        if value[:1] in {chr(34), chr(39)}:
            quote = value[0]
            if len(value) < 2 or value[-1] != quote:
                raise ConfigError(f"Unterminated quoted value for {key!r} at line {line_number}")
            value = value[1:-1]
        elif value[-1:] in {chr(34), chr(39)}:
            raise ConfigError(f"Mismatched quote for {key!r} at line {line_number}")

        values[key] = value
    return values


def load_project_values(root: Path, *, include_runtime: bool = True) -> dict[str, str]:
    """Load example defaults and overlay the private runtime file when present."""

    example_path = root / ".env.example"
    values = load_dotenv(example_path)
    runtime_path = root / ".env"
    if include_runtime and runtime_path.is_file():
        values.update(load_dotenv(runtime_path))
    return values


def get_text(
    values: Mapping[str, str],
    key: str,
    *,
    default: str | None = None,
    allow_empty: bool = False,
) -> str:
    """Read a text setting with an explicit missing-value policy."""

    if key not in values:
        if default is None:
            raise ConfigError(f"Missing configuration key: {key}")
        value = default
    else:
        value = values[key]
    if not allow_empty and not value:
        raise ConfigError(f"Configuration key {key} must not be empty")
    return value


def get_int(
    values: Mapping[str, str],
    key: str,
    *,
    default: int | None = None,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    """Read a base-10 integer with optional inclusive bounds."""

    raw = values.get(key)
    if raw is None:
        if default is None:
            raise ConfigError(f"Missing configuration key: {key}")
        result = default
    else:
        try:
            result = int(raw, 10)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"Configuration key {key} must be an integer") from exc
    if minimum is not None and result < minimum:
        raise ConfigError(f"Configuration key {key} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise ConfigError(f"Configuration key {key} must be at most {maximum}")
    return result


def get_decimal(
    values: Mapping[str, str],
    key: str,
    *,
    default: Decimal | str | int | None = None,
    minimum: Decimal | None = None,
    maximum: Decimal | None = None,
) -> Decimal:
    """Read a finite decimal with optional inclusive bounds."""

    raw: object = values.get(key, default)
    if raw is None:
        raise ConfigError(f"Missing configuration key: {key}")
    try:
        result = Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise ConfigError(f"Configuration key {key} must be a decimal number") from exc
    if not result.is_finite():
        raise ConfigError(f"Configuration key {key} must be finite")
    if minimum is not None and result < minimum:
        raise ConfigError(f"Configuration key {key} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise ConfigError(f"Configuration key {key} must be at most {maximum}")
    return result


def get_bool(values: Mapping[str, str], key: str, *, default: bool | None = None) -> bool:
    """Read a boolean without accepting ambiguous values."""

    raw = values.get(key)
    if raw is None:
        if default is None:
            raise ConfigError(f"Missing configuration key: {key}")
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"Configuration key {key} must be a boolean")


def public_version_values(values: Mapping[str, str]) -> dict[str, str]:
    """Return non-secret version/model metadata suitable for backup manifests."""

    public_suffixes = ("_IMAGE", "_MODEL", "_VERSION")
    return {
        key: value
        for key, value in sorted(values.items())
        if key.endswith(public_suffixes) and value
    }
