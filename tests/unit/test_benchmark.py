from __future__ import annotations

import io
import json
import stat
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request

import pytest

from local_llm_ops.benchmark import (
    PUBLIC_SYNTHETIC_WORKLOAD,
    BenchmarkError,
    BenchmarkReport,
    BenchmarkSample,
    RefuseRedirectHandler,
    benchmark_artifact_path,
    build_local_opener,
    observe_project_service_memory,
    require_exact_loopback_base_url,
    run_benchmark,
    write_benchmark_artifact,
)

MIB = 1024 * 1024


class Response:
    def __init__(self, payload: object) -> None:
        self.status = 200
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, limit: int) -> bytes:
        return self._body[:limit]


def generate_payload(
    *, total_ns: int, output_tokens: int, eval_ns: int, private_text: str = "discard-me"
) -> dict[str, object]:
    return {
        "model": "qwen3:4b-instruct-2507-q4_K_M",
        "done": True,
        "response": private_text,
        "thinking": f"hidden-{private_text}",
        "context": [9, 8, 7],
        "total_duration": total_ns,
        "load_duration": 10_000_000,
        "prompt_eval_count": 12,
        "prompt_eval_duration": 100_000_000,
        "eval_count": output_tokens,
        "eval_duration": eval_ns,
    }


def tags_payload() -> dict[str, object]:
    return {
        "models": [
            {
                "name": "qwen3:4b-instruct-2507-q4_K_M",
                "digest": "a" * 64,
                "size": 2_500_000_000,
            }
        ]
    }


@pytest.mark.parametrize(
    "url",
    (
        "http://localhost:11435",
        "http://[::1]:11435",
        "https://127.0.0.1:11435",
        "http://127.0.0.2:11435",
        "http://user:secret@127.0.0.1:11435",
        "http://127.0.0.1:11435/unexpected",
        "http://127.0.0.1:11435?target=elsewhere",
    ),
)
def test_benchmark_rejects_every_non_exact_loopback_base_url(url: str) -> None:
    with pytest.raises(ValueError, match="127.0.0.1"):
        require_exact_loopback_base_url(url)


def test_benchmark_accepts_exact_ipv4_loopback_base_url() -> None:
    require_exact_loopback_base_url("http://127.0.0.1:11435")


def test_local_opener_disables_proxies_and_refuses_redirects() -> None:
    opener = build_local_opener()

    proxy_handlers = [handler for handler in opener.handlers if isinstance(handler, ProxyHandler)]
    # urllib omits an explicitly empty ProxyHandler from the final chain. Its
    # absence proves the environment-derived default handler was suppressed.
    assert proxy_handlers == []
    assert any(isinstance(handler, RefuseRedirectHandler) for handler in opener.handlers)
    redirect_handler = next(
        handler for handler in opener.handlers if isinstance(handler, RefuseRedirectHandler)
    )
    assert isinstance(redirect_handler, HTTPRedirectHandler)
    assert (
        redirect_handler.redirect_request(
            Request("http://127.0.0.1:11435/api/generate"),
            None,
            302,
            "redirect",
            {},
            "http://127.0.0.1:11436/api/generate",
        )
        is None
    )


def test_benchmark_uses_one_warmup_fixed_workload_and_three_measured_samples() -> None:
    requests: list[Request] = []
    measured = [
        generate_payload(total_ns=2_000_000_000, output_tokens=20, eval_ns=1_000_000_000),
        generate_payload(total_ns=3_000_000_000, output_tokens=30, eval_ns=1_500_000_000),
        generate_payload(total_ns=4_000_000_000, output_tokens=40, eval_ns=2_000_000_000),
    ]
    responses = iter(
        [
            Response(tags_payload()),
            Response(
                generate_payload(total_ns=1_000_000_000, output_tokens=10, eval_ns=500_000_000)
            ),
            *(Response(payload) for payload in measured),
        ]
    )
    memory_samples = iter((100 * MIB, 125 * MIB, 110 * MIB))

    def opener(request: Request, **_options: object) -> Response:
        requests.append(request)
        return next(responses)

    report = run_benchmark(
        base_url="http://127.0.0.1:11435",
        model="qwen3:4b-instruct-2507-q4_K_M",
        runs=3,
        output_tokens=96,
        context_tokens=8192,
        estimated_active_watts=80,
        timeout=30,
        opener=opener,
        memory_observer=lambda: next(memory_samples),
    )

    generate_requests = [
        request for request in requests if request.full_url.endswith("/api/generate")
    ]
    assert len(generate_requests) == 4
    for request in generate_requests:
        body = json.loads((request.data or b"").decode("utf-8"))
        assert body == {
            "model": "qwen3:4b-instruct-2507-q4_K_M",
            "prompt": PUBLIC_SYNTHETIC_WORKLOAD,
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {
                "temperature": 0,
                "seed": 42,
                "num_ctx": 8192,
                "num_predict": 96,
            },
        }

    assert report.warmup_runs == 1
    assert report.measured_runs == 3
    assert len(report.samples) == 3
    assert report.model_digest == f"sha256:{'a' * 64}"
    assert report.median_latency_ms == 3000.0
    assert report.p95_latency_ms == 4000.0
    assert report.median_output_tokens_per_second == 20.0
    assert report.peak_observed_service_memory_mib == 125.0
    assert report.estimated_watt_hours == 0.2
    assert report.energy_status == "estimated_not_measured"
    assert report.power_measurement_status == "not_run"


