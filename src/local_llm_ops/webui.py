"""Redaction-safe Open WebUI model-access provisioning."""

from __future__ import annotations

import ipaddress
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from http.client import HTTPException
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_JSON_BYTES = 1024 * 1024
MAX_MODEL_LIST_PAGES = 100
MAX_SESSION_TOKEN_LENGTH = 8192
MANAGED_BY = "privacy-first-local-llm"
MANAGED_MAX_TOKENS = 512
DEFAULT_MANAGED_MODEL_ID = "qwen3:4b-instruct-2507-q4_K_M"
MANAGED_MODEL_NAME = "Workspace"
MANAGED_MODEL_DESCRIPTION = "Write, review, compare, and work with your local documents."
MANAGED_MODEL_ACCESS_GRANTS = (
    {"principal_type": "user", "principal_id": "*", "permission": "read"},
)
MANAGED_CAPABILITIES = {
    "file_upload": True,
    "file_context": True,
    "citations": True,
    "status_updates": True,
    "vision": False,
    "web_search": False,
    "image_generation": False,
    "code_interpreter": False,
    "terminal": False,
    "builtin_tools": False,
    "usage": False,
}


class WebUIProvisionError(RuntimeError):
    """Raised when private Open WebUI model provisioning cannot finish safely."""


class _HTTPFailure(WebUIProvisionError):
    def __init__(self, operation: str, status: int) -> None:
        self.status = status
        super().__init__(f"Open WebUI {operation} failed with HTTP {status}")


class _Response(Protocol):
    def __enter__(self) -> _Response: ...

    def __exit__(self, *args: object) -> object: ...

    def read(self, amount: int = -1) -> bytes: ...


_Opener = Callable[..., _Response]


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


_LOCAL_OPENER = build_opener(ProxyHandler({}), _NoRedirectHandler())


def _local_urlopen(request: Request, *, timeout: float) -> _Response:
    """Open a loopback request without inherited proxies or redirect forwarding."""

    return _LOCAL_OPENER.open(request, timeout=timeout)


@dataclass(frozen=True)
class ProvisionResult:
    """Non-secret summary of model records observed, reconciled, or created."""

    created: tuple[str, ...]
    updated: tuple[str, ...]
    existing: tuple[str, ...]
    retired: tuple[str, ...] = ()


@dataclass(frozen=True)
class UserProvisionResult:
    """Non-secret confirmation of the daily account's effective access boundary."""

    created: bool
    role: str
    call_enabled: bool
    stt_enabled: bool
    tts_enabled: bool


@dataclass(frozen=True)
class _Session:
    token: str
    user_id: str


@dataclass(frozen=True)
class _ModelRecord:
    id: str
    user_id: str
    base_model_id: str | None
    name: str
    meta: dict[str, object]
    params: dict[str, object]
    access_grants: list[object]
    is_active: bool


@dataclass(frozen=True)
class _ModelsConfig:
    default_models: str | None
    default_pinned_models: str | None
    model_order_list: list[str | None]
    default_model_metadata: dict[str, object] | None
    default_model_params: dict[str, object] | None


def _loopback_base_url(base_url: str) -> str:
    try:
        parsed = urlsplit(base_url)
        port = parsed.port
    except ValueError as exc:
        raise WebUIProvisionError("Open WebUI URL is invalid") from exc

    if (
        parsed.scheme != "http"
        or parsed.username is not None
        or parsed.password is not None
        or not parsed.hostname
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or port is None
    ):
        raise WebUIProvisionError("Open WebUI provisioning requires a plain loopback HTTP URL")

    hostname = parsed.hostname.lower()
    try:
        is_loopback = ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        is_loopback = hostname == "localhost"
    if not is_loopback:
        raise WebUIProvisionError("Open WebUI provisioning requires a loopback address")
    return base_url.rstrip("/")


