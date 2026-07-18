"""Redaction-safe command line interface for local operations."""

from __future__ import annotations

import argparse
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

from local_llm_ops.backup import BackupError, create_backup, validate_restore
from local_llm_ops.config import ConfigError, get_int, load_project_values
from local_llm_ops.cost import calculate_costs
from local_llm_ops.health import check_services
from local_llm_ops.privacy import audit_project
from local_llm_ops.setup import initialize


def _default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="local-llm",
        description="Operate the privacy-first local LLM workbench.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=_default_root(),
        help=argparse.SUPPRESS,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create private local configuration")
    init_parser.add_argument(
        "--force", action="store_true", help="Replace an existing .env with new credentials"
    )

    subparsers.add_parser("doctor", help="Check source files and runtime prerequisites")

    health_parser = subparsers.add_parser("health", help="Check loopback Ollama and Open WebUI")
    health_parser.add_argument("--service", choices=("all", "ollama", "webui"), default="all")
    health_parser.add_argument("--timeout", type=float, default=2.0)
    health_parser.add_argument("--retries", type=int, default=1)

    privacy_parser = subparsers.add_parser("privacy", help="Audit local-only privacy invariants")
    privacy_parser.add_argument(
        "--strict", action="store_true", help="Treat warnings as audit failures"
    )

    cost_parser = subparsers.add_parser("cost", help="Estimate local and comparison costs")
    cost_parser.add_argument("--hours")
    cost_parser.add_argument("--active-watts")
    cost_parser.add_argument("--electricity-rate")
    cost_parser.add_argument("--hardware-cost")
    cost_parser.add_argument("--hardware-years")
    cost_parser.add_argument("--monthly-input-tokens")
    cost_parser.add_argument("--monthly-output-tokens")
    cost_parser.add_argument("--cloud-input-per-million")
    cost_parser.add_argument("--cloud-output-per-million")

    backup_parser = subparsers.add_parser("backup", help="Create a checksummed private backup")
    backup_parser.add_argument(
        "--output-dir", type=Path, help="Backup directory (default: PROJECT_ROOT/backups)"
    )

    restore_parser = subparsers.add_parser(
        "restore-check", help="Validate a backup without extracting it"
    )
    restore_parser.add_argument("archive", type=Path)
    return parser


def _display_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _init(root: Path, *, force: bool) -> int:
    result = initialize(root, force=force)
    state = "initialized" if result.created else "already initialized"
    print(f"Local configuration {state}: {_display_path(result.path, root)}")
    return 0


def _doctor(root: Path) -> int:
    defects: list[str] = []
    print(f"[ok] Python {sys.version_info.major}.{sys.version_info.minor}")

    for name in (".env.example", "compose.yaml", "config/models.lock.yaml"):
        if (root / name).is_file():
            print(f"[ok] {name}")
        else:
            defects.append(f"Required project file is missing: {name}")

    try:
        load_project_values(root, include_runtime=False)
    except ConfigError:
        defects.append("Example configuration is invalid")
    else:
        print("[ok] example configuration parses")

    for executable, label in (("docker", "Docker CLI"), ("ollama", "native Ollama CLI")):
        if shutil.which(executable):
            print(f"[runtime] {label} detected")
        else:
            print(f"[runtime] {label} not detected; install only for the matching runtime mode")

    if defects:
        for defect in defects:
            print(f"[error] {defect}")
        print(f"Doctor found {len(defects)} source defect(s).")
        return 1
    print("Doctor found no source defects. Runtime prerequisites are reported separately.")
    return 0


def _health(root: Path, *, service: str, timeout: float, retries: int) -> int:
    if retries < 0:
        raise ValueError("Health retries must not be negative")
    values = load_project_values(root)
    bind_address = values.get("BIND_ADDRESS", "127.0.0.1")
    host = f"[{bind_address}]" if ":" in bind_address else bind_address
    urls = {
        "ollama": (
            "http://"
            f"{host}:{get_int(values, 'OLLAMA_PORT', default=11434, minimum=1, maximum=65535)}"
            "/api/tags"
        ),
        "webui": (
            f"http://{host}:{get_int(values, 'WEBUI_PORT', default=3000, minimum=1, maximum=65535)}"
            "/health"
        ),
    }
    selected = urls if service == "all" else {service: urls[service]}
    results = check_services(selected, timeout=timeout, retries=retries)
    for result in results:
        state = "ok" if result.healthy else "fail"
        print(f"[{state}] {result.name}: {result.code}")
    return 0 if all(result.healthy for result in results) else 1


