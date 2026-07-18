"""Bounded, metadata-only observation of Visual Studio Code network traffic."""

from __future__ import annotations

import csv
import ipaddress
import json
import os
import re
import selectors
import signal
import subprocess
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Protocol

VSCODE_BUNDLE_CONTENTS = Path("/Applications/Visual Studio Code.app/Contents")
EXACT_RELAY_ENDPOINT = "127.0.0.1:11435"
NETTOP_REQUIRED_HEADERS = ("time", "interface", "state", "bytes_in", "bytes_out")
ENDPOINT_BUCKETS = (
    "exact_relay",
    "other_loopback",
    "non_loopback",
    "unknown_interface",
)
PROCESS_ROLES = frozenset(
    {
        "vscode_main",
        "extension_host",
        "renderer",
        "gpu",
        "helper",
        "bundle_process",
    }
)
VERDICTS = frozenset(
    {
        "pass_bounded_observation",
        "fail_pid_instability",
        "fail_observed_egress",
        "inconclusive_sample_shortfall",
        "inconclusive_no_relay_traffic",
    }
)
DEFAULT_MAX_CSV_BYTES = 8 * 1024 * 1024
DEFAULT_MAX_PROCESS_BYTES = 2 * 1024 * 1024
DEFAULT_SAMPLE_INTERVAL_SECONDS = 1
MAX_SAMPLES = 3600
_MINIMAL_ENVIRONMENT = {
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin:/bin",
}
_PROCESS_LINE = re.compile(r"^\s*([0-9]+)\s+([0-9]+)\s+(.+?)\s*$")
_PROCESS_ROW = re.compile(r"^.+\.([0-9]+)$")
_SAMPLE_ROW = re.compile(r"^[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?$")
_CONNECTION_ROW = re.compile(r"^(?:tcp|udp)[46]\s+(.+?)<->(.+)$")
_BRACKET_ENDPOINT = re.compile(r"^\[([^]]+)]:(\d+)$")
_IPV4_ENDPOINT = re.compile(r"^([0-9]+(?:\.[0-9]+){3}):(\d+)$")
_DOTTED_ENDPOINT = re.compile(r"^(.+)\.(\d+)$")
_UNKNOWN_INTERFACES = frozenset({"", "-", "?", "n/a", "undefined", "unknown"})
_RECORDED_AT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


class ContinueEgressError(RuntimeError):
    """A sanitized failure that never includes process paths or raw network rows."""


@dataclass(frozen=True, order=True)
class BundleProcess:
    """A Visual Studio Code bundle PID with an allowlisted, non-identifying role."""

    pid: int
    role: str

    def __post_init__(self) -> None:
        if (
            isinstance(self.pid, bool)
            or not isinstance(self.pid, int)
            or self.pid <= 0
            or not isinstance(self.role, str)
            or self.role not in PROCESS_ROLES
        ):
            raise ValueError("Visual Studio Code process metadata was invalid")


@dataclass(frozen=True)
class EndpointAggregate:
    """Positive byte deltas accumulated for one sanitized destination bucket."""

    bytes_in: int = 0
    bytes_out: int = 0
    positive_rows: int = 0

    def __post_init__(self) -> None:
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0
            for value in (self.bytes_in, self.bytes_out, self.positive_rows)
        ):
            raise ValueError("Endpoint aggregate metadata was invalid")

    @property
    def total_bytes(self) -> int:
        return self.bytes_in + self.bytes_out


@dataclass(frozen=True)
class ParsedNettop:
    """The only information retained after reducing raw nettop CSV in memory."""

    samples_observed: int
    buckets: dict[str, EndpointAggregate]


