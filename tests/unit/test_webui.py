from __future__ import annotations

import json
from collections.abc import Iterable
from http.client import HTTPException
from io import BytesIO
from urllib.error import HTTPError
from urllib.request import Request

import pytest

import local_llm_ops.webui as webui
from local_llm_ops.webui import (
    WebUIProvisionError,
    provision_chat_models,
    provision_standard_user,
)

EXPECTED_CAPABILITIES = {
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
EXPECTED_MODEL_ACCESS_GRANTS = [
    {
        "principal_type": "user",
        "principal_id": "*",
        "permission": "read",
    }
]
DEFAULT_MODEL_ID = "qwen3:4b-instruct-2507-q4_K_M"
DEFAULT_MODEL_NAME = "Workspace"
DEFAULT_MODEL_DESCRIPTION = "Write, review, compare, and work with your local documents."


class FakeResponse:
    def __init__(self, payload: object) -> None:
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self, amount: int = -1) -> bytes:
        return self.body if amount < 0 else self.body[:amount]


class FakeOpener:
    def __init__(self, responses: Iterable[object]) -> None:
        self.responses = list(responses)
        self.requests: list[Request] = []
        self.timeouts: list[float] = []

    def __call__(self, request: Request, *, timeout: float) -> FakeResponse:
        self.requests.append(request)
        self.timeouts.append(timeout)
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return FakeResponse(response)


def request_json(request: Request) -> object:
    assert request.data is not None
    return json.loads(request.data.decode("utf-8"))


def missing_model_error() -> HTTPError:
    return HTTPError(
        "http://127.0.0.1:3000/api/v1/models/model",
        404,
        "not found",
        {},
        BytesIO(b'{"detail":"not found"}'),
    )


def empty_model_inventory() -> dict[str, object]:
    return {"items": [], "total": 0}


def models_config(default_model: str | None = "qwen3:4b") -> dict[str, object]:
    return {
        "DEFAULT_MODELS": default_model,
        "DEFAULT_PINNED_MODELS": None,
        "MODEL_ORDER_LIST": [],
        "DEFAULT_MODEL_METADATA": None,
        "DEFAULT_MODEL_PARAMS": None,
    }


def model_catalog(*model_ids: str) -> dict[str, object]:
    return {"data": [{"id": model_id} for model_id in model_ids]}


def user_inventory(*users: dict[str, object]) -> dict[str, object]:
    return {"users": list(users), "total": len(users)}


def standard_user_record(role: str = "user") -> dict[str, object]:
    return {
        "id": "standard-user-id",
        "name": "Daily Workspace",
        "email": "workspace@local.invalid",
        "role": role,
    }


def standard_user_permissions(
    *, call: bool = False, stt: bool = False, tts: bool = False
) -> dict[str, object]:
    return {"chat": {"call": call, "stt": stt, "tts": tts}}


def test_provision_standard_user_creates_exact_user_role_and_validates_permissions() -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(
                {
                    "id": "admin-id",
                    "name": "Administrator",
                    "email": "admin@local.invalid",
                    "role": "admin",
                }
            ),
            {
                "token": "unused-created-user-token",
                **standard_user_record(),
            },
            {"token": "standard-private-token", **standard_user_record()},
            standard_user_permissions(),
        ]
    )

    result = provision_standard_user(
        base_url="http://127.0.0.1:3000",
        admin_email="admin@local.invalid",
        admin_password="admin-private-password",
        user_name="Daily Workspace",
        user_email="workspace@local.invalid",
        user_password="standard-private-password",
        opener=opener,
    )

    assert result.created is True
    assert result.role == "user"
    assert result.call_enabled is False
    assert result.stt_enabled is False
    assert result.tts_enabled is False
    assert [request.method for request in opener.requests] == ["POST", "GET", "POST", "POST", "GET"]
    assert opener.requests[0].full_url.endswith("/api/v1/auths/signin")
    assert opener.requests[1].full_url.endswith("/api/v1/users/all")
    assert opener.requests[1].get_header("Authorization") == "Bearer admin-private-token"
    assert opener.requests[2].full_url.endswith("/api/v1/auths/add")
    assert request_json(opener.requests[2]) == {
        "name": "Daily Workspace",
        "email": "workspace@local.invalid",
        "password": "standard-private-password",
        "role": "user",
    }
    assert opener.requests[2].get_header("Authorization") == "Bearer admin-private-token"
    assert opener.requests[3].full_url.endswith("/api/v1/auths/signin")
    assert opener.requests[4].full_url.endswith("/api/v1/users/permissions")
    assert opener.requests[4].get_header("Authorization") == "Bearer standard-private-token"


