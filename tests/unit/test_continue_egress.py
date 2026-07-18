from __future__ import annotations

import json
import stat
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from local_llm_ops.continue_egress import (
    EXACT_RELAY_ENDPOINT,
    NETTOP_REQUIRED_HEADERS,
    BundleProcess,
    ContinueEgressError,
    ContinueEgressResult,
    EndpointAggregate,
    build_nettop_command,
    continue_egress_artifact_path,
    discover_vscode_bundle_processes,
    observe_continue_egress,
    parse_nettop_csv,
    write_continue_egress_artifact,
)


def csv_fixture(*rows: str) -> str:
    header = ",".join((*NETTOP_REQUIRED_HEADERS, "rx_dupe"))
    return "\n".join((header, *rows, ""))


def test_nettop_command_uses_exact_metadata_flags_and_repeated_pid_filters() -> None:
    processes = (
        BundleProcess(pid=320, role="extension_host"),
        BundleProcess(pid=120, role="vscode_main"),
        BundleProcess(pid=220, role="renderer"),
    )

    command = build_nettop_command(processes)

    assert command == (
        "/usr/bin/nettop",
        "-n",
        "-x",
        "-d",
        "-L",
        "0",
        "-s",
        "1",
        "-p",
        "120",
        "-p",
        "220",
        "-p",
        "320",
    )


def test_bundle_discovery_accepts_only_exact_vscode_bundle_executables() -> None:
    bundle = "/Applications/Visual Studio Code.app/Contents"
    frameworks = f"{bundle}/Frameworks"
    private_marker = "/Users/example/private-project-marker"
    output = "\n".join(
        (
            f"120 1 {bundle}/MacOS/Electron",
            f"220 120 {frameworks}/Code Helper (Renderer).app/Contents/MacOS/"
            "Code Helper (Renderer)",
            f"320 120 {frameworks}/Code Helper (Plugin).app/Contents/MacOS/Code Helper (Plugin)",
            f"420 120 {frameworks}/Code Helper (GPU).app/Contents/MacOS/Code Helper (GPU)",
            f"520 120 {frameworks}/Code Helper.app/Contents/MacOS/Code Helper",
            f"620 1 /Applications/Cursor.app/Contents/MacOS/Cursor {private_marker}",
            "720 1 /Applications/Visual Studio Code - Insiders.app/Contents/MacOS/Electron",
        )
    )

    def runner(arguments: tuple[str, ...], **options: object) -> subprocess.CompletedProcess[str]:
        assert arguments == ("/bin/ps", "-axo", "pid=,ppid=,comm=")
        assert options["capture_output"] is True
        assert options["text"] is True
        assert options["check"] is False
        assert options["timeout"] == 5.0
        assert options["env"] == {
            "LANG": "C",
            "LC_ALL": "C",
            "PATH": "/usr/bin:/bin",
        }
        return subprocess.CompletedProcess(arguments, 0, stdout=output, stderr="")

    processes = discover_vscode_bundle_processes(runner=runner)

    assert processes == (
        BundleProcess(pid=120, role="vscode_main"),
        BundleProcess(pid=220, role="renderer"),
        BundleProcess(pid=320, role="extension_host"),
        BundleProcess(pid=420, role="gpu"),
        BundleProcess(pid=520, role="helper"),
    )
    assert private_marker not in repr(processes)