@dataclass(frozen=True)
class ContinueEgressResult:
    """A bounded observation summary suitable for redaction-safe CLI output."""

    recorded_at: str
    samples_requested: int
    samples_observed: int
    process_count: int
    process_roles: dict[str, int]
    pid_set_stable: bool
    endpoint_buckets: dict[str, EndpointAggregate]
    verdict: str

    def __post_init__(self) -> None:
        self._validate_metadata()

    def _validate_metadata(self) -> None:
        numeric = (
            self.samples_requested,
            self.samples_observed,
            self.process_count,
        )
        roles_valid = (
            set(self.process_roles).issubset(PROCESS_ROLES)
            and all(
                not isinstance(count, bool) and isinstance(count, int) and count > 0
                for count in self.process_roles.values()
            )
            and sum(self.process_roles.values()) == self.process_count
        )
        if (
            _RECORDED_AT.fullmatch(self.recorded_at) is None
            or any(isinstance(value, bool) or not isinstance(value, int) for value in numeric)
            or self.samples_requested <= 0
            or self.samples_observed <= 0
            or self.process_count <= 0
            or not isinstance(self.pid_set_stable, bool)
            or not roles_valid
            or set(self.endpoint_buckets) != set(ENDPOINT_BUCKETS)
            or not all(
                isinstance(value, EndpointAggregate) for value in self.endpoint_buckets.values()
            )
            or self.verdict not in VERDICTS
        ):
            raise ValueError("Continue egress summary metadata was invalid")

    @property
    def passed(self) -> bool:
        return self.verdict == "pass_bounded_observation"

    def artifact_payload(self) -> dict[str, object]:
        """Return the exact allowlist persisted for an observation."""

        self._validate_metadata()
        buckets = {bucket: asdict(self.endpoint_buckets[bucket]) for bucket in ENDPOINT_BUCKETS}
        return {
            "schema_version": 1,
            "observation_kind": "continue_host_egress_bounded",
            "recorded_at": self.recorded_at,
            "scope": {
                "application": "Visual Studio Code",
                "relay_endpoint": EXACT_RELAY_ENDPOINT,
                "sample_interval_seconds": DEFAULT_SAMPLE_INTERVAL_SECONDS,
                "samples_requested": self.samples_requested,
                "samples_observed": self.samples_observed,
                "process_count": self.process_count,
                "process_roles": dict(sorted(self.process_roles.items())),
                "pid_set_stable": self.pid_set_stable,
            },
            "endpoint_buckets": buckets,
            "verdict": self.verdict,
        }


class ProcessRunner(Protocol):
    def __call__(self, arguments: tuple[str, ...], **options: object) -> object: ...


class NettopRunner(Protocol):
    def __call__(
        self,
        command: tuple[str, ...],
        *,
        window_seconds: float,
        max_output_bytes: int,
    ) -> str: ...


def _role_for_executable(executable: str, bundle_prefix: str) -> str:
    relative = executable.removeprefix(bundle_prefix)
    if relative == "MacOS/Electron":
        return "vscode_main"
    if "/Code Helper (Plugin).app/" in f"/{relative}":
        return "extension_host"
    if "/Code Helper (Renderer).app/" in f"/{relative}":
        return "renderer"
    if "/Code Helper (GPU).app/" in f"/{relative}":
        return "gpu"
    if "/Code Helper.app/" in f"/{relative}":
        return "helper"
    return "bundle_process"


def discover_vscode_bundle_processes(
    *,
    bundle_contents: Path = VSCODE_BUNDLE_CONTENTS,
    runner: ProcessRunner = subprocess.run,
    timeout: float = 5.0,
    max_output_bytes: int = DEFAULT_MAX_PROCESS_BYTES,
) -> tuple[BundleProcess, ...]:
    """Discover only executables whose absolute path is beneath the exact VS Code bundle."""

    if timeout <= 0 or max_output_bytes <= 0:
        raise ValueError("Process discovery limits must be positive")
    bundle = PurePosixPath(str(bundle_contents))
    if not bundle.is_absolute() or ".." in bundle.parts:
        raise ValueError("Visual Studio Code bundle path must be absolute")
    bundle_prefix = f"{bundle.as_posix().rstrip('/')}/"
    try:
        completed = runner(
            ("/bin/ps", "-axo", "pid=,ppid=,comm="),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
            env=dict(_MINIMAL_ENVIRONMENT),
        )
    except Exception:
        raise ContinueEgressError("Visual Studio Code process discovery failed") from None

    returncode = getattr(completed, "returncode", None)
    output = getattr(completed, "stdout", None)
    if returncode != 0 or not isinstance(output, str):
        raise ContinueEgressError("Visual Studio Code process discovery failed")
    if len(output.encode("utf-8")) > max_output_bytes:
        raise ContinueEgressError("Visual Studio Code process discovery exceeded the safety limit")

    discovered: dict[int, BundleProcess] = {}
    for line in output.splitlines():
        match = _PROCESS_LINE.fullmatch(line)
        if match is None:
            continue
        pid_text, _parent_pid, executable = match.groups()
        executable_path = PurePosixPath(executable)
        if (
            not executable.startswith(bundle_prefix)
            or not executable_path.is_absolute()
            or ".." in executable_path.parts
        ):
            continue
        pid = int(pid_text)
        process = BundleProcess(
            pid=pid,
            role=_role_for_executable(executable, bundle_prefix),
        )
        previous = discovered.get(pid)
        if previous is not None and previous != process:
            raise ContinueEgressError("Visual Studio Code process discovery was inconsistent")
        discovered[pid] = process

    if not discovered:
        raise ContinueEgressError("Visual Studio Code process discovery found no bundle processes")
    return tuple(discovered[pid] for pid in sorted(discovered))