def test_provision_standard_user_is_idempotent() -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(standard_user_record()),
            {"token": "standard-private-token", **standard_user_record()},
            standard_user_permissions(),
        ]
    )

    result = provision_standard_user(
        base_url="http://localhost:3000",
        admin_email="admin@local.invalid",
        admin_password="admin-private-password",
        user_name="Daily Workspace",
        user_email="workspace@local.invalid",
        user_password="standard-private-password",
        opener=opener,
    )

    assert result.created is False
    assert result.role == "user"
    assert len(opener.requests) == 4
    assert all(not request.full_url.endswith("/api/v1/auths/add") for request in opener.requests)


def test_provision_standard_user_requires_configured_model_in_effective_catalog() -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(standard_user_record()),
            {"token": "standard-private-token", **standard_user_record()},
            standard_user_permissions(),
            model_catalog(DEFAULT_MODEL_ID),
        ]
    )

    result = provision_standard_user(
        base_url="http://127.0.0.1:3000",
        admin_email="admin@local.invalid",
        admin_password="admin-private-password",
        user_name="Daily Workspace",
        user_email="workspace@local.invalid",
        user_password="standard-private-password",
        model_ids=(DEFAULT_MODEL_ID,),
        opener=opener,
    )

    assert result.created is False
    assert opener.requests[-1].full_url.endswith("/api/models?refresh=true")
    assert opener.requests[-1].get_header("Authorization") == "Bearer standard-private-token"


@pytest.mark.parametrize("role", ["admin", "pending"])
def test_provision_standard_user_rejects_non_user_inventory_role(role: str) -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(standard_user_record(role)),
        ]
    )

    with pytest.raises(WebUIProvisionError, match="standard-user role"):
        provision_standard_user(
            base_url="http://127.0.0.1:3000",
            admin_email="admin@local.invalid",
            admin_password="admin-private-password",
            user_name="Daily Workspace",
            user_email="workspace@local.invalid",
            user_password="standard-private-password",
            opener=opener,
        )


@pytest.mark.parametrize("enabled", ["call", "stt", "tts"])
def test_provision_standard_user_rejects_audio_enabled_readback(enabled: str) -> None:
    permissions = {"call": False, "stt": False, "tts": False}
    permissions[enabled] = True
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(standard_user_record()),
            {"token": "standard-private-token", **standard_user_record()},
            {"chat": permissions},
        ]
    )

    with pytest.raises(WebUIProvisionError, match="permission readback"):
        provision_standard_user(
            base_url="http://127.0.0.1:3000",
            admin_email="admin@local.invalid",
            admin_password="admin-private-password",
            user_name="Daily Workspace",
            user_email="workspace@local.invalid",
            user_password="standard-private-password",
            opener=opener,
        )


def test_provision_standard_user_rejects_non_user_signin_role() -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            user_inventory(standard_user_record()),
            {"token": "standard-private-token", **standard_user_record("pending")},
        ]
    )

    with pytest.raises(WebUIProvisionError, match="standard-user sign-in"):
        provision_standard_user(
            base_url="http://127.0.0.1:3000",
            admin_email="admin@local.invalid",
            admin_password="admin-private-password",
            user_name="Daily Workspace",
            user_email="workspace@local.invalid",
            user_password="standard-private-password",
            opener=opener,
        )


