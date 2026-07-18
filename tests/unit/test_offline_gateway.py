from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from local_llm_ops import offline_gateway


@dataclass
class FakeResponse:
    status: int
    body: bytes

    def read(self, amount: int) -> bytes:
        return self.body[:amount]


class FakeConnection:
    def __init__(
        self,
        host: str,
        port: int,
        timeout: float,
        *,
        response: FakeResponse,
        attempts: list[tuple[object, ...]],
    ) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.response = response
        self.attempts = attempts

    def request(self, method: str, path: str, *, headers: dict[str, str]) -> None:
        self.attempts.append((self.host, self.port, self.timeout, method, path, headers))

    def getresponse(self) -> FakeResponse:
        return self.response

    def close(self) -> None:
        self.attempts.append(("closed", self.port))


def connection_factory(
    responses: dict[int, FakeResponse],
    attempts: list[tuple[object, ...]],
) -> object:
    def factory(host: str, port: int, timeout: float) -> FakeConnection:
        return FakeConnection(
            host,
            port,
            timeout,
            response=responses[port],
            attempts=attempts,
        )

    return factory


def response(status: int, payload: object) -> FakeResponse:
    return FakeResponse(status, json.dumps(payload).encode("utf-8"))


def test_routes_are_source_fixed_to_local_application_services() -> None:
    assert [
        (
            route.name,
            route.listen_port,
            route.upstream_host,
            route.upstream_port,
            route.health_path,
            route.required_field,
            route.required_type,
        )
        for route in offline_gateway.ROUTES
    ] == [
        ("open-webui", 8080, "open-webui", 8080, "/health", "status", bool),
        ("ollama", 11434, "ollama", 11434, "/api/version", "version", str),
    ]
    assert offline_gateway.command_mode(()) == "serve"
    assert offline_gateway.command_mode(("--check",)) == "check"
    with pytest.raises(ValueError, match="unsupported gateway arguments"):
        offline_gateway.command_mode(("--upstream", "example.com:443"))


def test_upstream_check_uses_fixed_relay_http_paths_and_shapes(capsys: object) -> None:
    attempts: list[tuple[object, ...]] = []
    responses = {
        8080: response(200, {"status": True}),
        11434: response(200, {"version": "private-version-marker"}),
    }

    assert offline_gateway.upstreams_healthy(
        connection_factory=connection_factory(responses, attempts),
        timeout=0.25,
    )
    assert attempts == [
        (
            "127.0.0.1",
            8080,
            0.25,
            "GET",
            "/health",
            {"Accept": "application/json", "Connection": "close"},
        ),
        ("closed", 8080),
        (
            "127.0.0.1",
            11434,
            0.25,
            "GET",
            "/api/version",
            {"Accept": "application/json", "Connection": "close"},
        ),
        ("closed", 11434),
    ]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


@pytest.mark.parametrize(
    "responses",
    [
        {8080: response(503, {"status": True}), 11434: response(200, {"version": "ok"})},
        {8080: response(200, {"status": "true"}), 11434: response(200, {"version": "ok"})},
        {8080: response(200, {"status": False}), 11434: response(200, {"version": "ok"})},
        {8080: response(200, {"status": True}), 11434: response(200, {"version": 1})},
        {8080: response(200, {"status": True}), 11434: response(200, {"version": ""})},
        {8080: response(200, {"status": True}), 11434: response(200, {"version": "   "})},
        {8080: response(200, {"status": True}), 11434: response(200, {"version": "v" * 129})},
        {
            8080: FakeResponse(200, b"{" + (b"private-body-marker" * 2048)),
            11434: response(200, {"version": "ok"}),
        },
    ],
)
def test_upstream_check_fails_closed_without_printing_bodies(
    responses: dict[int, FakeResponse],
    capsys: object,
) -> None:
    attempts: list[tuple[object, ...]] = []

    assert not offline_gateway.upstreams_healthy(
        connection_factory=connection_factory(responses, attempts),
        timeout=0.25,
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    assert "private-body-marker" not in captured.out
    assert "private-body-marker" not in captured.err