def build_nettop_command(processes: Sequence[BundleProcess]) -> tuple[str, ...]:
    """Build the fixed metadata-only nettop invocation with exact numeric PID filters."""

    unique = {process.pid: process for process in processes}
    if not unique or len(unique) != len(processes):
        raise ValueError("Visual Studio Code process selection was invalid")
    command = [
        "/usr/bin/nettop",
        "-n",
        "-x",
        "-d",
        "-L",
        "0",
        "-s",
        str(DEFAULT_SAMPLE_INTERVAL_SECONDS),
    ]
    for pid in sorted(unique):
        command.extend(("-p", str(pid)))
    return tuple(command)


def _parse_endpoint(value: str) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, int] | None:
    value = value.strip()
    match = (
        _BRACKET_ENDPOINT.fullmatch(value)
        or _IPV4_ENDPOINT.fullmatch(value)
        or _DOTTED_ENDPOINT.fullmatch(value)
    )
    if match is None:
        return None
    try:
        address = ipaddress.ip_address(match.group(1))
        port = int(match.group(2))
    except ValueError:
        return None
    if port < 0 or port > 65535:
        return None
    return address, port


def _loopback_address(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def _classify_connection(descriptor: str, interface: str) -> str:
    match = _CONNECTION_ROW.fullmatch(descriptor)
    if match is None:
        return "unknown_interface"
    left = _parse_endpoint(match.group(1))
    right = _parse_endpoint(match.group(2))
    if left is None or right is None:
        return "unknown_interface"
    left_address = _loopback_address(left[0])
    right_address = _loopback_address(right[0])
    if not left_address.is_loopback or not right_address.is_loopback:
        return "non_loopback"
    if interface.strip().lower() in _UNKNOWN_INTERFACES or interface.strip() != "lo0":
        return "unknown_interface"
    relay = ipaddress.IPv4Address("127.0.0.1")
    if (left_address == relay and left[1] == 11435) or (
        right_address == relay and right[1] == 11435
    ):
        return "exact_relay"
    return "other_loopback"


def _parse_byte_delta(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError:
        raise ContinueEgressError("nettop CSV contained invalid byte metadata") from None
    if parsed < 0:
        raise ContinueEgressError("nettop CSV contained invalid byte metadata")
    return parsed


def parse_nettop_csv(
    raw_csv: str,
    *,
    processes: Sequence[BundleProcess],
    max_csv_bytes: int = DEFAULT_MAX_CSV_BYTES,
) -> ParsedNettop:
    """Reduce raw nettop rows in memory into four fixed endpoint buckets."""

    if not isinstance(raw_csv, str) or not raw_csv or "\x00" in raw_csv:
        raise ContinueEgressError("nettop returned empty or malformed CSV")
    if max_csv_bytes <= 0:
        raise ValueError("nettop CSV safety limit must be positive")
    if len(raw_csv.encode("utf-8")) > max_csv_bytes:
        raise ContinueEgressError("nettop CSV exceeded the safety limit")
    known_pids = {process.pid for process in processes}
    if not known_pids or len(known_pids) != len(processes):
        raise ValueError("Visual Studio Code process selection was invalid")

    try:
        rows = csv.reader(raw_csv.splitlines(), strict=True)
        header = next(rows)
    except (StopIteration, csv.Error):
        raise ContinueEgressError("nettop returned empty or malformed CSV") from None
    if (
        len(header) < len(NETTOP_REQUIRED_HEADERS)
        or tuple(header[: len(NETTOP_REQUIRED_HEADERS)]) != NETTOP_REQUIRED_HEADERS
        or any(not name for name in header)
        or len(set(header)) != len(header)
    ):
        raise ContinueEgressError("nettop CSV headers were invalid")

    mutable = {bucket: [0, 0, 0] for bucket in ENDPOINT_BUCKETS}
    samples_observed = 0
    current_pid: int | None = None
    try:
        for row in rows:
            if not row or all(not value for value in row):
                continue
            if len(row) != len(header):
                raise ContinueEgressError("nettop CSV rows were malformed")
            descriptor = row[0].strip()
            if _SAMPLE_ROW.fullmatch(descriptor):
                samples_observed += 1
                current_pid = None
                continue
            connection_match = _CONNECTION_ROW.fullmatch(descriptor)
            if connection_match is not None:
                if current_pid is None:
                    raise ContinueEgressError("nettop CSV rows were malformed")
                bytes_in = _parse_byte_delta(row[3])
                bytes_out = _parse_byte_delta(row[4])
                if bytes_in == 0 and bytes_out == 0:
                    continue
                bucket = _classify_connection(descriptor, row[1])
                mutable[bucket][0] += bytes_in
                mutable[bucket][1] += bytes_out
                mutable[bucket][2] += 1
                continue
            process_match = _PROCESS_ROW.fullmatch(descriptor)
            if process_match is not None:
                pid = int(process_match.group(1))
                if pid not in known_pids:
                    raise ContinueEgressError("nettop CSV process metadata was invalid")
                current_pid = pid
                continue
            raise ContinueEgressError("nettop CSV rows were malformed")
    except (csv.Error, UnicodeError):
        raise ContinueEgressError("nettop CSV rows were malformed") from None

    if samples_observed == 0:
        raise ContinueEgressError("nettop CSV contained no observation samples")
    buckets = {
        bucket: EndpointAggregate(bytes_in=values[0], bytes_out=values[1], positive_rows=values[2])
        for bucket, values in mutable.items()
    }
    return ParsedNettop(samples_observed=samples_observed, buckets=buckets)


def _terminate_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=3.0)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)