def test_user_provision_errors_never_include_credentials_or_response_body() -> None:
    opener = FakeOpener(
        [
            {"token": "admin-private-token", "role": "admin", "id": "admin-id"},
            {
                "detail": "response-body-sentinel",
                "email": "workspace@local.invalid",
                "token": "standard-private-token",
            },
        ]
    )

    with pytest.raises(WebUIProvisionError) as raised:
        provision_standard_user(
            base_url="http://127.0.0.1:3000",
            admin_email="admin@local.invalid",
            admin_password="admin-private-password",
            user_name="Daily Workspace",
            user_email="workspace@local.invalid",
            user_password="standard-private-password",
            opener=opener,
        )

    message = str(raised.value)
    for sentinel in (
        "admin@local.invalid",
        "admin-private-password",
        "workspace@local.invalid",
        "standard-private-password",
        "admin-private-token",
        "standard-private-token",
        "response-body-sentinel",
        "admin-id",
    ):
        assert sentinel not in message


def test_default_model_payload_uses_workbench_presentation() -> None:
    payload = webui._managed_payload(
        webui._ModelRecord(
            id=DEFAULT_MODEL_ID,
            user_id="admin-id",
            base_model_id=None,
            name=DEFAULT_MODEL_ID,
            meta={},
            params={},
            access_grants=[],
            is_active=True,
        )
    )

    assert payload["id"] == DEFAULT_MODEL_ID
    assert payload["name"] == DEFAULT_MODEL_NAME
    assert payload["meta"] == {
        "description": DEFAULT_MODEL_DESCRIPTION,
        "managed_by": "privacy-first-local-llm",
        "capabilities": EXPECTED_CAPABILITIES,
    }
    assert payload["access_grants"] == EXPECTED_MODEL_ACCESS_GRANTS


def test_provision_creates_active_authenticated_read_same_id_model() -> None:
    opener = FakeOpener(
        [
            {
                "token": "private-token",
                "role": "admin",
                "id": "admin-id",
                "ignored": "value",
            },
            missing_model_error(),
            {"accepted": True},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "is_active": True,
                "meta": {
                    "managed_by": "privacy-first-local-llm",
                    "capabilities": EXPECTED_CAPABILITIES,
                },
                "params": {"think": False, "max_tokens": 512},
                "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
            },
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.created == ("qwen3:4b",)
    assert result.updated == ()
    assert result.existing == ()
    assert [request.method for request in opener.requests] == [
        "POST",
        "GET",
        "POST",
        "GET",
        "GET",
        "GET",
        "GET",
        "GET",
    ]
    assert opener.requests[0].full_url.endswith("/api/v1/auths/signin")
    assert request_json(opener.requests[0]) == {
        "email": "admin@local.invalid",
        "password": "private-password",
    }
    assert opener.requests[1].full_url.endswith("/api/v1/models/model?id=qwen3%3A4b")
    assert opener.requests[1].get_header("Authorization") == "Bearer private-token"
    assert opener.requests[2].full_url.endswith("/api/v1/models/create")
    assert request_json(opener.requests[2]) == {
        "id": "qwen3:4b",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    assert opener.requests[3].full_url.endswith("/api/v1/models/model?id=qwen3%3A4b")


def test_provision_is_idempotent_when_active_record_exists() -> None:
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "meta": {
                    "managed_by": "privacy-first-local-llm",
                    "capabilities": EXPECTED_CAPABILITIES,
                },
                "params": {"think": False, "max_tokens": 512},
                "access_grants": [
                    {
                        **EXPECTED_MODEL_ACCESS_GRANTS[0],
                        "id": "server-authored-grant-id",
                        "resource_type": "model",
                    }
                ],
                "is_active": True,
            },
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://localhost:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.created == ()
    assert result.updated == ()
    assert result.existing == ("qwen3:4b",)
    assert len(opener.requests) == 6


def test_provision_repairs_private_managed_record_with_dedicated_access_route() -> None:
    private_record = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": [],
        "is_active": True,
    }
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            private_record,
            {"accepted": True},
            private_record,
            {"accepted": True},
            {
                **private_record,
                "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
            },
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.existing == ()
    assert result.updated == ("qwen3:4b",)
    assert opener.requests[4].full_url.endswith("/api/v1/models/model/access/update")
    assert request_json(opener.requests[4]) == {
        "id": "qwen3:4b",
        "name": "qwen3:4b",
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
    }


