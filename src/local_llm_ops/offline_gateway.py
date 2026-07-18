"""Fixed-destination TCP relay for host loopback access in isolated mode."""

from __future__ import annotations

import asyncio
import http.client
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class RelayRoute:
    """One immutable listener-to-service route."""

    name: str
    listen_port: int
    upstream_host: str
    upstream_port: int
    health_path: str
    required_field: str
    required_type: type[object]


# These routes are intentionally source-fixed. Do not make upstreams configurable from
# environment variables or command-line arguments: the gateway is only a narrow host-ingress
# adapter for the two local application services.
ROUTES = (
    RelayRoute("open-webui", 8080, "open-webui", 8080, "/health", "status", bool),
    RelayRoute("ollama", 11434, "ollama", 11434, "/api/version", "version", str),
)

MAX_HEALTH_BODY_BYTES = 16 * 1024
HttpConnectionFactory = Callable[[str, int, float], http.client.HTTPConnection]


def command_mode(arguments: Sequence[str]) -> Literal["serve", "check"]:
    """Accept only the fixed serve mode or a local-listener health check."""

    normalized = tuple(arguments)
    if not normalized:
        return "serve"
    if normalized == ("--check",):
        return "check"
    raise ValueError("unsupported gateway arguments")


def upstreams_healthy(
    *,
    connection_factory: HttpConnectionFactory = http.client.HTTPConnection,
    timeout: float = 1.0,
    max_body_bytes: int = MAX_HEALTH_BODY_BYTES,
) -> bool:
    """Validate fixed upstream HTTP status and JSON shape through both relay listeners."""

    for route in ROUTES:
        connection: http.client.HTTPConnection | None = None
        try:
            connection = connection_factory("127.0.0.1", route.listen_port, timeout)
            connection.request(
                "GET",
                route.health_path,
                headers={"Accept": "application/json", "Connection": "close"},
            )
            response = connection.getresponse()
            if response.status != 200:
                return False
            body = response.read(max_body_bytes + 1)
            if len(body) > max_body_bytes:
                return False
            payload = json.loads(body)
            if not isinstance(payload, dict):
                return False
            value = payload.get(route.required_field)
            if type(value) is not route.required_type:
                return False
            if route.required_type is bool and value is not True:
                return False
            if route.required_type is str and not (0 < len(value.strip()) <= 128):
                return False
        except (OSError, UnicodeError, ValueError, http.client.HTTPException):
            return False
        finally:
            if connection is not None:
                connection.close()
    return True


async def _copy_stream(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
) -> None:
    try:
        while chunk := await reader.read(64 * 1024):
            writer.write(chunk)
            await writer.drain()
        if writer.can_write_eof():
            writer.write_eof()
            await writer.drain()
    except (BrokenPipeError, ConnectionError, OSError):
        return


async def _relay_connection(
    client_reader: asyncio.StreamReader,
    client_writer: asyncio.StreamWriter,
    route: RelayRoute,
) -> None:
    upstream_writer: asyncio.StreamWriter | None = None
    try:
        upstream_reader, upstream_writer = await asyncio.open_connection(
            route.upstream_host,
            route.upstream_port,
        )
        await asyncio.gather(
            _copy_stream(client_reader, upstream_writer),
            _copy_stream(upstream_reader, client_writer),
        )
    except (ConnectionError, OSError):
        return
    finally:
        if upstream_writer is not None:
            upstream_writer.close()
            await upstream_writer.wait_closed()
        client_writer.close()
        await client_writer.wait_closed()


def _handler_for(
    route: RelayRoute,
) -> Callable[[asyncio.StreamReader, asyncio.StreamWriter], object]:
    async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await _relay_connection(reader, writer, route)

    return handler


async def serve_forever() -> None:
    """Serve every fixed route until the container stops."""

    servers: list[asyncio.Server] = []
    try:
        for route in ROUTES:
            server = await asyncio.start_server(
                _handler_for(route),
                # The container listener is published to host loopback only by Compose.
                host="0.0.0.0",
                port=route.listen_port,
            )
            servers.append(server)
        await asyncio.gather(*(server.serve_forever() for server in servers))
    finally:
        for server in servers:
            server.close()
        await asyncio.gather(*(server.wait_closed() for server in servers))


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the relay without exposing any dynamic destination controls."""

    try:
        mode = command_mode(sys.argv[1:] if arguments is None else arguments)
    except ValueError:
        return 2
    if mode == "check":
        return 0 if upstreams_healthy() else 1
    try:
        asyncio.run(serve_forever())
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