def _capture_nettop_csv(
    command: tuple[str, ...],
    *,
    window_seconds: float,
    max_output_bytes: int,
) -> str:
    """Capture a fixed observation window without writing raw rows to a file."""

    if window_seconds <= 0 or max_output_bytes <= 0:
        raise ValueError("nettop observation limits must be positive")
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=dict(_MINIMAL_ENVIRONMENT),
            close_fds=True,
        )
    except (OSError, ValueError):
        raise ContinueEgressError("nettop observation failed to start") from None
    if process.stdout is None:
        _terminate_process(process)
        raise ContinueEgressError("nettop observation failed to start")

    selector = selectors.DefaultSelector()
    chunks: list[bytes] = []
    total_bytes = 0
    deadline = time.monotonic() + window_seconds
    reached_eof = False
    capture_error: ContinueEgressError | None = None
    try:
        selector.register(process.stdout, selectors.EVENT_READ)
        while time.monotonic() < deadline and not reached_eof:
            remaining = max(0.0, deadline - time.monotonic())
            events = selector.select(timeout=min(0.25, remaining))
            for key, _event in events:
                chunk = os.read(key.fd, 65_536)
                if not chunk:
                    reached_eof = True
                    break
                total_bytes += len(chunk)
                if total_bytes > max_output_bytes:
                    raise ContinueEgressError("nettop CSV exceeded the safety limit")
                chunks.append(chunk)
            if process.poll() is not None and not events:
                break
    except ContinueEgressError as exc:
        capture_error = exc
    finally:
        selector.close()
        _terminate_process(process)
        if capture_error is None:
            trailing = process.stdout.read(max_output_bytes - total_bytes + 1)
            total_bytes += len(trailing)
            if total_bytes > max_output_bytes:
                capture_error = ContinueEgressError("nettop CSV exceeded the safety limit")
            elif trailing:
                chunks.append(trailing)
        process.stdout.close()

    if capture_error is not None:
        raise capture_error
    if process.returncode not in {0, -signal.SIGTERM}:
        raise ContinueEgressError("nettop observation failed")
    try:
        return b"".join(chunks).decode("utf-8")
    except UnicodeDecodeError:
        raise ContinueEgressError("nettop returned malformed CSV") from None


def _validate_samples(samples: int) -> None:
    if isinstance(samples, bool) or not isinstance(samples, int) or not 1 <= samples <= MAX_SAMPLES:
        raise ValueError(f"samples must be between 1 and {MAX_SAMPLES}")


def _normalized_processes(processes: Sequence[BundleProcess]) -> tuple[BundleProcess, ...]:
    normalized = tuple(sorted(processes))
    if not normalized or len({item.pid for item in normalized}) != len(normalized):
        raise ContinueEgressError("Visual Studio Code process discovery was invalid")
    return normalized


def _verdict(
    *,
    pid_set_stable: bool,
    samples_requested: int,
    parsed: ParsedNettop,
) -> str:
    if not pid_set_stable:
        return "fail_pid_instability"
    if parsed.buckets["non_loopback"].total_bytes > 0 or (
        parsed.buckets["unknown_interface"].total_bytes > 0
    ):
        return "fail_observed_egress"
    if parsed.samples_observed < samples_requested:
        return "inconclusive_sample_shortfall"
    if parsed.buckets["exact_relay"].total_bytes <= 0:
        return "inconclusive_no_relay_traffic"
    return "pass_bounded_observation"


