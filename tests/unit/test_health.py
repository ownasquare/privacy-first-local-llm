import io
import json
from urllib.error import HTTPError, URLError

import pytest

from local_llm_ops.health import HealthCheckError, check_json


class Response:
    def __init__(self, payload: object, status: int = 200) -> None:
        self.status = status
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, limit: int) -> bytes:
        return self._body[:limit]


def test_health_rejects_non_loopback_url() -> None:
    with pytest.raises(ValueError, match="loopback"):
        check_json("https://example.com/health", timeout=1)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:11434/api/tags",
        "http://localhost:3000/health",
        "http://[::1]:8000/health",
    ],
)
def test_health_accepts_loopback_urls(url: str) -> None:
    assert check_json(url, timeout=1, opener=lambda *_args, **_kwargs: Response({"ok": True})) == {
        "ok": True
    }


def test_health_retries_transient_transport_errors() -> None:
    attempts = 0

    def opener(*_args: object, **_kwargs: object) -> Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise URLError("temporary detail that must remain internal")
        return Response({"ok": True})

    result = check_json(
        "http://127.0.0.1:11434/api/tags",
        timeout=1,
        retries=1,
        opener=opener,
        sleeper=lambda _delay: None,
    )

    assert result == {"ok": True}
    assert attempts == 2


def test_health_does_not_retry_non_transient_4xx_or_expose_body() -> None:
    attempts = 0

    def opener(*_args: object, **_kwargs: object) -> Response:
        nonlocal attempts
        attempts += 1
        raise HTTPError(
            "http://127.0.0.1:3000/health",
            401,
            "Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b"sensitive response body"),
        )

    with pytest.raises(HealthCheckError) as error:
        check_json(
            "http://127.0.0.1:3000/health",
            timeout=1,
            retries=3,
            opener=opener,
        )

    assert attempts == 1
    assert "sensitive response body" not in str(error.value)
    assert error.value.code == "http-401"


def test_health_rejects_invalid_json_without_including_payload() -> None:
    class InvalidResponse(Response):
        def read(self, limit: int) -> bytes:
            return b"private non-json response"[:limit]

    with pytest.raises(HealthCheckError) as error:
        check_json(
            "http://127.0.0.1:3000/health",
            timeout=1,
            opener=lambda *_args, **_kwargs: InvalidResponse({}),
        )

    assert error.value.code == "invalid-json"
    assert "private non-json response" not in str(error.value)