def test_bundle_discovery_errors_are_sanitized() -> None:
    private_marker = "private-process-path-marker-7291"

    def runner(*_arguments: object, **_options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess((), 1, stdout="", stderr=private_marker)

    with pytest.raises(ContinueEgressError, match="process discovery") as error:
        discover_vscode_bundle_processes(runner=runner)

    assert private_marker not in str(error.value)


def test_parser_aggregates_positive_bytes_into_sanitized_endpoint_buckets() -> None:
    processes = (
        BundleProcess(pid=120, role="vscode_main"),
        BundleProcess(pid=320, role="extension_host"),
    )
    raw_csv = csv_fixture(
        "12:00:00.000,,,,,",
        "Electron.120,,,0,0,0",
        "tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,40,60,0",
        "tcp6 [::1]:50121<->[::1]:9000,lo0,Established,5,7,0",
        "Code Helper (Plugin).320,,,0,0,0",
        "tcp4 192.168.1.10:50122<->93.184.216.34:443,en0,Established,11,13,0",
        "tcp4 localhost:50123<->localhost:7777,,Established,17,19,0",
        "12:00:01.000,,,,,",
        "Code Helper (Plugin).320,,,0,0,0",
        "tcp4 127.0.0.1:50124<->127.0.0.1:11435,lo0,Established,20,30,0",
        "tcp4 127.0.0.1:50125<->127.0.0.1:9001,lo0,Established,0,0,0",
    )

    parsed = parse_nettop_csv(raw_csv, processes=processes)

    assert parsed.samples_observed == 2
    assert parsed.buckets == {
        "exact_relay": EndpointAggregate(bytes_in=60, bytes_out=90, positive_rows=2),
        "other_loopback": EndpointAggregate(bytes_in=5, bytes_out=7, positive_rows=1),
        "non_loopback": EndpointAggregate(bytes_in=11, bytes_out=13, positive_rows=1),
        "unknown_interface": EndpointAggregate(bytes_in=17, bytes_out=19, positive_rows=1),
    }


@pytest.mark.parametrize(
    "connection,bucket",
    (
        (
            "tcp4 127.0.0.1:11435<->127.0.0.1:50120,lo0,Established,1,2,0",
            "exact_relay",
        ),
        (
            "tcp6 [::ffff:127.0.0.1]:11435<->[::1]:50120,lo0,Established,1,2,0",
            "exact_relay",
        ),
        (
            "tcp6 ::ffff:127.0.0.1.11435<->::1.50120,lo0,Established,1,2,0",
            "exact_relay",
        ),
        ("udp6 [::1]:5353<->[::1]:5353,lo0,Connected,1,2,0", "other_loopback"),
        ("udp6 ::1.5353<->::1.5353,lo0,Connected,1,2,0", "other_loopback"),
        (
            "tcp6 [2001:db8::10]:50120<->[2001:db8::20]:443,en0,Established,1,2,0",
            "non_loopback",
        ),
    ),
)
def test_parser_handles_numeric_ipv4_and_ipv6_endpoints(connection: str, bucket: str) -> None:
    processes = (BundleProcess(pid=120, role="vscode_main"),)
    raw_csv = csv_fixture("12:00:00.000,,,,,", "Electron.120,,,0,0,0", connection)

    parsed = parse_nettop_csv(raw_csv, processes=processes)

    assert parsed.buckets[bucket] == EndpointAggregate(bytes_in=1, bytes_out=2, positive_rows=1)


@pytest.mark.parametrize(
    "raw_csv",
    (
        "",
        "time,interface,state,bytes_in\n",
        "time,interface,state,bytes_in,bytes_out\nnot-a-valid-row\n",
        (
            "time,interface,state,bytes_in,bytes_out\n12:00:00,,,,\nElectron.120,,,0,0\n"
            "tcp4 127.0.0.1:1<->127.0.0.1:2,lo0,Established,-1,2\n"
        ),
        (
            "time,interface,state,bytes_in,bytes_out\n12:00:00,,,,\nElectron.120,,,0,0\n"
            "tcp4 127.0.0.1:1<->127.0.0.1:2,lo0,Established,private,2\n"
        ),
        "time,interface,state,bytes_out,bytes_in\n",
    ),
)
def test_parser_rejects_empty_or_malformed_input_without_echoing_it(raw_csv: str) -> None:
    private_marker = "private-csv-content-marker-204"
    candidate = raw_csv.replace("private", private_marker)

    with pytest.raises(ContinueEgressError) as error:
        parse_nettop_csv(candidate, processes=(BundleProcess(pid=120, role="vscode_main"),))

    assert private_marker not in str(error.value)
    if candidate:
        assert candidate not in str(error.value)


def test_parser_rejects_oversized_input_without_echoing_it() -> None:
    private_marker = "private-oversized-csv-marker-510"
    raw_csv = private_marker + ("x" * 256)

    with pytest.raises(ContinueEgressError, match="safety limit") as error:
        parse_nettop_csv(
            raw_csv,
            processes=(BundleProcess(pid=120, role="vscode_main"),),
            max_csv_bytes=64,
        )

    assert private_marker not in str(error.value)


def test_observation_passes_only_with_stable_pids_positive_relay_and_no_egress() -> None:
    processes = (
        BundleProcess(pid=120, role="vscode_main"),
        BundleProcess(pid=320, role="extension_host"),
    )
    discoveries = iter((processes, processes))
    raw_csv = csv_fixture(
        "12:00:00.000,,,,,",
        "Electron.120,,,0,0,0",
        "tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,40,60,0",
        "12:00:01.000,,,,,",
        "Code Helper (Plugin).320,,,0,0,0",
        "tcp6 [::1]:50121<->[::1]:9000,lo0,Established,5,7,0",
    )
    observed_commands: list[tuple[str, ...]] = []

    def nettop_runner(
        command: tuple[str, ...], *, window_seconds: float, max_output_bytes: int
    ) -> str:
        observed_commands.append(command)
        assert window_seconds == 2.0
        assert max_output_bytes > len(raw_csv)
        return raw_csv

    result = observe_continue_egress(
        samples=2,
        discoverer=lambda: next(discoveries),
        nettop_runner=nettop_runner,
        clock=lambda: "2026-07-18T12:00:00Z",
    )

    assert observed_commands == [build_nettop_command(processes)]
    assert result.verdict == "pass_bounded_observation"
    assert result.pid_set_stable is True
    assert result.passed is True
    assert result.samples_requested == 2
    assert result.samples_observed == 2
    assert result.process_count == 2
    assert result.process_roles == {"extension_host": 1, "vscode_main": 1}
    assert result.endpoint_buckets["exact_relay"].total_bytes == 100


@pytest.mark.parametrize(
    "second_processes,connection,verdict",
    (
        (
            (BundleProcess(pid=121, role="vscode_main"),),
            "tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,1,2,0",
            "fail_pid_instability",
        ),
        (
            (BundleProcess(pid=120, role="vscode_main"),),
            "tcp4 192.168.1.10:50122<->93.184.216.34:443,en0,Established,1,2,0",
            "fail_observed_egress",
        ),
        (
            (BundleProcess(pid=120, role="vscode_main"),),
            "tcp4 127.0.0.1:50120<->127.0.0.1:9000,lo0,Established,1,2,0",
            "inconclusive_no_relay_traffic",
        ),
    ),
)
def test_observation_requires_pid_stability_and_exact_relay_traffic(
    second_processes: tuple[BundleProcess, ...], connection: str, verdict: str
) -> None:
    first_processes = (BundleProcess(pid=120, role="vscode_main"),)
    discoveries = iter((first_processes, second_processes))
    raw_csv = csv_fixture(
        "12:00:00.000,,,,,",
        "Electron.120,,,0,0,0",
        connection,
    )

    result = observe_continue_egress(
        samples=1,
        discoverer=lambda: next(discoveries),
        nettop_runner=lambda *_args, **_kwargs: raw_csv,
        clock=lambda: "2026-07-18T12:00:00Z",
    )

    assert result.verdict == verdict
    assert result.passed is False


def test_observation_failures_never_expose_raw_csv_paths_or_environment() -> None:
    private_marker = "private-row-path-env-marker-991"
    processes = (BundleProcess(pid=120, role="vscode_main"),)

    def nettop_runner(*_arguments: object, **_options: object) -> str:
        raise OSError(private_marker)

    with pytest.raises(ContinueEgressError, match="observation failed") as error:
        observe_continue_egress(
            samples=1,
            discoverer=lambda: processes,
            nettop_runner=nettop_runner,
        )

    assert private_marker not in str(error.value)


def example_result() -> ContinueEgressResult:
    return ContinueEgressResult(
        recorded_at="2026-07-18T12:00:00Z",
        samples_requested=2,
        samples_observed=2,
        process_count=2,
        process_roles={"extension_host": 1, "vscode_main": 1},
        pid_set_stable=True,
        endpoint_buckets={
            "exact_relay": EndpointAggregate(bytes_in=40, bytes_out=60, positive_rows=1),
            "other_loopback": EndpointAggregate(bytes_in=5, bytes_out=7, positive_rows=1),
            "non_loopback": EndpointAggregate(bytes_in=0, bytes_out=0, positive_rows=0),
            "unknown_interface": EndpointAggregate(bytes_in=0, bytes_out=0, positive_rows=0),
        },
        verdict="pass_bounded_observation",
    )


def test_artifact_payload_is_an_exact_allowlist() -> None:
    payload = example_result().artifact_payload()

    assert payload == {
        "schema_version": 1,
        "observation_kind": "continue_host_egress_bounded",
        "recorded_at": "2026-07-18T12:00:00Z",
        "scope": {
            "application": "Visual Studio Code",
            "relay_endpoint": EXACT_RELAY_ENDPOINT,
            "sample_interval_seconds": 1,
            "samples_requested": 2,
            "samples_observed": 2,
            "process_count": 2,
            "process_roles": {"extension_host": 1, "vscode_main": 1},
            "pid_set_stable": True,
        },
        "endpoint_buckets": {
            "exact_relay": {"bytes_in": 40, "bytes_out": 60, "positive_rows": 1},
            "other_loopback": {"bytes_in": 5, "bytes_out": 7, "positive_rows": 1},
            "non_loopback": {"bytes_in": 0, "bytes_out": 0, "positive_rows": 0},
            "unknown_interface": {"bytes_in": 0, "bytes_out": 0, "positive_rows": 0},
        },
        "verdict": "pass_bounded_observation",
    }
    serialized = json.dumps(payload, sort_keys=True)
    for forbidden in (
        '"pids"',
        "process_identifier",
        "csv",
        "process_path",
        "prompt",
        "response",
        "cookie",
        "header",
        "environment",
        "/Applications/",
    ):
        assert forbidden not in serialized.lower()


def test_result_rejects_non_allowlisted_artifact_metadata() -> None:
    private_marker = "private-process-role-marker-319"

    with pytest.raises(ValueError, match="summary metadata") as error:
        replace(example_result(), process_roles={private_marker: 1})

    assert private_marker not in str(error.value)


def test_artifact_payload_revalidates_mutable_summary_inputs() -> None:
    private_marker = "private-mutated-role-marker-884"
    result = example_result()
    result.process_roles[private_marker] = 1

    with pytest.raises(ValueError, match="summary metadata") as error:
        result.artifact_payload()

    assert private_marker not in str(error.value)


def test_artifact_writer_is_private_atomic_and_contains_only_summary(tmp_path: Path) -> None:
    destination = tmp_path / "artifacts" / "continue-egress.json"

    written = write_continue_egress_artifact(destination, example_result())

    assert written == destination
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert (
        json.loads(destination.read_text(encoding="utf-8")) == example_result().artifact_payload()
    )
    assert list(destination.parent.glob("*.tmp")) == []


def test_artifact_path_rejects_outside_destinations_and_symlinks(tmp_path: Path) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    protected = tmp_path / ".env"
    protected.write_text("protected-marker\n", encoding="utf-8")
    destination = artifacts / "continue-egress.json"
    destination.symlink_to(protected)

    with pytest.raises(ValueError, match="artifacts directory"):
        continue_egress_artifact_path(tmp_path, tmp_path / "outside.json")
    with pytest.raises(ValueError, match="symbolic link"):
        continue_egress_artifact_path(tmp_path, destination)
    with pytest.raises(ContinueEgressError, match="symbolic link"):
        write_continue_egress_artifact(destination, example_result())

    assert protected.read_text(encoding="utf-8") == "protected-marker\n"


def test_artifact_path_rejects_symlinked_parent(tmp_path: Path) -> None:
    real_parent = tmp_path / "real-artifacts"
    real_parent.mkdir()
    artifacts = tmp_path / "artifacts"
    artifacts.symlink_to(real_parent, target_is_directory=True)

    with pytest.raises(ValueError, match="symbolic link"):
        continue_egress_artifact_path(tmp_path, artifacts / "continue-egress.json")