def test_update_repairs_server_stripped_access_grant_readback() -> None:
    drifted_record = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": {**EXPECTED_CAPABILITIES, "future_capability": True},
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": [],
        "is_active": True,
    }
    corrected_record = {
        **drifted_record,
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
    }
    accessible_record = {
        **corrected_record,
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
    }
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            drifted_record,
            {"accepted": True},
            corrected_record,
            {"accepted": True},
            accessible_record,
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.updated == ("qwen3:4b",)
    assert request_json(opener.requests[2])["access_grants"] == EXPECTED_MODEL_ACCESS_GRANTS
    assert opener.requests[4].full_url.endswith("/api/v1/models/model/access/update")
    assert request_json(opener.requests[4])["access_grants"] == EXPECTED_MODEL_ACCESS_GRANTS


def test_provision_updates_owned_native_record_with_bounded_non_thinking_defaults() -> None:
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "meta": {
                    "description": "Local chat",
                    "capabilities": {
                        **EXPECTED_CAPABILITIES,
                        "project_specific": True,
                    },
                },
                "params": {"temperature": 0.2},
                "access_grants": [],
                "is_active": True,
            },
            {"accepted": True},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "is_active": True,
                "meta": {
                    "description": "Local chat",
                    "managed_by": "privacy-first-local-llm",
                    "capabilities": EXPECTED_CAPABILITIES,
                },
                "params": {
                    "temperature": 0.2,
                    "think": False,
                    "max_tokens": 512,
                },
                "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
            },
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.created == ()
    assert result.updated == ("qwen3:4b",)
    assert result.existing == ()
    assert opener.requests[2].full_url.endswith("/api/v1/models/model/update")
    assert request_json(opener.requests[2]) == {
        "id": "qwen3:4b",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "description": "Local chat",
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {
            "temperature": 0.2,
            "think": False,
            "max_tokens": 512,
        },
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    assert opener.requests[3].full_url.endswith("/api/v1/models/model?id=qwen3%3A4b")


def test_provision_removes_obsolete_managed_stream_override() -> None:
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "meta": {
                    "managed_by": "privacy-first-local-llm",
                    "capabilities": EXPECTED_CAPABILITIES,
                },
                "params": {"think": False, "max_tokens": 512, "stream_response": False},
                "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
                "is_active": True,
            },
            {"accepted": True},
            {
                "id": "qwen3:4b",
                "user_id": "admin-id",
                "base_model_id": None,
                "name": "qwen3:4b",
                "is_active": True,
                "meta": {
                    "managed_by": "privacy-first-local-llm",
                    "capabilities": EXPECTED_CAPABILITIES,
                },
                "params": {"think": False, "max_tokens": 512},
                "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
            },
            [],
            empty_model_inventory(),
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.updated == ("qwen3:4b",)
    payload = request_json(opener.requests[2])
    assert isinstance(payload, dict)
    assert payload["params"] == {
        "think": False,
        "max_tokens": 512,
    }


