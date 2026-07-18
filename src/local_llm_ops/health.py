"""Bounded, loopback-only HTTP health checks."""

from __future__ import annotations

import ipaddress
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_MAX_RESPONSE_BYTES = 1_048_576
TRANSIENT_HTTP_CODES = {408, 425, 429}


@dataclass(frozen=True)
class HealthResult:
    """Sanitized service health metadata."""

    name: str
    url: str
    healthy: bool
    code: str


class HealthCheckError(RuntimeError):
    """A sanitized health failure that never includes a response body."""

    def __init__(self, code: str, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.transient = transient


def require_loopback_url(url: str) -> None:
    """Reject URLs that could send host health data outside this machine."""

    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Health URL must be an HTTP(S) loopback URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Health URL must not contain credentials")
    hostname = parsed.hostname.lower()
    if hostname == "localhost":
        return
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError as exc:
        raise ValueError("Health URL host must be loopback") from exc
    if not address.is_loopback:
        raise ValueError("Health URL host must be loopback")


def _http_error(error: HTTPError) -> HealthCheckError:
    transient = error.code in TRANSIENT_HTTP_CODES or error.code >= 500
    return HealthCheckError(
        f"http-{error.code}",
        f"Local service returned HTTP {error.code}",
        transient=transient,
    )


def check_json(
    url: str,
    *,
    timeout: float,
    retries: int = 0,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    opener: Callable[..., Any] | None = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> Any:
    """Fetch JSON from a loopback service with bounded retries and body size."""

    require_loopback_url(url)
    if timeout <= 0:
        raise ValueError("Health timeout must be greater than zero")
    if retries < 0:
        raise ValueError("Health retries must not be negative")
    if max_response_bytes <= 0:
        raise ValueError("Maximum response size must be greater than zero")

    open_request = opener or urlopen
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    for attempt in range(retries + 1):
        failure: HealthCheckError | None = None
        try:
            with open_request(request, timeout=timeout) as response:
                status = getattr(response, "status", 200)
                if status < 200 or status >= 300:
                    transient = status in TRANSIENT_HTTP_CODES or status >= 500
                    raise HealthCheckError(
                        f"http-{status}",
                        f"Local service returned HTTP {status}",
                        transient=transient,
                    )
                payload = response.read(max_response_bytes + 1)
                if len(payload) > max_response_bytes:
                    raise HealthCheckError(
                        "response-too-large", "Local service response exceeded the safety limit"
                    )
                try:
                    return json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise HealthCheckError(
                        "invalid-json", "Local service returned invalid JSON"
                    ) from exc
        except HTTPError as exc:
            failure = _http_error(exc)
        except HealthCheckError as exc:
            failure = exc
        except (URLError, TimeoutError, OSError) as exc:
            failure = HealthCheckError(
                "transport-error", "Unable to reach local service", transient=True
            )
            failure.__cause__ = exc

        if not failure.transient or attempt >= retries:
            raise failure
        sleeper(min(0.25 * (2**attempt), 1.0))

    raise AssertionError("health retry loop exhausted unexpectedly")


def check_services(
    services: dict[str, str], *, timeout: float = 2.0, retries: int = 1
) -> list[HealthResult]:
    """Check named local services and return only sanitized status metadata."""

    results: list[HealthResult] = []
    for name, url in services.items():
        try:
            check_json(url, timeout=timeout, retries=retries)
        except (HealthCheckError, ValueError) as exc:
            code = exc.code if isinstance(exc, HealthCheckError) else "invalid-url"
            results.append(HealthResult(name=name, url=url, healthy=False, code=code))
        else:
            results.append(HealthResult(name=name, url=url, healthy=True, code="ok"))
    return results