def observe_continue_egress(
    *,
    samples: int = 180,
    discoverer: Callable[[], Sequence[BundleProcess]] = discover_vscode_bundle_processes,
    nettop_runner: NettopRunner = _capture_nettop_csv,
    clock: Callable[[], str] | None = None,
    max_csv_bytes: int = DEFAULT_MAX_CSV_BYTES,
) -> ContinueEgressResult:
    """Observe a bounded VS Code window and return only a sanitized summary."""

    _validate_samples(samples)
    try:
        start_processes = _normalized_processes(discoverer())
        command = build_nettop_command(start_processes)
        raw_csv = nettop_runner(
            command,
            window_seconds=float(samples * DEFAULT_SAMPLE_INTERVAL_SECONDS),
            max_output_bytes=max_csv_bytes,
        )
    except ContinueEgressError:
        raise
    except Exception:
        raise ContinueEgressError("Continue egress observation failed") from None

    try:
        parsed = parse_nettop_csv(
            raw_csv,
            processes=start_processes,
            max_csv_bytes=max_csv_bytes,
        )
    finally:
        raw_csv = ""

    try:
        end_processes = _normalized_processes(discoverer())
    except ContinueEgressError:
        raise
    except Exception:
        raise ContinueEgressError("Visual Studio Code process discovery failed") from None
    stable = start_processes == end_processes
    role_counts = dict(sorted(Counter(process.role for process in start_processes).items()))
    recorded_at = (
        clock()
        if clock is not None
        else datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    return ContinueEgressResult(
        recorded_at=recorded_at,
        samples_requested=samples,
        samples_observed=parsed.samples_observed,
        process_count=len(start_processes),
        process_roles=role_counts,
        pid_set_stable=stable,
        endpoint_buckets=parsed.buckets,
        verdict=_verdict(
            pid_set_stable=stable,
            samples_requested=samples,
            parsed=parsed,
        ),
    )


def _existing_path_components(path: Path) -> tuple[Path, ...]:
    components: list[Path] = []
    current = path
    while current != current.parent:
        components.append(current)
        current = current.parent
    return tuple(reversed(components))


def _reject_symlinked_directory(path: Path) -> None:
    for component in _existing_path_components(path):
        if component.is_symlink():
            raise ValueError("Artifact path must not contain a symbolic link")
        if component.exists() and not component.is_dir():
            raise ValueError("Artifact parent must be a directory")


def continue_egress_artifact_path(project_root: Path, requested: Path) -> Path:
    """Confine an artifact lexically beneath the project artifacts directory."""

    root = Path(os.path.abspath(project_root))
    destination = Path(os.path.abspath(requested if requested.is_absolute() else root / requested))
    artifacts = root / "artifacts"
    try:
        destination.relative_to(artifacts)
    except ValueError as exc:
        raise ValueError(
            "Continue egress artifact must be inside the project artifacts directory"
        ) from exc
    _reject_symlinked_directory(destination.parent)
    if destination.is_symlink():
        raise ValueError("Continue egress artifact must not be a symbolic link")
    if destination.exists() and not destination.is_file():
        raise ValueError("Continue egress artifact must be a regular file")
    return destination


def write_continue_egress_artifact(
    destination: Path,
    result: ContinueEgressResult,
) -> Path:
    """Atomically persist only the allowlisted summary at mode 0600."""

    destination = Path(os.path.abspath(destination))
    try:
        _reject_symlinked_directory(destination.parent)
    except ValueError as exc:
        message = (
            "Continue egress artifact path must not contain a symbolic link"
            if "symbolic link" in str(exc)
            else "Continue egress artifact parent must be a directory"
        )
        raise ContinueEgressError(message) from None
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if destination.is_symlink():
        raise ContinueEgressError("Continue egress artifact must not be a symbolic link")
    if destination.exists() and not destination.is_file():
        raise ContinueEgressError("Continue egress artifact must be a regular file")

    descriptor = -1
    temporary: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
            text=True,
        )
        temporary = Path(temporary_name)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            descriptor = -1
            json.dump(result.artifact_payload(), stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if destination.is_symlink():
            raise ContinueEgressError("Continue egress artifact must not be a symbolic link")
        os.replace(temporary, destination)
        destination.chmod(0o600)
    except ContinueEgressError:
        raise
    except OSError:
        raise ContinueEgressError("Unable to write the Continue egress artifact") from None
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return destination
