"""Repeatable, redaction-safe performance checks for loopback Ollama."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import statistics
import subprocess
import tempfile
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    OpenerDirector,
    ProxyHandler,
    Request,
    build_opener,
)

PUBLIC_SYNTHETIC_WORKLOAD = (
    "Write one short sentence stating that this is a public synthetic local benchmark."
)
DEFAULT_MAX_RESPONSE_BYTES = 1_048_576
WARMUP_RUNS = 1
NANOSECONDS_PER_MILLISECOND = 1_000_000
NANOSECONDS_PER_SECOND = 1_000_000_000
NANOSECONDS_PER_HOUR = 3_600_000_000_000
MIB = 1024 * 1024
MODEL_DIGEST_PATTERN = re.compile(r"^(?:sha256:)?([0-9a-fA-F]{64})$")
PROJECT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
MEMORY_PATTERN = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTPE]?i?B)\s*/")
MEMORY_UNIT_BYTES = {
    "B": 1,
    "kB": 1000,
    "KB": 1000,
    "KiB": 1024,
    "MB": 1000**2,
    "MiB": 1024**2,
    "GB": 1000**3,
    "GiB": 1024**3,
    "TB": 1000**4,
    "TiB": 1024**4,
    "PB": 1000**5,
    "PiB": 1024**5,
    "EB": 1000**6,
    "EiB": 1024**6,
}


class BenchmarkError(RuntimeError):
    """A sanitized benchmark failure that never includes generated content."""


class RefuseRedirectHandler(HTTPRedirectHandler):
    """Prevent a loopback request from being redirected to another destination."""

    def redirect_request(
        self,
        req: Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


@dataclass(frozen=True)
class BenchmarkSample:
    """Only the numeric usage metrics retained from one measured run."""

    total_duration_ns: int
    load_duration_ns: int
    input_token_count: int
    input_eval_duration_ns: int
    output_token_count: int
    output_eval_duration_ns: int
    observed_service_memory_bytes: int | None = None

    @property
    def latency_ms(self) -> float:
        return self.total_duration_ns / NANOSECONDS_PER_MILLISECOND

    @property
    def output_tokens_per_second(self) -> float:
        return self.output_token_count / (self.output_eval_duration_ns / NANOSECONDS_PER_SECOND)


@dataclass(frozen=True)
class BenchmarkReport:
    """Sanitized measurements and a separately labeled energy estimate."""

    recorded_at: str
    base_url: str
    model: str
    model_digest: str
    context_token_cap: int
    output_token_cap: int
    estimated_active_watts: float
    samples: tuple[BenchmarkSample, ...]
    warmup_runs: int = WARMUP_RUNS
    energy_status: str = "estimated_not_measured"
    power_measurement_status: str = "not_run"

    @property
    def measured_runs(self) -> int:
        return len(self.samples)

    @property
    def median_latency_ms(self) -> float:
        return round(statistics.median(sample.latency_ms for sample in self.samples), 6)

    @property
    def p95_latency_ms(self) -> float:
        ordered = sorted(sample.latency_ms for sample in self.samples)
        nearest_rank = max(1, math.ceil(0.95 * len(ordered)))
        return round(ordered[nearest_rank - 1], 6)

    @property
    def median_output_tokens_per_second(self) -> float:
        return round(
            statistics.median(sample.output_tokens_per_second for sample in self.samples), 6
        )

    @property
    def peak_observed_service_memory_mib(self) -> float | None:
        observations = [
            sample.observed_service_memory_bytes
            for sample in self.samples
            if sample.observed_service_memory_bytes is not None
        ]
        if not observations:
            return None
        return round(max(observations) / MIB, 6)

    @property
    def estimated_watt_hours(self) -> float:
        measured_duration_ns = sum(sample.total_duration_ns for sample in self.samples)
        return round(self.estimated_active_watts * measured_duration_ns / NANOSECONDS_PER_HOUR, 6)

    def artifact_payload(self) -> dict[str, object]:
        """Return the allowlisted artifact fields; generated content is never retained."""

        sample_payloads = [
            {
                "run": index,
                "latency_ms": round(sample.latency_ms, 6),
                "load_duration_ms": round(sample.load_duration_ns / NANOSECONDS_PER_MILLISECOND, 6),
                "input_token_count": sample.input_token_count,
                "input_eval_duration_ms": round(
                    sample.input_eval_duration_ns / NANOSECONDS_PER_MILLISECOND, 6
                ),
                "output_token_count": sample.output_token_count,
                "output_eval_duration_ms": round(
                    sample.output_eval_duration_ns / NANOSECONDS_PER_MILLISECOND, 6
                ),
                "output_tokens_per_second": round(sample.output_tokens_per_second, 6),
                "observed_service_memory_mib": (
                    round(sample.observed_service_memory_bytes / MIB, 6)
                    if sample.observed_service_memory_bytes is not None
                    else None
                ),
            }
            for index, sample in enumerate(self.samples, start=1)
        ]
        return {
            "schema_version": 1,
            "benchmark_kind": "ollama_local_synthetic",
            "recorded_at": self.recorded_at,
            "endpoint": f"{self.base_url}/api/generate",
            "model": {
                "name": self.model,
                "digest": self.model_digest,
            },
            "workload": {
                "input_kind": "fixed_public_synthetic",
                "warmup_runs": self.warmup_runs,
                "measured_runs": self.measured_runs,
                "context_token_cap": self.context_token_cap,
                "output_token_cap": self.output_token_cap,
                "temperature": 0,
                "seed": 42,
                "streaming": False,
                "reasoning_mode": False,
            },
            "measurements": {
                "samples": sample_payloads,
                "summary": {
                    "median_latency_ms": self.median_latency_ms,
                    "p95_latency_ms": self.p95_latency_ms,
                    "median_output_tokens_per_second": (self.median_output_tokens_per_second),
                    "peak_observed_service_memory_mib": (self.peak_observed_service_memory_mib),
                    "memory_observation_method": "docker_stats_point_samples_when_available",
                },
            },
            "energy_estimate": {
                "status": self.energy_status,
                "estimated_active_watts": self.estimated_active_watts,
                "estimated_watt_hours": self.estimated_watt_hours,
                "duration_basis": "sum_of_measured_ollama_total_duration",
            },
            "power_measurement": {
                "status": self.power_measurement_status,
                "instrument": None,
                "scope": "wall_power",
            },
        }


def require_exact_loopback_base_url(base_url: str) -> None:
    """Accept only an HTTP origin on the exact supported IPv4 loopback address."""

    parsed = urlsplit(base_url)
    valid = (
        parsed.scheme == "http"
        and parsed.hostname == "127.0.0.1"
        and parsed.port is not None
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )
    if not valid:
        raise ValueError("Benchmark URL must be an exact http://127.0.0.1:PORT origin")


def build_local_opener() -> OpenerDirector:
    """Build an opener that ignores inherited proxies and never follows redirects."""

    return build_opener(ProxyHandler({}), RefuseRedirectHandler())


def _read_json(
    request: Request,
    *,
    timeout: float,
    max_response_bytes: int,
    opener: Callable[..., Any] | OpenerDirector,
) -> object:
    try:
        open_request = opener.open if isinstance(opener, OpenerDirector) else opener
        with open_request(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if status < 200 or status >= 300:
                raise BenchmarkError(f"Local benchmark service returned HTTP {status}")
            body = response.read(max_response_bytes + 1)
            if len(body) > max_response_bytes:
                raise BenchmarkError("Local benchmark result exceeded the safety limit")
    except HTTPError as exc:
        raise BenchmarkError(f"Local benchmark service returned HTTP {exc.code}") from exc
    except BenchmarkError:
        raise
    except (URLError, TimeoutError, OSError) as exc:
        raise BenchmarkError("Unable to reach the local benchmark service") from exc

    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BenchmarkError("Local benchmark service returned invalid JSON") from exc


def _model_digest(
    *,
    base_url: str,
    model: str,
    timeout: float,
    opener: Callable[..., Any] | OpenerDirector,
) -> str:
    request = Request(
        f"{base_url}/api/tags",
        headers={"Accept": "application/json"},
        method="GET",
    )
    payload = _read_json(
        request,
        timeout=timeout,
        max_response_bytes=DEFAULT_MAX_RESPONSE_BYTES,
        opener=opener,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise BenchmarkError("Local model inventory metadata was invalid")
    for candidate in payload["models"]:
        if not isinstance(candidate, dict):
            continue
        if candidate.get("name") != model and candidate.get("model") != model:
            continue
        digest = candidate.get("digest")
        match = MODEL_DIGEST_PATTERN.fullmatch(digest) if isinstance(digest, str) else None
        if match is None:
            raise BenchmarkError("Local model digest metadata was invalid")
        return f"sha256:{match.group(1).lower()}"
    raise BenchmarkError("Selected model was not present in the local inventory")


def _metric(payload: dict[str, object], name: str, *, positive: bool) -> int:
    value = payload.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise BenchmarkError("Local benchmark usage metrics were invalid")
    if (positive and value <= 0) or (not positive and value < 0):
        raise BenchmarkError("Local benchmark usage metrics were invalid")
    return value


def _generate_sample(
    *,
    base_url: str,
    model: str,
    output_tokens: int,
    context_tokens: int,
    timeout: float,
    max_response_bytes: int,
    opener: Callable[..., Any] | OpenerDirector,
) -> BenchmarkSample:
    request_body = {
        "model": model,
        "prompt": PUBLIC_SYNTHETIC_WORKLOAD,
        "stream": False,
        "think": False,
        "keep_alive": "5m",
        "options": {
            "temperature": 0,
            "seed": 42,
            "num_ctx": context_tokens,
            "num_predict": output_tokens,
        },
    }
    request = Request(
        f"{base_url}/api/generate",
        data=json.dumps(request_body, separators=(",", ":")).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        method="POST",
    )
    payload = _read_json(
        request,
        timeout=timeout,
        max_response_bytes=max_response_bytes,
        opener=opener,
    )
    if not isinstance(payload, dict):
        raise BenchmarkError("Local benchmark usage metrics were invalid")

    payload.pop("response", None)
    payload.pop("thinking", None)
    payload.pop("context", None)
    if payload.get("done") is not True:
        raise BenchmarkError("Local benchmark usage metrics were invalid")
    response_model = payload.get("model")
    if response_model is not None and response_model != model:
        raise BenchmarkError("Local benchmark model identity was inconsistent")

    sample = BenchmarkSample(
        total_duration_ns=_metric(payload, "total_duration", positive=True),
        load_duration_ns=_metric(payload, "load_duration", positive=False),
        input_token_count=_metric(payload, "prompt_eval_count", positive=True),
        input_eval_duration_ns=_metric(payload, "prompt_eval_duration", positive=True),
        output_token_count=_metric(payload, "eval_count", positive=True),
        output_eval_duration_ns=_metric(payload, "eval_duration", positive=True),
    )
    component_durations = (
        sample.load_duration_ns,
        sample.input_eval_duration_ns,
        sample.output_eval_duration_ns,
    )
    if sample.output_token_count > output_tokens or any(
        duration > sample.total_duration_ns for duration in component_durations
    ):
        raise BenchmarkError("Local benchmark usage metrics were invalid")
    return sample


def _positive_number(name: str, value: object) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be finite and greater than zero")
    return number


def _bounded_integer(name: str, value: object, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def run_benchmark(
    *,
    base_url: str,
    model: str,
    runs: int,
    output_tokens: int,
    context_tokens: int,
    estimated_active_watts: object,
    timeout: object = 300,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    opener: Callable[..., Any] | OpenerDirector | None = None,
    memory_observer: Callable[[], int | None] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> BenchmarkReport:
    """Run one warm-up and bounded measured samples using only a public workload."""

    require_exact_loopback_base_url(base_url)
    normalized_base_url = base_url.rstrip("/")
    if not model or len(model) > 256 or any(character.isspace() for character in model):
        raise ValueError("Benchmark model name must be a bounded non-whitespace value")
    measured_runs = _bounded_integer("runs", runs, minimum=1, maximum=100)
    token_cap = _bounded_integer("output_tokens", output_tokens, minimum=1, maximum=4096)
    context_cap = _bounded_integer("context_tokens", context_tokens, minimum=128, maximum=1_048_576)
    response_limit = _bounded_integer(
        "max_response_bytes", max_response_bytes, minimum=1, maximum=16_777_216
    )
    active_watts = _positive_number("estimated_active_watts", estimated_active_watts)
    timeout_seconds = _positive_number("timeout", timeout)
    local_opener = opener or build_local_opener()

    digest = _model_digest(
        base_url=normalized_base_url,
        model=model,
        timeout=timeout_seconds,
        opener=local_opener,
    )
    _generate_sample(
        base_url=normalized_base_url,
        model=model,
        output_tokens=token_cap,
        context_tokens=context_cap,
        timeout=timeout_seconds,
        max_response_bytes=response_limit,
        opener=local_opener,
    )

    samples: list[BenchmarkSample] = []
    for _run in range(measured_runs):
        sample = _generate_sample(
            base_url=normalized_base_url,
            model=model,
            output_tokens=token_cap,
            context_tokens=context_cap,
            timeout=timeout_seconds,
            max_response_bytes=response_limit,
            opener=local_opener,
        )
        observed_memory: int | None = None
        if memory_observer is not None:
            try:
                candidate = memory_observer()
            except Exception:
                candidate = None
            if isinstance(candidate, int) and not isinstance(candidate, bool) and candidate >= 0:
                observed_memory = candidate
        samples.append(
            BenchmarkSample(
                total_duration_ns=sample.total_duration_ns,
                load_duration_ns=sample.load_duration_ns,
                input_token_count=sample.input_token_count,
                input_eval_duration_ns=sample.input_eval_duration_ns,
                output_token_count=sample.output_token_count,
                output_eval_duration_ns=sample.output_eval_duration_ns,
                observed_service_memory_bytes=observed_memory,
            )
        )

    now = (clock or (lambda: datetime.now(UTC)))()
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    recorded_at = now.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return BenchmarkReport(
        recorded_at=recorded_at,
        base_url=normalized_base_url,
        model=model,
        model_digest=digest,
        context_token_cap=context_cap,
        output_token_cap=token_cap,
        estimated_active_watts=active_watts,
        samples=tuple(samples),
    )


def _memory_bytes(text: str) -> int | None:
    match = MEMORY_PATTERN.match(text)
    if match is None:
        return None
    multiplier = MEMORY_UNIT_BYTES.get(match.group(2))
    if multiplier is None:
        return None
    return round(float(match.group(1)) * multiplier)


def observe_project_service_memory(
    *, project_name: str, docker: str | None = None, timeout: float = 10
) -> int | None:
    """Point-sample aggregate memory for only containers in one Compose project."""

    if not PROJECT_NAME_PATTERN.fullmatch(project_name):
        return None
    docker_path = docker or shutil.which("docker")
    if docker_path is None:
        return None
    try:
        containers = subprocess.run(
            (
                docker_path,
                "ps",
                "--quiet",
                "--filter",
                f"label=com.docker.compose.project={project_name}",
            ),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=timeout,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if containers.returncode != 0 or len(containers.stdout) > 65_536:
            return None
        container_ids = tuple(line for line in containers.stdout.splitlines() if line)[:64]
        if not container_ids:
            return None
        stats = subprocess.run(
            (docker_path, "stats", "--no-stream", "--format", "{{.MemUsage}}", *container_ids),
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
    if stats.returncode != 0 or len(stats.stdout) > 65_536:
        return None
    observations = [_memory_bytes(line) for line in stats.stdout.splitlines() if line]
    if not observations or any(value is None for value in observations):
        return None
    return sum(value for value in observations if value is not None)


def benchmark_artifact_path(*, root: Path, requested: Path) -> Path:
    """Confine artifacts to the repository's non-symlinked artifacts directory."""

    project_root = root.resolve(strict=True)
    artifacts_root = project_root / "artifacts"
    requested_path = requested if requested.is_absolute() else project_root / requested
    destination = Path(os.path.abspath(requested_path))
    try:
        relative = destination.relative_to(artifacts_root)
    except ValueError as exc:
        raise ValueError(
            "Benchmark artifact must be inside the project artifacts directory"
        ) from exc
    if not relative.parts:
        raise ValueError("Benchmark artifact must name a file inside the artifacts directory")

    current = artifacts_root
    for component in relative.parts[:-1]:
        if current.is_symlink():
            raise ValueError("Benchmark artifact path cannot contain a symbolic link")
        if current.exists() and not current.is_dir():
            raise ValueError("Benchmark artifact parent must be a directory")
        current /= component
    if current.is_symlink():
        raise ValueError("Benchmark artifact path cannot contain a symbolic link")
    if current.exists() and not current.is_dir():
        raise ValueError("Benchmark artifact parent must be a directory")
    if destination.is_symlink():
        raise ValueError("Benchmark artifact destination cannot be a symbolic link")
    if destination.exists() and not destination.is_file():
        raise ValueError("Benchmark artifact destination must be a regular file")
    return destination


def write_benchmark_artifact(report: BenchmarkReport, path: Path) -> None:
    """Atomically write a mode-0600 artifact containing only allowlisted metrics."""

    destination = Path(os.path.abspath(path))
    if destination.is_symlink():
        raise BenchmarkError("Benchmark artifact destination cannot be a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if destination.parent.is_symlink():
        raise BenchmarkError("Benchmark artifact parent cannot be a symbolic link")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    temporary_path = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(report.artifact_payload(), stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if destination.is_symlink():
            raise BenchmarkError("Benchmark artifact destination cannot be a symbolic link")
        os.replace(temporary_path, destination)
        destination.chmod(0o600)
    except BaseException:
        with suppress(OSError):
            os.close(descriptor)
        temporary_path.unlink(missing_ok=True)
        raise