@pytest.mark.parametrize(
    "field,value",
    (
        ("total_duration", 0),
        ("total_duration", "200"),
        ("load_duration", -1),
        ("prompt_eval_count", -1),
        ("prompt_eval_count", 0),
        ("prompt_eval_duration", -1),
        ("prompt_eval_duration", 0),
        ("eval_count", 0),
        ("eval_count", 33),
        ("eval_duration", 0),
    ),
)
def test_benchmark_rejects_invalid_usage_metrics_without_exposing_content(
    field: str, value: object
) -> None:
    private_text = "private-body-marker-7291"
    invalid = generate_payload(
        total_ns=2_000_000_000,
        output_tokens=20,
        eval_ns=1_000_000_000,
        private_text=private_text,
    )
    invalid[field] = value
    responses = iter((Response(tags_payload()), Response(invalid)))

    with pytest.raises(BenchmarkError) as error:
        run_benchmark(
            base_url="http://127.0.0.1:11435",
            model="qwen3:4b-instruct-2507-q4_K_M",
            runs=1,
            output_tokens=32,
            context_tokens=4096,
            estimated_active_watts=80,
            timeout=30,
            opener=lambda *_args, **_kwargs: next(responses),
        )

    assert private_text not in str(error.value)
    assert field not in str(error.value)


def test_benchmark_bounds_local_response_and_redacts_oversized_body() -> None:
    private_text = "private-oversized-marker-204"

    class OversizedResponse(Response):
        def read(self, limit: int) -> bytes:
            return (private_text.encode("utf-8") + b"x" * limit)[:limit]

    responses = iter((Response(tags_payload()), OversizedResponse({})))
    with pytest.raises(BenchmarkError, match="safety limit") as error:
        run_benchmark(
            base_url="http://127.0.0.1:11435",
            model="qwen3:4b-instruct-2507-q4_K_M",
            runs=1,
            output_tokens=32,
            context_tokens=4096,
            estimated_active_watts=80,
            timeout=30,
            max_response_bytes=64,
            opener=lambda *_args, **_kwargs: next(responses),
        )
    assert private_text not in str(error.value)


def test_benchmark_redacts_local_http_error_body() -> None:
    private_text = "private-http-error-marker-510"

    def opener(request: Request, **_options: object) -> Response:
        if request.full_url.endswith("/api/tags"):
            return Response(tags_payload())
        raise HTTPError(
            request.full_url,
            500,
            "Local failure",
            hdrs=None,
            fp=io.BytesIO(private_text.encode("utf-8")),
        )

    with pytest.raises(BenchmarkError, match="HTTP 500") as error:
        run_benchmark(
            base_url="http://127.0.0.1:11435",
            model="qwen3:4b-instruct-2507-q4_K_M",
            runs=1,
            output_tokens=32,
            context_tokens=4096,
            estimated_active_watts=80,
            timeout=30,
            opener=opener,
        )
    assert private_text not in str(error.value)


def test_memory_observation_is_limited_to_the_selected_compose_project(
    monkeypatch: object,
) -> None:
    calls: list[tuple[str, ...]] = []
    results = iter(
        (
            subprocess.CompletedProcess(args=(), returncode=0, stdout="project-a\nproject-b\n"),
            subprocess.CompletedProcess(
                args=(), returncode=0, stdout="512MiB / 12GiB\n1GiB / 12GiB\n"
            ),
        )
    )

    def run(arguments: tuple[str, ...], **_options: object) -> object:
        calls.append(arguments)
        return next(results)

    monkeypatch.setattr("local_llm_ops.benchmark.subprocess.run", run)

    observed = observe_project_service_memory(
        project_name="privacy-first-local-llm", docker="/runtime/docker"
    )

    assert observed == 1536 * MIB
    assert calls[0] == (
        "/runtime/docker",
        "ps",
        "--quiet",
        "--filter",
        "label=com.docker.compose.project=privacy-first-local-llm",
    )
    assert calls[1] == (
        "/runtime/docker",
        "stats",
        "--no-stream",
        "--format",
        "{{.MemUsage}}",
        "project-a",
        "project-b",
    )