def _model_ids(values: Sequence[str]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if (
            not isinstance(value, str)
            or not value
            or value != value.strip()
            or len(value) > 256
            or any(character.isspace() or ord(character) < 32 for character in value)
        ):
            raise WebUIProvisionError("Configured Open WebUI chat model ID is invalid")
        if value not in seen:
            seen.add(value)
            result.append(value)
    if not result:
        raise WebUIProvisionError("At least one Open WebUI chat model is required")
    return tuple(result)


def _request_json(
    base_url: str,
    path: str,
    *,
    operation: str,
    method: str,
    opener: _Opener,
    timeout: float,
    token: str | None = None,
    payload: object | None = None,
) -> object:
    headers = {"Accept": "application/json"}
    if token is not None:
        if (
            not token
            or len(token) > MAX_SESSION_TOKEN_LENGTH
            or any(
                character.isspace() or ord(character) < 32 or ord(character) == 127
                for character in token
            )
        ):
            raise WebUIProvisionError("Open WebUI session token is invalid")
        headers["Authorization"] = f"Bearer {token}"

    try:
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(
            f"{base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
    except (TypeError, ValueError):
        raise WebUIProvisionError(
            f"Open WebUI {operation} request could not be constructed"
        ) from None
    except Exception:
        raise WebUIProvisionError(
            f"Open WebUI {operation} request could not be constructed"
        ) from None

    try:
        with opener(request, timeout=timeout) as response:
            raw = response.read(MAX_JSON_BYTES + 1)
    except HTTPError as exc:
        raise _HTTPFailure(operation, exc.code) from None
    except (OSError, TimeoutError, URLError, ValueError, HTTPException):
        raise WebUIProvisionError(f"Open WebUI {operation} endpoint is unavailable") from None
    except Exception:
        raise WebUIProvisionError(f"Open WebUI {operation} endpoint is unavailable") from None

    if len(raw) > MAX_JSON_BYTES:
        raise WebUIProvisionError(f"Open WebUI {operation} response exceeded the safe size limit")
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WebUIProvisionError(f"Open WebUI {operation} returned invalid JSON") from None


def _sign_in(
    base_url: str,
    *,
    email: str,
    password: str,
    opener: _Opener,
    timeout: float,
    required_role: str = "admin",
) -> _Session:
    response = _request_json(
        base_url,
        "/api/v1/auths/signin",
        operation="sign-in",
        method="POST",
        opener=opener,
        timeout=timeout,
        payload={"email": email, "password": password},
    )
    if not isinstance(response, dict):
        raise WebUIProvisionError("Open WebUI sign-in response has an invalid shape")
    token = response.get("token")
    role = response.get("role")
    user_id = response.get("id")
    if (
        not isinstance(token, str)
        or not token
        or len(token) > MAX_SESSION_TOKEN_LENGTH
        or any(
            character.isspace() or ord(character) < 32 or ord(character) == 127
            for character in token
        )
    ):
        raise WebUIProvisionError("Open WebUI sign-in response did not include a session token")
    if role != required_role:
        if required_role == "admin":
            raise WebUIProvisionError("Open WebUI provisioning requires an administrator account")
        raise WebUIProvisionError(
            "Open WebUI standard-user sign-in did not confirm the required role"
        )
    if not isinstance(user_id, str) or not user_id:
        raise WebUIProvisionError("Open WebUI sign-in response did not include an account ID")
    return _Session(token=token, user_id=user_id)


def _standard_user_exists(response: object, *, user_email: str) -> bool:
    if not isinstance(response, dict):
        raise WebUIProvisionError("Open WebUI user inventory response has an invalid shape")
    users = response.get("users")
    total = response.get("total")
    if (
        not isinstance(users, list)
        or not isinstance(total, int)
        or isinstance(total, bool)
        or total != len(users)
    ):
        raise WebUIProvisionError("Open WebUI user inventory response has an invalid shape")

    matches: list[dict[str, object]] = []
    for item in users:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("email"), str)
            or not isinstance(item.get("role"), str)
        ):
            raise WebUIProvisionError("Open WebUI user inventory response has an invalid shape")
        if item["email"].casefold() == user_email.casefold():
            matches.append(item)
    if len(matches) > 1:
        raise WebUIProvisionError("Open WebUI user inventory response is ambiguous")
    if not matches:
        return False
    if matches[0]["role"] != "user":
        raise WebUIProvisionError(
            "Open WebUI standard-user role readback did not confirm readiness"
        )
    return True