def test_provision_retires_stale_managed_row_and_sets_current_default() -> None:
    current_id = DEFAULT_MODEL_ID
    current_record = {
        "id": current_id,
        "user_id": "admin-id",
        "base_model_id": None,
        "name": DEFAULT_MODEL_NAME,
        "meta": {
            "description": DEFAULT_MODEL_DESCRIPTION,
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    old_record = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": [],
        "is_active": True,
    }
    unrelated_record = {
        "id": "unrelated:latest",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "Unrelated",
        "meta": {"managed_by": "another-project", "capabilities": {}},
        "params": {},
        "access_grants": [],
        "is_active": True,
    }
    retired_record = {**old_record, "is_active": False}
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            current_record,
            [current_record, old_record, unrelated_record],
            empty_model_inventory(),
            {"accepted": True},
            retired_record,
            models_config(None),
            {"accepted": True},
            models_config(current_id),
            model_catalog(current_id),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=(current_id,),
        opener=opener,
    )

    assert result.existing == (current_id,)
    assert result.retired == ("qwen3:4b",)
    assert opener.requests[2].full_url.endswith("/api/v1/models/base")
    assert opener.requests[3].full_url.endswith("/api/v1/models/list?page=1")
    assert opener.requests[4].full_url.endswith("/api/v1/models/model/update")
    stale_payload = request_json(opener.requests[4])
    assert isinstance(stale_payload, dict)
    assert stale_payload["id"] == "qwen3:4b"
    assert stale_payload["access_grants"] == []
    assert stale_payload["is_active"] is False
    assert opener.requests[5].full_url.endswith("/api/v1/models/model?id=qwen3%3A4b")
    assert opener.requests[6].full_url.endswith("/api/v1/configs/models")
    assert opener.requests[7].full_url.endswith("/api/v1/configs/models")
    defaults_payload = request_json(opener.requests[7])
    assert isinstance(defaults_payload, dict)
    assert defaults_payload["DEFAULT_MODELS"] == current_id
    assert opener.requests[8].full_url.endswith("/api/v1/configs/models")
    assert opener.requests[9].full_url.endswith("/api/models?refresh=true")


def test_stale_retirement_rejects_unmanaged_access_grants() -> None:
    record = webui._ModelRecord(
        id="qwen3:4b",
        user_id="admin-id",
        base_model_id=None,
        name="qwen3:4b",
        meta={"managed_by": "privacy-first-local-llm"},
        params={"think": False, "max_tokens": 512},
        access_grants=[
            {
                "principal_type": "user",
                "principal_id": "*",
                "permission": "write",
            }
        ],
        is_active=True,
    )
    opener = FakeOpener([])

    with pytest.raises(WebUIProvisionError, match="compatible-access"):
        webui._retire_stale_record(
            "http://127.0.0.1:3000",
            session=webui._Session(token="private-token", user_id="admin-id"),
            record=record,
            opener=opener,
            timeout=10,
        )

    assert opener.requests == []


def test_effective_catalog_rejects_a_retired_model_that_still_surfaces() -> None:
    current_id = "qwen3:4b-instruct-2507-q4_K_M"
    old_id = "qwen3:4b"
    opener = FakeOpener([model_catalog(current_id, old_id)])

    with pytest.raises(WebUIProvisionError, match="catalog readback did not confirm"):
        webui._confirm_effective_model_catalog(
            "http://127.0.0.1:3000",
            session=webui._Session(token="private-token", user_id="admin-id"),
            selected_model_ids=(current_id,),
            retired_model_ids=(old_id,),
            opener=opener,
            timeout=10,
        )


def test_model_inventory_paginates_before_retirement_decisions() -> None:
    current_record = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    unrelated_record = {
        "id": "unrelated:latest",
        "user_id": "admin-id",
        "base_model_id": "unrelated-base:latest",
        "name": "Unrelated",
        "meta": {"managed_by": "another-project", "capabilities": {}},
        "params": {},
        "access_grants": [],
        "is_active": True,
    }
    second_unrelated_record = {
        **unrelated_record,
        "id": "another-unrelated:latest",
        "name": "Another unrelated",
    }
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            current_record,
            [current_record],
            {"items": [unrelated_record], "total": 2},
            {"items": [second_unrelated_record], "total": 2},
            models_config(),
            model_catalog("qwen3:4b"),
        ]
    )

    result = provision_chat_models(
        base_url="http://127.0.0.1:3000",
        email="admin@local.invalid",
        password="private-password",
        model_ids=("qwen3:4b",),
        opener=opener,
    )

    assert result.existing == ("qwen3:4b",)
    assert result.retired == ()
    assert opener.requests[2].full_url.endswith("/api/v1/models/base")
    assert opener.requests[3].full_url.endswith("/api/v1/models/list?page=1")
    assert opener.requests[4].full_url.endswith("/api/v1/models/list?page=2")