def test_artifact_is_private_and_omits_generated_content(tmp_path: Path) -> None:
    private_text = "private-artifact-marker-cobalt"
    responses = iter(
        (
            Response(tags_payload()),
            Response(
                generate_payload(
                    total_ns=1_000_000_000,
                    output_tokens=10,
                    eval_ns=500_000_000,
                    private_text=private_text,
                )
            ),
            Response(
                generate_payload(
                    total_ns=2_000_000_000,
                    output_tokens=20,
                    eval_ns=1_000_000_000,
                    private_text=private_text,
                )
            ),
        )
    )
    report = run_benchmark(
        base_url="http://127.0.0.1:11435",
        model="qwen3:4b-instruct-2507-q4_K_M",
        runs=1,
        output_tokens=32,
        context_tokens=4096,
        estimated_active_watts=80,
        timeout=30,
        opener=lambda *_args, **_kwargs: next(responses),
    )
    artifact = tmp_path / "nested" / "performance.json"

    write_benchmark_artifact(report, artifact)

    text = artifact.read_text(encoding="utf-8")
    payload = json.loads(text)
    assert stat.S_IMODE(artifact.stat().st_mode) == 0o600
    assert private_text not in text
    assert payload["energy_estimate"]["status"] == "estimated_not_measured"
    assert payload["power_measurement"]["status"] == "not_run"
    assert payload["workload"]["input_kind"] == "fixed_public_synthetic"
    forbidden = {"prompt", "response", "thinking", "context", "raw_body", "raw_response"}

    def assert_safe(value: object) -> None:
        if isinstance(value, dict):
            assert forbidden.isdisjoint(value)
            for nested in value.values():
                assert_safe(nested)
        elif isinstance(value, list):
            for nested in value:
                assert_safe(nested)

    assert_safe(payload)


@pytest.mark.parametrize(
    "requested",
    (
        Path("performance.json"),
        Path("../performance.json"),
        Path("artifacts/../.env"),
    ),
)
def test_benchmark_artifact_path_rejects_outside_artifacts(tmp_path: Path, requested: Path) -> None:
    with pytest.raises(ValueError, match="artifacts"):
        benchmark_artifact_path(root=tmp_path, requested=requested)


def test_benchmark_artifact_path_rejects_symlinked_destination_and_parent(
    tmp_path: Path,
) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    protected = tmp_path / ".env"
    protected.write_text("protected", encoding="utf-8")
    destination = artifacts / "performance.json"
    destination.symlink_to(protected)

    with pytest.raises(ValueError, match="symbolic link"):
        benchmark_artifact_path(root=tmp_path, requested=Path("artifacts/performance.json"))
    assert protected.read_text(encoding="utf-8") == "protected"

    destination.unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    (artifacts / "linked").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        benchmark_artifact_path(root=tmp_path, requested=Path("artifacts/linked/performance.json"))


def test_writer_refuses_preexisting_destination_symlink(tmp_path: Path) -> None:
    protected = tmp_path / ".env"
    protected.write_text("protected", encoding="utf-8")
    destination = tmp_path / "performance.json"
    destination.symlink_to(protected)
    report = BenchmarkReport(
        recorded_at="2026-07-18T00:00:00Z",
        base_url="http://127.0.0.1:11435",
        model="qwen3:4b-instruct-2507-q4_K_M",
        model_digest=f"sha256:{'a' * 64}",
        context_token_cap=8192,
        output_token_cap=96,
        estimated_active_watts=80,
        samples=(
            BenchmarkSample(
                total_duration_ns=1_000_000_000,
                load_duration_ns=0,
                input_token_count=1,
                input_eval_duration_ns=1,
                output_token_count=1,
                output_eval_duration_ns=1,
            ),
        ),
    )

    with pytest.raises(BenchmarkError, match="symbolic link"):
        write_benchmark_artifact(report, destination)

    assert protected.read_text(encoding="utf-8") == "protected"
    assert destination.is_symlink()