def _confirm_created_standard_user(
    response: object,
    *,
    user_name: str,
    user_email: str,
) -> None:
    if (
        not isinstance(response, dict)
        or response.get("name") != user_name
        or not isinstance(response.get("email"), str)
        or response["email"].casefold() != user_email.casefold()
        or response.get("role") != "user"
    ):
        raise WebUIProvisionError(
            "Open WebUI standard-user creation readback did not confirm readiness"
        )


def _standard_user_permissions(response: object) -> tuple[bool, bool, bool]:
    if not isinstance(response, dict) or not isinstance(response.get("chat"), dict):
        raise WebUIProvisionError(
            "Open WebUI standard-user permission readback has an invalid shape"
        )
    chat = response["chat"]
    call_enabled = chat.get("call")
    stt_enabled = chat.get("stt")
    tts_enabled = chat.get("tts")
    if any(not isinstance(value, bool) for value in (call_enabled, stt_enabled, tts_enabled)):
        raise WebUIProvisionError(
            "Open WebUI standard-user permission readback has an invalid shape"
        )
    if call_enabled or stt_enabled or tts_enabled:
        raise WebUIProvisionError(
            "Open WebUI standard-user permission readback did not confirm readiness"
        )
    return call_enabled, stt_enabled, tts_enabled


def _model_record(response: object, model_id: str) -> _ModelRecord:
    if not isinstance(response, dict) or response.get("id") != model_id:
        raise WebUIProvisionError("Open WebUI model lookup response has an invalid shape")

    user_id = response.get("user_id")
    base_model_id = response.get("base_model_id")
    name = response.get("name")
    meta = response.get("meta")
    params = response.get("params")
    access_grants = response.get("access_grants")
    is_active = response.get("is_active")
    if (
        not isinstance(user_id, str)
        or not user_id
        or (base_model_id is not None and not isinstance(base_model_id, str))
        or not isinstance(name, str)
        or not isinstance(meta, dict)
        or not isinstance(params, dict)
        or not isinstance(access_grants, list)
        or not isinstance(is_active, bool)
    ):
        raise WebUIProvisionError("Open WebUI model lookup response has an invalid shape")
    capabilities = meta.get("capabilities")
    if capabilities is not None and not isinstance(capabilities, dict):
        raise WebUIProvisionError("Open WebUI model capabilities have an invalid shape")
    return _ModelRecord(
        id=model_id,
        user_id=user_id,
        base_model_id=base_model_id,
        name=name,
        meta=meta,
        params=params,
        access_grants=access_grants,
        is_active=is_active,
    )


def _get_model_record(
    base_url: str,
    *,
    token: str,
    model_id: str,
    opener: _Opener,
    timeout: float,
) -> _ModelRecord | None:
    query = urlencode({"id": model_id})
    try:
        response = _request_json(
            base_url,
            f"/api/v1/models/model?{query}",
            operation="model lookup",
            method="GET",
            opener=opener,
            timeout=timeout,
            token=token,
        )
    except _HTTPFailure as exc:
        if exc.status == 404:
            return None
        raise
    return _model_record(response, model_id)