@pytest.mark.parametrize(
    "override",
    [
        {"user_id": "other-admin"},
        {"base_model_id": "parent-model"},
        {"name": "renamed-model"},
        {"meta": {"managed_by": "other-owner", "capabilities": EXPECTED_CAPABILITIES}},
        {
            "meta": {
                "managed_by": "privacy-first-local-llm",
                "capabilities": {**EXPECTED_CAPABILITIES, "future_capability": True},
            }
        },
        {"params": {"think": True, "max_tokens": 512}},
        {"params": {"think": False, "max_tokens": 512, "stream_response": False}},
        {"access_grants": [{"principal_type": "user", "principal_id": "*"}]},
        {
            "access_grants": [
                *EXPECTED_MODEL_ACCESS_GRANTS,
                {
                    "principal_type": "user",
                    "principal_id": "*",
                    "permission": "write",
                },
            ]
        },
        {"is_active": False},
    ],
)
def test_create_requires_exact_admin_owned_authenticated_read_get_readback(
    override: dict[str, object],
) -> None:
    record: dict[str, object] = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    record.update(override)
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            missing_model_error(),
            {"accepted": True},
            record,
        ]
    )

    with pytest.raises(WebUIProvisionError, match="readback did not confirm readiness"):
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    assert [request.method for request in opener.requests] == ["POST", "GET", "POST", "GET"]


def test_update_uses_get_readback_instead_of_trusting_mutation_response() -> None:
    exact_record = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": EXPECTED_CAPABILITIES,
        },
        "params": {"think": False, "max_tokens": 512},
        "access_grants": EXPECTED_MODEL_ACCESS_GRANTS,
        "is_active": True,
    }
    drifted_record = {
        **exact_record,
        "meta": {
            "managed_by": "privacy-first-local-llm",
            "capabilities": {**EXPECTED_CAPABILITIES, "future_capability": True},
        },
    }
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            drifted_record,
            exact_record,
            drifted_record,
        ]
    )

    with pytest.raises(WebUIProvisionError, match="readback did not confirm readiness"):
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    assert [request.method for request in opener.requests] == ["POST", "GET", "POST", "GET"]


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"user_id": "other-user"}, "owned"),
        ({"is_active": False}, "inactive"),
        (
            {
                "access_grants": [
                    {
                        "principal_type": "user",
                        "principal_id": "*",
                        "permission": "read",
                    }
                ]
            },
            "unmanaged access",
        ),
    ],
)
def test_provision_does_not_overwrite_non_managed_or_inactive_records(
    override: dict[str, object], message: str
) -> None:
    record: dict[str, object] = {
        "id": "qwen3:4b",
        "user_id": "admin-id",
        "base_model_id": None,
        "name": "qwen3:4b",
        "meta": {},
        "params": {},
        "access_grants": [],
        "is_active": True,
    }
    record.update(override)
    opener = FakeOpener(
        [
            {"token": "private-token", "role": "admin", "id": "admin-id"},
            record,
        ]
    )

    with pytest.raises(WebUIProvisionError, match=message):
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    assert len(opener.requests) == 2


