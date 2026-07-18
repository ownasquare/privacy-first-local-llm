"""Current-macOS adapter for bounded, metadata-only Continue traffic observation."""

from __future__ import annotations

import csv
import re
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Protocol

from local_llm_ops.continue_egress import (
    DEFAULT_MAX_CSV_BYTES,
    DEFAULT_SAMPLE_INTERVAL_SECONDS,
    ENDPOINT_BUCKETS,
    MAX_SAMPLES,
    BundleProcess,
    ContinueEgressError,
    ContinueEgressResult,
    EndpointAggregate,
    _capture_nettop_csv,
    _classify_connection,
    discover_vscode_bundle_processes,
)

NETTOP_REQUIRED_HEADERS = ("time", "interface", "state", "bytes_in", "bytes_out")
_SAMPLE_ROW = re.compile(r"^[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?$")
_PROCESS_ROW = re.compile(r"^.+\.([0-9]+)$")
_CONNECTION_ROW = re.compile(r"^(?:tcp|udp)[46]\s+(.+?)<->(.+)$")


class NettopRunner(Protocol):
    def __call__(
        self,
        command: tuple[str, ...],
        *,
        window_seconds: float,
        max_output_bytes: int,
    ) -> str: ...


def _validate_samples(samples: int) -> None:
    if isinstance(samples, bool) or not isinstance(samples, int) or not 1 <= samples <= MAX_SAMPLES:
        raise ValueError(f"samples must be between 1 and {MAX_SAMPLES}")


def build_macos_nettop_command(
    processes: Sequence[BundleProcess], *, samples: int
) -> tuple[str, ...]:
    """Build an exact-sample CSV command with only required metadata columns."""

    _validate_samples(samples)
    unique = {process.pid: process for process in processes}
    if not unique or len(unique) != len(processes):
        raise ValueError("Visual Studio Code process selection was invalid")
    command = [
        "/usr/bin/nettop",
        "-J",
        "interface,state,bytes_in,bytes_out",
        "-n",
        "-x",
        "-d",
        "-L",
        str(samples),
        "-s",
        str(DEFAULT_SAMPLE_INTERVAL_SECONDS),
    ]
    for pid in sorted(unique):
        command.extend(("-p", str(pid)))
    return tuple(command)


def _byte_delta(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError:
        raise ContinueEgressError("nettop CSV contained invalid byte metadata") from None
    if parsed < 0:
        raise ContinueEgressError("nettop CSV contained invalid byte metadata")
    return parsed


def _header_indexes(header: list[str]) -> tuple[int, int, int, int, int, int]:
    nonempty = [name for name in header if name]
    if (
        len(header) < 6
        or header[0] != "time"
        or header[1] != ""
        or any(header.count(name) != 1 for name in NETTOP_REQUIRED_HEADERS)
        or len(nonempty) != len(set(nonempty))
    ):
        raise ContinueEgressError("nettop CSV headers were invalid")
    return (
        header.index("time"),
        1,
        header.index("interface"),
        header.index("state"),
        header.index("bytes_in"),
        header.index("bytes_out"),
    )


def parse_macos_nettop_csv(
    raw_csv: str,
    *,
    processes: Sequence[BundleProcess],
    max_csv_bytes: int = DEFAULT_MAX_CSV_BYTES,
) -> tuple[int, dict[str, EndpointAggregate]]:
    """Reduce current macOS CSV rows to fixed buckets without retaining raw rows."""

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
    time_index, descriptor_index, interface_index, _state_index, in_index, out_index = (
        _header_indexes(header)
    )

    mutable = {bucket: [0, 0, 0] for bucket in ENDPOINT_BUCKETS}
    sample_count = 0
    previous_timestamp: str | None = None
    current_pid: int | None = None
    try:
        for row in rows:
            if not row or all(not value for value in row):
                continue
            if len(row) != len(header):
                raise ContinueEgressError("nettop CSV rows were malformed")
            timestamp = row[time_index].strip()
            if _SAMPLE_ROW.fullmatch(timestamp) is None:
                raise ContinueEgressError("nettop CSV rows were malformed")
            if timestamp != previous_timestamp:
                sample_count += 1
                current_pid = None
                previous_timestamp = timestamp

            descriptor = row[descriptor_index].strip()
            process_match = _PROCESS_ROW.fullmatch(descriptor)
            if process_match is not None:
                pid = int(process_match.group(1))
                if pid not in known_pids:
                    raise ContinueEgressError("nettop CSV process metadata was invalid")
                current_pid = pid
                continue

            bytes_in = _byte_delta(row[in_index])
            bytes_out = _byte_delta(row[out_index])
            if current_pid is None:
                raise ContinueEgressError("nettop CSV rows were malformed")
            if bytes_in == 0 and bytes_out == 0:
                continue

            if _CONNECTION_ROW.fullmatch(descriptor) is not None:
                bucket = _classify_connection(descriptor, row[interface_index])
            elif not descriptor:
                bucket = "unknown_interface"
            else:
                raise ContinueEgressError("nettop CSV rows were malformed")
            mutable[bucket][0] += bytes_in
            mutable[bucket][1] += bytes_out
            mutable[bucket][2] += 1
    except (csv.Error, UnicodeError):
        raise ContinueEgressError("nettop CSV rows were malformed") from None

    if sample_count == 0:
        raise ContinueEgressError("nettop CSV contained no observation samples")
    buckets = {
        bucket: EndpointAggregate(bytes_in=values[0], bytes_out=values[1], positive_rows=values[2])
        for bucket, values in mutable.items()
    }
    return sample_count, buckets


def _normalized_processes(processes: Sequence[BundleProcess]) -> tuple[BundleProcess, ...]:
    normalized = tuple(sorted(processes))
    if not normalized or len({process.pid for process in normalized}) != len(normalized):
        raise ContinueEgressError("Visual Studio Code process discovery was invalid")
    return normalized


def _verdict(
    *,
    stable: bool,
    requested: int,
    observed: int,
    buckets: dict[str, EndpointAggregate],
) -> str:
    if not stable:
        return "fail_pid_instability"
    if buckets["non_loopback"].total_bytes > 0 or buckets["unknown_interface"].total_bytes > 0:
        return "fail_observed_egress"
    if observed < requested:
        return "inconclusive_sample_shortfall"
    if buckets["exact_relay"].total_bytes <= 0:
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
    """Observe one exact-sample window and retain only an allowlisted summary."""

    _validate_samples(samples)
    try:
        start_processes = _normalized_processes(discoverer())
        command = build_macos_nettop_command(start_processes, samples=samples)
        raw_csv = nettop_runner(
            command,
            window_seconds=float(samples * DEFAULT_SAMPLE_INTERVAL_SECONDS + 5),
            max_output_bytes=max_csv_bytes,
        )
    except ContinueEgressError:
        raise
    except Exception:
        raise ContinueEgressError("Continue egress observation failed") from None

    try:
        observed, buckets = parse_macos_nettop_csv(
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
    roles = dict(sorted(Counter(process.role for process in start_processes).items()))
    recorded_at = (
        clock()
        if clock is not None
        else datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    return ContinueEgressResult(
        recorded_at=recorded_at,
        samples_requested=samples,
        samples_observed=observed,
        process_count=len(start_processes),
        process_roles=roles,
        pid_set_stable=stable,
        endpoint_buckets=buckets,
        verdict=_verdict(
            stable=stable,
            requested=samples,
            observed=observed,
            buckets=buckets,
        ),
    )