def _list_model_records(
    base_url: str,
    *,
    token: str,
    opener: _Opener,
    timeout: float,
) -> tuple[_ModelRecord, ...]:
    records: list[_ModelRecord] = []
    seen: set[str] = set()
    native_response = _request_json(
        base_url,
        "/api/v1/models/base",
        operation="native model inventory lookup",
        method="GET",
        opener=opener,
        timeout=timeout,
        token=token,
    )
    if not isinstance(native_response, list):
        raise WebUIProvisionError("Open WebUI native model inventory response has an invalid shape")
    for item in native_response:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise WebUIProvisionError(
                "Open WebUI native model inventory response has an invalid shape"
            )
        model_id = item["id"]
        if model_id in seen:
            raise WebUIProvisionError(
                "Open WebUI model inventory response contains duplicate records"
            )
        seen.add(model_id)
        records.append(_model_record(item, model_id))

    page = 1
    total: int | None = None
    custom_count = 0
    while page <= MAX_MODEL_LIST_PAGES:
        query = urlencode({"page": page})
        response = _request_json(
            base_url,
            f"/api/v1/models/list?{query}",
            operation="model inventory lookup",
            method="GET",
            opener=opener,
            timeout=timeout,
            token=token,
        )
        if not isinstance(response, dict):
            raise WebUIProvisionError("Open WebUI model inventory response has an invalid shape")
        items = response.get("items")
        response_total = response.get("total")
        if (
            not isinstance(items, list)
            or not isinstance(response_total, int)
            or isinstance(response_total, bool)
            or response_total < 0
            or (total is not None and response_total != total)
        ):
            raise WebUIProvisionError("Open WebUI model inventory response has an invalid shape")
        total = response_total
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise WebUIProvisionError(
                    "Open WebUI model inventory response has an invalid shape"
                )
            model_id = item["id"]
            if model_id in seen:
                raise WebUIProvisionError(
                    "Open WebUI model inventory response contains duplicate records"
                )
            seen.add(model_id)
            records.append(_model_record(item, model_id))
            custom_count += 1
        if custom_count == total:
            return tuple(records)
        if custom_count > total or not items:
            raise WebUIProvisionError("Open WebUI model inventory response has an invalid shape")
        page += 1
    raise WebUIProvisionError("Open WebUI model inventory exceeded the safe page limit")


def _models_config(response: object) -> _ModelsConfig:
    if not isinstance(response, dict):
        raise WebUIProvisionError("Open WebUI model defaults response has an invalid shape")
    default_models = response.get("DEFAULT_MODELS")
    default_pinned_models = response.get("DEFAULT_PINNED_MODELS")
    model_order_list = response.get("MODEL_ORDER_LIST")
    default_model_metadata = response.get("DEFAULT_MODEL_METADATA")
    default_model_params = response.get("DEFAULT_MODEL_PARAMS")
    if (
        (default_models is not None and not isinstance(default_models, str))
        or (default_pinned_models is not None and not isinstance(default_pinned_models, str))
        or not isinstance(model_order_list, list)
        or any(value is not None and not isinstance(value, str) for value in model_order_list)
        or (default_model_metadata is not None and not isinstance(default_model_metadata, dict))
        or (default_model_params is not None and not isinstance(default_model_params, dict))
    ):
        raise WebUIProvisionError("Open WebUI model defaults response has an invalid shape")
    return _ModelsConfig(
        default_models=default_models,
        default_pinned_models=default_pinned_models,
        model_order_list=model_order_list,
        default_model_metadata=default_model_metadata,
        default_model_params=default_model_params,
    )


def _get_models_config(
    base_url: str,
    *,
    token: str,
    opener: _Opener,
    timeout: float,
) -> _ModelsConfig:
    response = _request_json(
        base_url,
        "/api/v1/configs/models",
        operation="model defaults lookup",
        method="GET",
        opener=opener,
        timeout=timeout,
        token=token,
    )
    return _models_config(response)


def _managed_name(model_id: str) -> str:
    return MANAGED_MODEL_NAME if model_id == DEFAULT_MANAGED_MODEL_ID else model_id


def _managed_access_grants() -> list[dict[str, str]]:
    """Return a fresh Open WebUI grant payload for authenticated local users."""

    return [dict(grant) for grant in MANAGED_MODEL_ACCESS_GRANTS]


def _has_exact_managed_access(access_grants: list[object]) -> bool:
    """Accept the managed grant plus server-authored readback metadata only."""

    if len(access_grants) != 1 or not isinstance(access_grants[0], dict):
        return False
    grant = access_grants[0]
    return all(
        grant.get(key) == value for key, value in MANAGED_MODEL_ACCESS_GRANTS[0].items()
    )


