from __future__ import annotations

from local_llm_ops.continue_egress import BundleProcess, EndpointAggregate
from local_llm_ops.continue_egress_macos import (
    build_macos_nettop_command,
    discover_vscode_continue_extension_hosts,
    observe_continue_egress,
    parse_macos_nettop_csv,
)


def current_csv(*rows: str) -> str:
    return "\n".join(("time,,interface,state,bytes_in,bytes_out,", *rows, ""))


def repeated_header_csv(*samples: tuple[str, ...]) -> str:
    header = "time,,interface,state,bytes_in,bytes_out,"
    rows: list[str] = []
    for sample in samples:
        rows.extend((header, *sample))
    return "\n".join((*rows, ""))


def test_command_is_exact_sample_and_metadata_minimized() -> None:
    processes = (
        BundleProcess(pid=320, role="extension_host"),
        BundleProcess(pid=120, role="vscode_main"),
    )

    assert build_macos_nettop_command(processes, samples=3) == (
        "/usr/bin/nettop",
        "-J",
        "interface,state,bytes_in,bytes_out",
        "-n",
        "-x",
        "-d",
        "-L",
        "3",
        "-s",
        "1",
        "-p",
        "120",
        "-p",
        "320",
    )


def test_continue_discovery_selects_only_extension_host_with_loaded_code(tmp_path) -> None:
    processes = (
        BundleProcess(pid=120, role="extension_host"),
        BundleProcess(pid=220, role="extension_host"),
        BundleProcess(pid=320, role="renderer"),
    )
    calls: list[tuple[str, ...]] = []

    class Completed:
        returncode = 0

        def __init__(self, stdout: str) -> None:
            self.stdout = stdout

    def runner(command: tuple[str, ...], **_kwargs: object) -> Completed:
        calls.append(command)
        extension = (
            tmp_path / ".vscode/extensions/Continue.continue-1.2.22/out/extension.js"
            if command[2] == "120"
            else tmp_path / ".vscode/extensions/example.other-1.0.0/out/extension.js"
        )
        return Completed(f"p{command[2]}\nn{extension}\n")

    assert discover_vscode_continue_extension_hosts(
        bundle_discoverer=lambda: processes,
        cwd_runner=runner,
    ) == (BundleProcess(pid=120, role="extension_host"),)
    assert [command[2] for command in calls] == ["120", "220"]

def test_parser_reduces_current_macos_rows_without_retaining_endpoints() -> None:
    processes = (BundleProcess(pid=120, role="vscode_main"),)
    raw_csv = repeated_header_csv(
        (
            "12:00:00.000,Electron.120,,,0,0,",
            "12:00:00.001,tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,40,60,",
            "12:00:00.002,,lo0,Established,0,0,",
        ),
        (
            "12:00:01.000,Electron.120,,,0,0,",
            "12:00:01.001,tcp6 [::1]:50121<->[::1]:9000,lo0,Established,5,7,",
        ),
    )

    samples, buckets = parse_macos_nettop_csv(raw_csv, processes=processes)

    assert samples == 2
    assert buckets == {
        "exact_relay": EndpointAggregate(bytes_in=40, bytes_out=60, positive_rows=1),
        "other_loopback": EndpointAggregate(bytes_in=5, bytes_out=7, positive_rows=1),
        "non_loopback": EndpointAggregate(),
        "unknown_interface": EndpointAggregate(),
    }


def test_parser_accepts_repeated_headers_and_dotted_endpoints_from_macos() -> None:
    processes = (BundleProcess(pid=120, role="vscode_main"),)
    raw_csv = repeated_header_csv(
        (
            "12:00:00.000,Electron.120,,,0,0,",
            "12:00:00.000,tcp4 127.0.0.1.50120<->127.0.0.1.11435,lo0,Established,40,60,",
        ),
        (
            "12:00:01.000,Electron.120,,,0,0,",
            "12:00:01.000,tcp4 127.0.0.1.50120<->127.0.0.1.11435,lo0,Established,5,7,",
        ),
    )

    samples, buckets = parse_macos_nettop_csv(raw_csv, processes=processes)

    assert samples == 2
    assert buckets["exact_relay"] == EndpointAggregate(
        bytes_in=45,
        bytes_out=67,
        positive_rows=2,
    )


def test_empty_positive_descriptor_fails_closed_as_unknown() -> None:
    processes = (BundleProcess(pid=120, role="vscode_main"),)
    raw_csv = current_csv(
        "12:00:00.000,Electron.120,,,0,0,",
        "12:00:00.000,,en0,Established,1,2,",
    )

    _samples, buckets = parse_macos_nettop_csv(raw_csv, processes=processes)

    assert buckets["unknown_interface"] == EndpointAggregate(
        bytes_in=1,
        bytes_out=2,
        positive_rows=1,
    )


def test_observer_requires_stable_processes_and_positive_relay_only() -> None:
    processes = (
        BundleProcess(pid=120, role="vscode_main"),
        BundleProcess(pid=320, role="extension_host"),
    )
    discoveries = iter((processes, processes))
    raw_csv = repeated_header_csv(
        (
            "12:00:00.000,Electron.120,,,0,0,",
            "12:00:00.001,tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,10,20,",
        ),
        (
            "12:00:01.000,Electron.120,,,0,0,",
            "12:00:01.001,tcp4 127.0.0.1:50120<->127.0.0.1:11435,lo0,Established,5,7,",
        ),
    )
    commands: list[tuple[str, ...]] = []

    def runner(command: tuple[str, ...], *, window_seconds: float, max_output_bytes: int) -> str:
        commands.append(command)
        assert window_seconds == 7.0
        assert max_output_bytes >= len(raw_csv)
        return raw_csv

    result = observe_continue_egress(
        samples=2,
        discoverer=lambda: next(discoveries),
        nettop_runner=runner,
        clock=lambda: "2026-07-18T12:00:00Z",
    )

    assert commands == [build_macos_nettop_command(processes, samples=2)]
    assert result.verdict == "pass_bounded_observation"
    assert result.samples_observed == 2
    assert result.endpoint_buckets["exact_relay"].total_bytes == 42