def test_provision_rejects_non_loopback_before_sending_credentials() -> None:
    opener = FakeOpener([])

    with pytest.raises(WebUIProvisionError, match="loopback"):
        provision_chat_models(
            base_url="http://192.0.2.10:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    assert opener.requests == []


def test_provision_requires_an_admin_session() -> None:
    opener = FakeOpener([{"token": "private-token", "role": "user", "id": "user-id"}])

    with pytest.raises(WebUIProvisionError, match="administrator"):
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    assert len(opener.requests) == 1


def test_sign_in_rejects_unsafe_bearer_token_without_echoing_it() -> None:
    sentinel = "private-token\r\nX-Sentinel: private-password"
    opener = FakeOpener([{"token": sentinel, "role": "admin", "id": "admin-id"}])

    with pytest.raises(WebUIProvisionError) as raised:
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    message = str(raised.value)
    assert "private-token" not in message
    assert "private-password" not in message
    assert "X-Sentinel" not in message
    assert len(opener.requests) == 1


@pytest.mark.parametrize("failure_type", [ValueError, RuntimeError])
def test_request_construction_failure_is_sanitized(
    monkeypatch: pytest.MonkeyPatch,
    failure_type: type[Exception],
) -> None:
    sentinel = "private-password private-token https://secret.invalid response-body-sentinel"

    def fail_request(*_args: object, **_kwargs: object) -> Request:
        raise failure_type(sentinel)

    monkeypatch.setattr(webui, "Request", fail_request)
    opener = FakeOpener([])

    with pytest.raises(WebUIProvisionError) as raised:
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    message = str(raised.value)
    assert "private-password" not in message
    assert "private-token" not in message
    assert "secret.invalid" not in message
    assert "response-body-sentinel" not in message
    assert "could not be constructed" in message


@pytest.mark.parametrize(
    "failure",
    [
        ValueError("private-password private-token https://secret.invalid"),
        HTTPException("private-password private-token https://secret.invalid"),
        RuntimeError(
            "private-password private-token https://secret.invalid response-body-sentinel"
        ),
    ],
)
def test_opener_and_protocol_failures_are_sanitized(failure: Exception) -> None:
    opener = FakeOpener([failure])

    with pytest.raises(WebUIProvisionError) as raised:
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    message = str(raised.value)
    assert "private-password" not in message
    assert "private-token" not in message
    assert "secret.invalid" not in message
    assert "response-body-sentinel" not in message
    assert "endpoint is unavailable" in message


def test_response_read_runtime_error_is_sanitized() -> None:
    sentinel = "private-password private-token https://secret.invalid response-body-sentinel"

    class FailingReadResponse:
        def __enter__(self) -> FailingReadResponse:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self, amount: int = -1) -> bytes:
            raise RuntimeError(sentinel)

    def opener(_request: Request, *, timeout: float) -> FailingReadResponse:
        return FailingReadResponse()

    with pytest.raises(WebUIProvisionError) as raised:
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    message = str(raised.value)
    assert "private-password" not in message
    assert "private-token" not in message
    assert "secret.invalid" not in message
    assert "response-body-sentinel" not in message
    assert "endpoint is unavailable" in message


def test_base_exception_control_flow_is_not_intercepted() -> None:
    class ControlFlowSignal(BaseException):
        pass

    opener = FakeOpener([ControlFlowSignal()])

    with pytest.raises(ControlFlowSignal):
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )


def test_http_failures_do_not_expose_credentials_or_response_bodies() -> None:
    failure = HTTPError(
        "http://127.0.0.1:3000/api/v1/auths/signin",
        401,
        "private-password",
        {},
        BytesIO(b'{"detail":"private-token private-password"}'),
    )
    opener = FakeOpener([failure])

    with pytest.raises(WebUIProvisionError) as raised:
        provision_chat_models(
            base_url="http://127.0.0.1:3000",
            email="admin@local.invalid",
            password="private-password",
            model_ids=("qwen3:4b",),
            opener=opener,
        )

    message = str(raised.value)
    assert "private-password" not in message
    assert "private-token" not in message
    assert "401" in message