def _managed_meta(model_id: str, existing: dict[str, object]) -> dict[str, object]:
    meta = dict(existing)
    if model_id == DEFAULT_MANAGED_MODEL_ID:
        meta["description"] = MANAGED_MODEL_DESCRIPTION
    meta["managed_by"] = MANAGED_BY
    meta["capabilities"] = dict(MANAGED_CAPABILITIES)
    return meta


def _managed_payload(record: _ModelRecord) -> dict[str, object]:
    params = dict(record.params)
    params.pop("stream_response", None)
    params["think"] = False
    params["max_tokens"] = MANAGED_MAX_TOKENS
    return {
        "id": record.id,
        "base_model_id": None,
        "name": _managed_name(record.id),
        "meta": _managed_meta(record.id, record.meta),
        "params": params,
        "access_grants": _managed_access_grants(),
        "is_active": True,
    }


def _confirm_managed_record(
    record: _ModelRecord,
    *,
    model_id: str,
    admin_user_id: str,
    operation: str,
) -> None:
    capabilities = record.meta.get("capabilities")
    if (
        record.id != model_id
        or record.user_id != admin_user_id
        or record.base_model_id is not None
        or record.name != _managed_name(model_id)
        or (
            model_id == DEFAULT_MANAGED_MODEL_ID
            and record.meta.get("description") != MANAGED_MODEL_DESCRIPTION
        )
        or record.meta.get("managed_by") != MANAGED_BY
        or not _has_exact_managed_access(record.access_grants)
        or record.is_active is not True
        or record.params.get("think") is not False
        or record.params.get("max_tokens") != MANAGED_MAX_TOKENS
        or "stream_response" in record.params
        or capabilities != MANAGED_CAPABILITIES
    ):
        raise WebUIProvisionError(f"Open WebUI {operation} readback did not confirm readiness")


def _retire_stale_record(
    base_url: str,
    *,
    session: _Session,
    record: _ModelRecord,
    opener: _Opener,
    timeout: float,
) -> None:
    if (
        record.meta.get("managed_by") != MANAGED_BY
        or record.user_id != session.user_id
        or record.base_model_id is not None
        or (
            bool(record.access_grants)
            and not _has_exact_managed_access(record.access_grants)
        )
    ):
        raise WebUIProvisionError(
            "Stale project-managed Open WebUI model is not an administrator-owned "
            "compatible-access record"
        )
    if record.is_active:
        _request_json(
            base_url,
            "/api/v1/models/model/update",
            operation="stale model retirement",
            method="POST",
            opener=opener,
            timeout=timeout,
            token=session.token,
            payload={
                "id": record.id,
                "base_model_id": None,
                "name": record.name,
                "meta": dict(record.meta),
                "params": dict(record.params),
                "access_grants": [],
                "is_active": False,
            },
        )
        readback = _get_model_record(
            base_url,
            token=session.token,
            model_id=record.id,
            opener=opener,
            timeout=timeout,
        )
    else:
        readback = record
    if (
        readback is None
        or readback.id != record.id
        or readback.user_id != session.user_id
        or readback.base_model_id is not None
        or readback.meta.get("managed_by") != MANAGED_BY
        or readback.access_grants != []
        or readback.is_active is not False
    ):
        raise WebUIProvisionError(
            "Open WebUI stale model retirement readback did not confirm readiness"
        )


def _retire_stale_models(
    base_url: str,
    *,
    session: _Session,
    selected_model_ids: tuple[str, ...],
    opener: _Opener,
    timeout: float,
) -> tuple[str, ...]:
    selected = set(selected_model_ids)
    retired: list[str] = []
    for record in _list_model_records(
        base_url,
        token=session.token,
        opener=opener,
        timeout=timeout,
    ):
        if record.id in selected or record.meta.get("managed_by") != MANAGED_BY:
            continue
        _retire_stale_record(
            base_url,
            session=session,
            record=record,
            opener=opener,
            timeout=timeout,
        )
        retired.append(record.id)
    return tuple(sorted(retired))