def _privacy(root: Path, *, strict: bool) -> int:
    findings = audit_project(root)
    for finding in findings:
        print(f"[{finding.level}] {finding.code}: {finding.message}")
    failures = [
        finding
        for finding in findings
        if finding.level == "error" or (strict and finding.level == "warning")
    ]
    if failures:
        print(f"Privacy audit failed with {len(failures)} blocking finding(s).")
        return 1
    print("Privacy audit passed: local-only static invariants are satisfied.")
    return 0


def _value(option: str | None, values: dict[str, str], key: str, default: str) -> str:
    return option if option is not None else values.get(key, default)


def _cost(root: Path, options: argparse.Namespace) -> int:
    values = load_project_values(root)
    report = calculate_costs(
        hours=_value(options.hours, values, "MONTHLY_ACTIVE_HOURS", "20"),
        active_watts=_value(options.active_watts, values, "ACTIVE_WATTS", "80"),
        electricity_rate=_value(
            options.electricity_rate, values, "ELECTRICITY_RATE_USD_PER_KWH", "0.30"
        ),
        hardware_cost=_value(options.hardware_cost, values, "HARDWARE_COST_USD", "0"),
        hardware_years=_value(options.hardware_years, values, "HARDWARE_LIFETIME_YEARS", "4"),
        monthly_input_tokens=_value(
            options.monthly_input_tokens, values, "MONTHLY_INPUT_TOKENS", "0"
        ),
        monthly_output_tokens=_value(
            options.monthly_output_tokens, values, "MONTHLY_OUTPUT_TOKENS", "0"
        ),
        cloud_input_per_million=_value(
            options.cloud_input_per_million, values, "CLOUD_INPUT_USD_PER_MILLION", "0"
        ),
        cloud_output_per_million=_value(
            options.cloud_output_per_million, values, "CLOUD_OUTPUT_USD_PER_MILLION", "0"
        ),
    )
    print("Monthly cost estimate (USD)")
    print(f"  Electricity: ${report.electricity_cost}")
    print(f"  Hardware amortization: ${report.hardware_amortization}")
    print(f"  Local total: ${report.local_total}")
    print(f"  Cloud equivalent ({report.cloud_comparison_label}): ${report.cloud_equivalent}")
    print(f"  Difference (cloud comparison minus local): ${report.difference}")
    return 0


def _backup(root: Path, *, output_dir: Path | None) -> int:
    destination = output_dir or root / "backups"
    archive = create_backup(root, destination)
    print(f"Backup created: {_display_path(archive, root)}")
    manifest_path = archive.with_suffix(archive.suffix + ".manifest.json")
    print(f"Manifest created: {_display_path(manifest_path, root)}")
    return 0


def _restore_check(archive: Path) -> int:
    manifest = validate_restore(archive)
    print(f"Backup valid: {len(manifest.files)} file(s); no content was extracted.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Route a command and return a process-compatible status code."""

    options = _parser().parse_args(argv)
    root = options.root.resolve()
    try:
        if options.command == "init":
            return _init(root, force=options.force)
        if options.command == "doctor":
            return _doctor(root)
        if options.command == "health":
            return _health(
                root,
                service=options.service,
                timeout=options.timeout,
                retries=options.retries,
            )
        if options.command == "privacy":
            return _privacy(root, strict=options.strict)
        if options.command == "cost":
            return _cost(root, options)
        if options.command == "backup":
            return _backup(root, output_dir=options.output_dir)
        if options.command == "restore-check":
            return _restore_check(options.archive)
    except (BackupError, ConfigError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    raise AssertionError("argparse accepted an unknown command")


if __name__ == "__main__":
    raise SystemExit(main())
