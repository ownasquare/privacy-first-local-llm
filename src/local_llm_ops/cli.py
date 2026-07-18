"""Redaction-safe command line interface for local operations."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import webbrowser
from collections.abc import Sequence
from pathlib import Path

from local_llm_ops.backup import BackupError, create_backup, validate_restore
from local_llm_ops.benchmark import (
    BenchmarkError,
    benchmark_artifact_path,
    observe_project_service_memory,
    run_benchmark,
    write_benchmark_artifact,
)
from local_llm_ops.config import ConfigError, get_int, get_text, load_project_values
from local_llm_ops.continue_egress import (
    ContinueEgressError,
    continue_egress_artifact_path,
    observe_continue_egress,
    write_continue_egress_artifact,
)
from local_llm_ops.cost import calculate_costs
from local_llm_ops.health import check_services
from local_llm_ops.privacy import audit_project
from local_llm_ops.setup import ensure_standard_user_configuration, initialize
from local_llm_ops.webui import (
    WebUIProvisionError,
    provision_chat_models,
    provision_standard_user,
)

MINIMUM_COMPOSE_VERSION = (2, 33, 1)
MINIMUM_PYTHON_VERSION = (3, 11)
WORKBENCH_PATH = "/static/workbench/index.html"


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
    subparsers.add_parser("open", help="Open the Private Workbench home")

    provision_parser = subparsers.add_parser(
        "provision-models", help="Provision private Open WebUI chat model access"
    )
    provision_parser.add_argument("--timeout", type=float, default=10.0)

    user_parser = subparsers.add_parser(
        "provision-user", help="Provision the least-privilege daily Open WebUI account"
    )
    user_parser.add_argument("--timeout", type=float, default=10.0)

    egress_parser = subparsers.add_parser(
        "observe-continue-egress", help="Observe bounded Continue traffic metadata"
    )
    egress_parser.add_argument("--samples", type=int, default=180)
    egress_parser.add_argument(
        "--artifact", type=Path, default=Path("artifacts/continue-egress.json")
    )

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

    benchmark_parser = subparsers.add_parser(
        "benchmark", help="Measure a fixed synthetic workload on loopback Ollama"
    )
    benchmark_parser.add_argument("--runs", type=int, default=3)
    benchmark_parser.add_argument("--output-tokens", type=int, default=96)
    benchmark_parser.add_argument("--estimated-active-watts", type=float, required=True)
    benchmark_parser.add_argument(
        "--artifact", type=Path, default=Path("artifacts/performance-baseline.json")
    )
    benchmark_parser.add_argument("--timeout", type=float, default=300.0)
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


def _command_succeeds(argv: Sequence[str], *, timeout: float = 5) -> bool:
    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def _read_compose_version(docker: str, *, timeout: float = 5) -> tuple[int, int, int] | None:
    try:
        completed = subprocess.run(
            (docker, "compose", "version", "--short"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=timeout,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?", completed.stdout.strip())
    if match is None:
        return None
    return tuple(int(value) for value in match.groups())


def _version_text(version: tuple[int, int, int]) -> str:
    return ".".join(str(value) for value in version)


def _current_python_version() -> tuple[int, int]:
    return sys.version_info.major, sys.version_info.minor


def _doctor(root: Path) -> int:
    defects: list[str] = []
    runtime_issues: list[str] = []
    python_version = _current_python_version()
    minimum_python_text = _version_text((*MINIMUM_PYTHON_VERSION, 0))
    python_text = ".".join(str(value) for value in python_version)
    if python_version < MINIMUM_PYTHON_VERSION:
        print(f"[runtime] Python {python_text} unsupported; require >= {minimum_python_text}")
        runtime_issues.append(f"Python >= {minimum_python_text} is required")
    else:
        print(f"[ok] Python {python_text}")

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

    docker = shutil.which("docker")
    if docker:
        print("[runtime] Docker CLI detected")
        for arguments, label, required in (
            ((docker, "version"), "Docker daemon", True),
            ((docker, "buildx", "version"), "Docker Buildx plugin", True),
        ):
            state = "available" if _command_succeeds(arguments) else "unavailable"
            print(f"[runtime] {label} {state}")
            if required and state == "unavailable":
                runtime_issues.append(f"{label} is required")

        minimum_text = _version_text(MINIMUM_COMPOSE_VERSION)
        compose_version = _read_compose_version(docker)
        if compose_version is None:
            print(f"[runtime] Docker Compose unavailable or unreadable; require >= {minimum_text}")
            runtime_issues.append(f"Docker Compose >= {minimum_text} is required")
        elif compose_version < MINIMUM_COMPOSE_VERSION:
            print(
                "[runtime] Docker Compose "
                f"{_version_text(compose_version)} unsupported; require >= {minimum_text}"
            )
            runtime_issues.append(f"Docker Compose >= {minimum_text} is required")
        else:
            print(
                "[runtime] Docker Compose "
                f"{_version_text(compose_version)} available (minimum {minimum_text})"
            )
    else:
        print("[runtime] Docker CLI not detected; required for every container mode")
        runtime_issues.append("Docker CLI is required")

    if shutil.which("ollama"):
        print("[runtime] native Ollama CLI detected")
    else:
        print("[runtime] native Ollama CLI not detected; install only for native-host mode")

    if defects:
        for defect in defects:
            print(f"[error] {defect}")
        print(f"Doctor found {len(defects)} source defect(s).")
        return 1
    if runtime_issues:
        for issue in runtime_issues:
            print(f"[runtime-error] {issue}")
        print(
            f"Doctor found {len(runtime_issues)} runtime prerequisite issue(s) and no source "
            "defects."
        )
        return 2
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


def _workbench_url(root: Path) -> str:
    values = load_project_values(root)
    bind_address = get_text(values, "BIND_ADDRESS", default="127.0.0.1")
    if bind_address != "127.0.0.1":
        raise ConfigError("Workbench opening requires the supported IPv4 loopback bind")
    port = get_int(values, "WEBUI_PORT", default=3000, minimum=1, maximum=65535)
    return f"http://127.0.0.1:{port}{WORKBENCH_PATH}"


def _open_workbench(root: Path) -> int:
    url = _workbench_url(root)
    if webbrowser.open(url, new=2):
        print("Private Workbench opened.")
        return 0
    print(f"Browser launch was unavailable. Open {url}", file=sys.stderr)
    return 1


def _provision_models(root: Path, *, timeout: float) -> int:
    values = load_project_values(root)
    bind_address = get_text(values, "BIND_ADDRESS", default="127.0.0.1")
    host = f"[{bind_address}]" if ":" in bind_address else bind_address
    port = get_int(values, "WEBUI_PORT", default=3000, minimum=1, maximum=65535)
    result = provision_chat_models(
        base_url=f"http://{host}:{port}",
        email=get_text(values, "WEBUI_ADMIN_EMAIL", default="admin@local.invalid"),
        password=get_text(values, "WEBUI_ADMIN_PASSWORD"),
        model_ids=(get_text(values, "CHAT_MODEL"),),
        timeout=timeout,
    )
    print(
        "Open WebUI chat model access ready: "
        f"created={len(result.created)} updated={len(result.updated)} "
        f"existing={len(result.existing)} retired={len(result.retired)}"
    )
    return 0


def _provision_user(root: Path, *, timeout: float) -> int:
    ensure_standard_user_configuration(root)
    values = load_project_values(root)
    bind_address = get_text(values, "BIND_ADDRESS", default="127.0.0.1")
    if bind_address != "127.0.0.1":
        raise ConfigError("Daily-user provisioning requires the supported IPv4 loopback bind")
    port = get_int(values, "WEBUI_PORT", default=3000, minimum=1, maximum=65535)
    result = provision_standard_user(
        base_url=f"http://127.0.0.1:{port}",
        admin_email=get_text(values, "WEBUI_ADMIN_EMAIL", default="admin@local.invalid"),
        admin_password=get_text(values, "WEBUI_ADMIN_PASSWORD"),
        user_name=get_text(values, "WEBUI_STANDARD_USER_NAME"),
        user_email=get_text(values, "WEBUI_STANDARD_USER_EMAIL"),
        user_password=get_text(values, "WEBUI_STANDARD_USER_PASSWORD"),
        model_ids=(get_text(values, "CHAT_MODEL"),),
        timeout=timeout,
    )
    call_state = "on" if result.call_enabled else "off"
    stt_state = "on" if result.stt_enabled else "off"
    tts_state = "on" if result.tts_enabled else "off"
    print(
        "Daily Open WebUI account ready: "
        f"created={int(result.created)} role={result.role} "
        f"call={call_state} stt={stt_state} tts={tts_state}"
    )
    return 0


def _observe_continue_egress(root: Path, *, samples: int, requested_artifact: Path) -> int:
    artifact = continue_egress_artifact_path(root, requested_artifact)
    result = observe_continue_egress(samples=samples)
    write_continue_egress_artifact(artifact, result)
    buckets = result.endpoint_buckets
    print(
        "Continue traffic observation: "
        f"verdict={result.verdict} samples={result.samples_observed}/{result.samples_requested} "
        f"pid_set_stable={int(result.pid_set_stable)} "
        f"relay_bytes={buckets['exact_relay'].total_bytes} "
        f"other_loopback_bytes={buckets['other_loopback'].total_bytes} "
        f"non_loopback_bytes={buckets['non_loopback'].total_bytes} "
        f"unknown_interface_bytes={buckets['unknown_interface'].total_bytes}"
    )
    print(f"Artifact: {_display_path(artifact, root)}")
    return 0 if result.passed else 2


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


def _benchmark(root: Path, options: argparse.Namespace) -> int:
    values = load_project_values(root)
    bind_address = get_text(values, "BIND_ADDRESS", default="127.0.0.1")
    if bind_address != "127.0.0.1":
        raise ConfigError("Benchmarking requires the supported IPv4 loopback bind")
    port = get_int(values, "OLLAMA_PORT", default=11434, minimum=1, maximum=65535)
    project_name = get_text(values, "COMPOSE_PROJECT_NAME", default="privacy-first-local-llm")
    report = run_benchmark(
        base_url=f"http://127.0.0.1:{port}",
        model=get_text(values, "CHAT_MODEL"),
        runs=options.runs,
        output_tokens=options.output_tokens,
        context_tokens=get_int(
            values, "OLLAMA_CONTEXT_LENGTH", default=8192, minimum=128, maximum=1_048_576
        ),
        estimated_active_watts=options.estimated_active_watts,
        timeout=options.timeout,
        memory_observer=lambda: observe_project_service_memory(project_name=project_name),
    )
    artifact = benchmark_artifact_path(root=root, requested=options.artifact)
    write_benchmark_artifact(report, artifact)

    print(f"Measured runs: {report.measured_runs}")
    print(f"Median latency: {report.median_latency_ms:.3f} ms")
    print(f"P95 latency: {report.p95_latency_ms:.3f} ms")
    print(f"Median output rate: {report.median_output_tokens_per_second:.3f} tokens/s")
    if report.peak_observed_service_memory_mib is None:
        print("Peak observed service memory: unavailable")
    else:
        print(f"Peak observed service memory: {report.peak_observed_service_memory_mib:.3f} MiB")
    print(f"Estimated energy: {report.estimated_watt_hours:.6f} Wh (estimated, not measured)")
    print(f"Artifact: {_display_path(artifact, root)}")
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
        if options.command == "open":
            return _open_workbench(root)
        if options.command == "provision-models":
            return _provision_models(root, timeout=options.timeout)
        if options.command == "provision-user":
            return _provision_user(root, timeout=options.timeout)
        if options.command == "observe-continue-egress":
            return _observe_continue_egress(
                root,
                samples=options.samples,
                requested_artifact=options.artifact,
            )
        if options.command == "privacy":
            return _privacy(root, strict=options.strict)
        if options.command == "cost":
            return _cost(root, options)
        if options.command == "backup":
            return _backup(root, output_dir=options.output_dir)
        if options.command == "restore-check":
            return _restore_check(options.archive)
        if options.command == "benchmark":
            return _benchmark(root, options)
    except (
        BackupError,
        BenchmarkError,
        ConfigError,
        ContinueEgressError,
        OSError,
        ValueError,
        WebUIProvisionError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    raise AssertionError("argparse accepted an unknown command")


if __name__ == "__main__":
    raise SystemExit(main())