def _configure_default_model(
    base_url: str,
    *,
    session: _Session,
    model_id: str,
    opener: _Opener,
    timeout: float,
) -> None:
    config = _get_models_config(
        base_url,
        token=session.token,
        opener=opener,
        timeout=timeout,
    )
    if config.default_models == model_id:
        return
    _request_json(
        base_url,
        "/api/v1/configs/models",
        operation="model defaults update",
        method="POST",
        opener=opener,
        timeout=timeout,
        token=session.token,
        payload={
            "DEFAULT_MODELS": model_id,
            "DEFAULT_PINNED_MODELS": config.default_pinned_models,
            "MODEL_ORDER_LIST": config.model_order_list,
            "DEFAULT_MODEL_METADATA": config.default_model_metadata,
            "DEFAULT_MODEL_PARAMS": config.default_model_params,
        },
    )
    readback = _get_models_config(
        base_url,
        token=session.token,
        opener=opener,
        timeout=timeout,
    )
    if readback.default_models != model_id:
        raise WebUIProvisionError(
            "Open WebUI model defaults update readback did not confirm readiness"
        )


def _confirm_effective_model_catalog(
    base_url: str,
    *,
    session: _Session,
    selected_model_ids: tuple[str, ...],
    retired_model_ids: tuple[str, ...],
    opener: _Opener,
    timeout: float,
) -> None:
    response = _request_json(
        base_url,
        "/api/models?refresh=true",
        operation="effective model catalog readback",
        method="GET",
        opener=opener,
        timeout=timeout,
        token=session.token,
    )
    if not isinstance(response, dict) or not isinstance(response.get("data"), list):
        raise WebUIProvisionError(
            "Open WebUI effective model catalog response has an invalid shape"
        )
    model_ids: set[str] = set()
    for item in response["data"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise WebUIProvisionError(
                "Open WebUI effective model catalog response has an invalid shape"
            )
        model_id = item["id"]
        if model_id in model_ids:
            raise WebUIProvisionError(
                "Open WebUI effective model catalog response contains duplicate records"
            )
        model_ids.add(model_id)
    if any(model_id not in model_ids for model_id in selected_model_ids) or any(
        model_id in model_ids for model_id in retired_model_ids
    ):
        raise WebUIProvisionError(
            "Open WebUI effective model catalog readback did not confirm readiness"
        )


def _update_model(
    base_url: str,
    *,
    session: _Session,
    record: _ModelRecord,
    opener: _Opener,
    timeout: float,
) -> None:
    _request_json(
        base_url,
        "/api/v1/models/model/update",
        operation="model update",
        method="POST",
        opener=opener,
        timeout=timeout,
        token=session.token,
        payload=_managed_payload(record),
    )
    readback = _get_model_record(
        base_url,
        token=session.token,
        model_id=record.id,
        opener=opener,
        timeout=timeout,
    )
    if readback is None:
        raise WebUIProvisionError("Open WebUI model update readback did not confirm readiness")
    if not _has_exact_managed_access(readback.access_grants):
        readback = _update_model_access(
            base_url,
            session=session,
            record=readback,
            opener=opener,
            timeout=timeout,
        )
    _confirm_managed_record(
        readback,
        model_id=record.id,
        admin_user_id=session.user_id,
        operation="model update",
    )


def _update_model_access(
    base_url: str,
    *,
    session: _Session,
    record: _ModelRecord,
    opener: _Opener,
    timeout: float,
) -> _ModelRecord:
    """Persist the managed read grant through Open WebUI's dedicated ACL route."""

    _request_json(
        base_url,
        "/api/v1/models/model/access/update",
        operation="model access update",
        method="POST",
        opener=opener,
        timeout=timeout,
        token=session.token,
        payload={
            "id": record.id,
            "name": _managed_name(record.id),
            "access_grants": _managed_access_grants(),
        },
    )
    readback = _get_model_record(
        base_url,
        token=session.token,
        model_id=record.id,
        opener=opener,
        timeout=timeout,
    )
    if (
        readback is None
        or readback.user_id != session.user_id
        or not _has_exact_managed_access(readback.access_grants)
    ):
        raise WebUIProvisionError(
            "Open WebUI model access update readback did not confirm readiness"
        )
    return readback


def _reconcile_model(
    base_url: str,
    *,
    session: _Session,
    record: _ModelRecord,
    opener: _Opener,
    timeout: float,
) -> str:
    if record.user_id != session.user_id:
        raise WebUIProvisionError(
            "Configured Open WebUI chat model is not owned by the administrator"
        )
    marker = record.meta.get("managed_by")
    if marker not in {None, MANAGED_BY}:
        raise WebUIProvisionError("Configured Open WebUI chat model is managed by another owner")
    if record.base_model_id is not None:
        raise WebUIProvisionError("Configured Open WebUI chat model is not a native record")
    if marker is None and record.access_grants:
        raise WebUIProvisionError("Configured Open WebUI chat model has unmanaged access grants")
    if marker is None and record.name != record.id:
        raise WebUIProvisionError("Configured Open WebUI chat model is not project-managed")
    if not record.is_active:
        raise WebUIProvisionError("Configured Open WebUI chat model record is inactive")

    if (
        marker == MANAGED_BY
        and record.params.get("think") is False
        and record.params.get("max_tokens") == MANAGED_MAX_TOKENS
        and "stream_response" not in record.params
        and record.name == _managed_name(record.id)
        and (
            record.id != DEFAULT_MANAGED_MODEL_ID
            or record.meta.get("description") == MANAGED_MODEL_DESCRIPTION
        )
        and record.meta.get("capabilities") == MANAGED_CAPABILITIES
        and _has_exact_managed_access(record.access_grants)
    ):
        return "existing"
    _update_model(
        base_url,
        session=session,
        record=record,
        opener=opener,
        timeout=timeout,
    )
    return "updated"


def _create_model(
    base_url: str,
    *,
    session: _Session,
    model_id: str,
    opener: _Opener,
    timeout: float,
) -> None:
    _request_json(
        base_url,
        "/api/v1/models/create",
        operation="model creation",
        method="POST",
        opener=opener,
        timeout=timeout,
        token=session.token,
        payload={
            "id": model_id,
            "base_model_id": None,
            "name": _managed_name(model_id),
            "meta": _managed_meta(model_id, {}),
            "params": {"think": False, "max_tokens": MANAGED_MAX_TOKENS},
            "access_grants": _managed_access_grants(),
            "is_active": True,
        },
    )
    readback = _get_model_record(
        base_url,
        token=session.token,
        model_id=model_id,
        opener=opener,
        timeout=timeout,
    )
    if readback is None:
        raise WebUIProvisionError("Open WebUI model creation readback did not confirm readiness")
    _confirm_managed_record(
        readback,
        model_id=model_id,
        admin_user_id=session.user_id,
        operation="model creation",
    )


def provision_chat_models(
    *,
    base_url: str,
    email: str,
    password: str,
    model_ids: Sequence[str],
    timeout: float = 10.0,
    opener: _Opener = _local_urlopen,
) -> ProvisionResult:
    """Ensure configured chat models are admin-owned and readable after local sign-in.

    Credentials and bearer tokens stay in memory and are never included in status or error
    messages. The destination is rejected before sign-in unless it is a loopback HTTP URL.
    """

    if not math.isfinite(timeout) or timeout <= 0:
        raise WebUIProvisionError("Open WebUI provisioning timeout must be positive and finite")
    normalized_url = _loopback_base_url(base_url)
    normalized_models = _model_ids(model_ids)
    if not email or not password:
        raise WebUIProvisionError("Open WebUI administrator credentials are required")

    session = _sign_in(
        normalized_url,
        email=email,
        password=password,
        opener=opener,
        timeout=timeout,
    )
    created: list[str] = []
    updated: list[str] = []
    existing: list[str] = []
    for model_id in normalized_models:
        record = _get_model_record(
            normalized_url,
            token=session.token,
            model_id=model_id,
            opener=opener,
            timeout=timeout,
        )
        if record is not None:
            state = _reconcile_model(
                normalized_url,
                session=session,
                record=record,
                opener=opener,
                timeout=timeout,
            )
            (updated if state == "updated" else existing).append(model_id)
            continue

        try:
            _create_model(
                normalized_url,
                session=session,
                model_id=model_id,
                opener=opener,
                timeout=timeout,
            )
        except _HTTPFailure as exc:
            if exc.status not in {401, 409}:
                raise
            record = _get_model_record(
                normalized_url,
                token=session.token,
                model_id=model_id,
                opener=opener,
                timeout=timeout,
            )
            if record is None:
                raise
            state = _reconcile_model(
                normalized_url,
                session=session,
                record=record,
                opener=opener,
                timeout=timeout,
            )
            (updated if state == "updated" else existing).append(model_id)
        else:
            created.append(model_id)

    retired = _retire_stale_models(
        normalized_url,
        session=session,
        selected_model_ids=normalized_models,
        opener=opener,
        timeout=timeout,
    )
    _configure_default_model(
        normalized_url,
        session=session,
        model_id=normalized_models[0],
        opener=opener,
        timeout=timeout,
    )
    _confirm_effective_model_catalog(
        normalized_url,
        session=session,
        selected_model_ids=normalized_models,
        retired_model_ids=retired,
        opener=opener,
        timeout=timeout,
    )

    return ProvisionResult(
        created=tuple(created),
        updated=tuple(updated),
        existing=tuple(existing),
        retired=retired,
    )


def provision_standard_user(
    *,
    base_url: str,
    admin_email: str,
    admin_password: str,
    user_name: str,
    user_email: str,
    user_password: str,
    model_ids: Sequence[str] = (),
    timeout: float = 10.0,
    opener: _Opener = _local_urlopen,
) -> UserProvisionResult:
    """Create or confirm one least-privilege daily account over exact loopback HTTP.

    Credentials, session tokens, user identifiers, and response bodies stay in memory. The
    returned value contains only the effective non-secret role and audio-control boundary.
    """

    if not math.isfinite(timeout) or timeout <= 0:
        raise WebUIProvisionError("Open WebUI provisioning timeout must be positive and finite")
    normalized_url = _loopback_base_url(base_url)
    credentials = (
        admin_email,
        admin_password,
        user_name,
        user_email,
        user_password,
    )
    if any(not isinstance(value, str) or not value for value in credentials):
        raise WebUIProvisionError("Open WebUI user provisioning credentials are required")
    normalized_models = _model_ids(model_ids) if model_ids else ()

    admin_session = _sign_in(
        normalized_url,
        email=admin_email,
        password=admin_password,
        opener=opener,
        timeout=timeout,
    )
    inventory = _request_json(
        normalized_url,
        "/api/v1/users/all",
        operation="user inventory lookup",
        method="GET",
        opener=opener,
        timeout=timeout,
        token=admin_session.token,
    )
    exists = _standard_user_exists(inventory, user_email=user_email)
    if not exists:
        created_response = _request_json(
            normalized_url,
            "/api/v1/auths/add",
            operation="standard-user creation",
            method="POST",
            opener=opener,
            timeout=timeout,
            token=admin_session.token,
            payload={
                "name": user_name,
                "email": user_email,
                "password": user_password,
                "role": "user",
            },
        )
        _confirm_created_standard_user(
            created_response,
            user_name=user_name,
            user_email=user_email,
        )

    user_session = _sign_in(
        normalized_url,
        email=user_email,
        password=user_password,
        opener=opener,
        timeout=timeout,
        required_role="user",
    )
    permission_response = _request_json(
        normalized_url,
        "/api/v1/users/permissions",
        operation="standard-user permission lookup",
        method="GET",
        opener=opener,
        timeout=timeout,
        token=user_session.token,
    )
    call_enabled, stt_enabled, tts_enabled = _standard_user_permissions(permission_response)
    if normalized_models:
        _confirm_effective_model_catalog(
            normalized_url,
            session=user_session,
            selected_model_ids=normalized_models,
            retired_model_ids=(),
            opener=opener,
            timeout=timeout,
        )
    return UserProvisionResult(
        created=not exists,
        role="user",
        call_enabled=call_enabled,
        stt_enabled=stt_enabled,
        tts_enabled=tts_enabled,
    )
