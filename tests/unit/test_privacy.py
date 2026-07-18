import builtins
from pathlib import Path
from textwrap import dedent

import pytest

from local_llm_ops.privacy import (
    WEBUI_FALSE_POLICY,
    WEBUI_TRUE_POLICY,
    audit_compose,
    audit_network_isolation,
    audit_project,
    audit_values,
    load_compose,
)

EXPECTED_FALSE_FLAGS = {
    "BYPASS_ADMIN_ACCESS_CONTROL",
    "ENABLE_ADMIN_ANALYTICS",
    "ENABLE_ADMIN_CHAT_ACCESS",
    "ENABLE_ADMIN_EXPORT",
    "ENABLE_AUTOMATIONS",
    "ENABLE_CALENDAR",
    "ENABLE_CHANNELS",
    "ENABLE_CODE_EXECUTION",
    "ENABLE_CODE_INTERPRETER",
    "ENABLE_COMMUNITY_SHARING",
    "ENABLE_DIRECT_CONNECTIONS",
    "ENABLE_EASTER_EGGS",
    "ENABLE_EVALUATION_ARENA_MODELS",
    "ENABLE_GOOGLE_DRIVE_INTEGRATION",
    "ENABLE_MEMORIES",
    "ENABLE_MEMORY_SYSTEM_CONTEXT",
    "ENABLE_MESSAGE_RATING",
    "ENABLE_NOTES",
    "ENABLE_OPENAI_API",
    "ENABLE_OPENAI_API_PASSTHROUGH",
    "ENABLE_OTEL",
    "ENABLE_PERSISTENT_CONFIG",
    "ENABLE_RAG_LOCAL_WEB_FETCH",
    "ENABLE_SIGNUP",
    "ENABLE_USER_STATUS",
    "ENABLE_USER_WEBHOOKS",
    "ENABLE_VERSION_UPDATE_CHECK",
    "ENABLE_WEB_SEARCH",
    "USER_PERMISSIONS_CHAT_CALL",
    "USER_PERMISSIONS_CHAT_STT",
    "USER_PERMISSIONS_CHAT_TTS",
}
EXPECTED_TRUE_FLAGS = {
    "ENABLE_LOGIN_FORM",
    "ENABLE_OLLAMA_API",
    "HF_HUB_OFFLINE",
    "OFFLINE_MODE",
    "SAFE_MODE",
    "WEBUI_AUTH",
}


def clean_compose() -> dict[str, object]:
    return {
        "services": {
            "ollama": {
                "environment": {"OLLAMA_NO_CLOUD": "1"},
                "ports": ["127.0.0.1:11434:11434"],
                "networks": ["model-runtime"],
            },
            "chroma": {
                "environment": {
                    "CHROMA_ALLOW_RESET": "FALSE",
                    "CHROMA_LISTEN_ADDRESS": "0.0.0.0",
                    "CHROMA_PERSIST_PATH": "/data",
                    "CHROMA_PORT": "8000",
                },
                "networks": ["rag-private"],
            },
            "open-webui": {
                "environment": {
                    "WEBUI_AUTH": "True",
                    "ENABLE_SIGNUP": "False",
                    "ENABLE_ADMIN_ANALYTICS": "False",
                    "ENABLE_AUTOMATIONS": "False",
                    "ENABLE_CALENDAR": "False",
                    "ENABLE_CHANNELS": "False",
                    "ENABLE_CODE_EXECUTION": "False",
                    "ENABLE_CODE_INTERPRETER": "False",
                    "ENABLE_EASTER_EGGS": "False",
                    "ENABLE_LOGIN_FORM": "True",
                    "ENABLE_PERSISTENT_CONFIG": "False",
                    "ENABLE_OLLAMA_API": "True",
                    "ENABLE_OPENAI_API": "False",
                    "ENABLE_OPENAI_API_PASSTHROUGH": "False",
                    "ENABLE_DIRECT_CONNECTIONS": "False",
                    "ENABLE_WEB_SEARCH": "False",
                    "ENABLE_RAG_LOCAL_WEB_FETCH": "False",
                    "ENABLE_GOOGLE_DRIVE_INTEGRATION": "False",
                    "ENABLE_USER_WEBHOOKS": "False",
                    "ENABLE_COMMUNITY_SHARING": "False",
                    "ENABLE_EVALUATION_ARENA_MODELS": "False",
                    "ENABLE_MEMORIES": "False",
                    "ENABLE_MEMORY_SYSTEM_CONTEXT": "False",
                    "ENABLE_MESSAGE_RATING": "False",
                    "ENABLE_NOTES": "False",
                    "ENABLE_ADMIN_CHAT_ACCESS": "False",
                    "ENABLE_ADMIN_EXPORT": "False",
                    "BYPASS_ADMIN_ACCESS_CONTROL": "False",
                    "ENABLE_OTEL": "False",
                    "OFFLINE_MODE": "True",
                    "HF_HUB_OFFLINE": "1",
                    "ENABLE_VERSION_UPDATE_CHECK": "False",
                    "ENABLE_USER_STATUS": "False",
                    "USER_PERMISSIONS_CHAT_CALL": "False",
                    "USER_PERMISSIONS_CHAT_STT": "False",
                    "USER_PERMISSIONS_CHAT_TTS": "False",
                    "SAFE_MODE": "True",
                },
                "ports": ["127.0.0.1:3000:8080"],
                "networks": ["model-runtime", "rag-private"],
            },
        },
        "networks": {
            "model-runtime": {"driver": "bridge"},
            "rag-private": {"driver": "bridge", "internal": True},
        },
    }


def clean_offline_compose() -> dict[str, object]:
    return {
        "services": {
            "ollama": {"ports": []},
            "open-webui": {"ports": []},
            "offline-loopback-gateway": {
                "ports": [
                    "127.0.0.1:${WEBUI_PORT:-3000}:8080",
                    "127.0.0.1:${OLLAMA_PORT:-11434}:11434",
                ],
                "networks": {
                    "model-runtime": {},
                    "loopback-ingress": {"gw_priority": 1},
                },
                "pull_policy": "never",
            },
        },
        "networks": {
            "model-runtime": {"internal": True},
            "loopback-ingress": {
                "driver": "bridge",
                "driver_opts": {
                    "com.docker.network.bridge.enable_ip_masquerade": "false",
                    "com.docker.network.bridge.host_binding_ipv4": "127.0.0.1",
                },
            },
        },
    }


def test_privacy_policy_rejects_public_bind() -> None:
    findings = audit_values(
        {
            "BIND_ADDRESS": "0.0.0.0",
            "CHAT_MODEL": "qwen3:4b",
            "EMBEDDING_MODEL": "embeddinggemma",
        }
    )

    assert any(item.code == "public-bind" and item.level == "error" for item in findings)


@pytest.mark.parametrize("bind_address", ["localhost", "::1", "127.0.0.2"])
def test_privacy_policy_rejects_loopback_aliases_incompatible_with_offline_relay(
    bind_address: str,
) -> None:
    findings = audit_values(
        {
            "BIND_ADDRESS": bind_address,
            "CHAT_MODEL": "qwen3:4b",
            "EMBEDDING_MODEL": "embeddinggemma",
        }
    )

    assert any(item.code == "unsupported-bind" and item.level == "error" for item in findings)


def test_privacy_policy_rejects_cloud_model_tags() -> None:
    findings = audit_values(
        {
            "BIND_ADDRESS": "127.0.0.1",
            "CHAT_MODEL": "qwen3:4b-cloud",
            "EMBEDDING_MODEL": "embeddinggemma",
        }
    )

    assert any(item.code == "cloud-model" for item in findings)


def test_privacy_policy_rejects_generation_markers() -> None:
    findings = audit_values(
        {
            "BIND_ADDRESS": "127.0.0.1",
            "CHAT_MODEL": "qwen3:4b",
            "EMBEDDING_MODEL": "embeddinggemma",
            "WEBUI_SECRET_KEY": "GENERATE_WEBUI_SECRET",
        }
    )

    assert any(item.code == "generation-marker" for item in findings)


def test_compose_policy_accepts_internal_chroma_v1_configuration() -> None:
    assert audit_compose(clean_compose()) == []


def test_open_webui_fail_closed_policy_covers_the_complete_compose_set() -> None:
    assert {key for key, _code in WEBUI_FALSE_POLICY} == EXPECTED_FALSE_FLAGS
    assert {key for key, _code in WEBUI_TRUE_POLICY} == EXPECTED_TRUE_FLAGS


@pytest.mark.parametrize(
    ("key", "unsafe_value"),
    [
        *((key, "True") for key in sorted(EXPECTED_FALSE_FLAGS)),
        *((key, "False") for key in sorted(EXPECTED_TRUE_FLAGS)),
    ],
)
def test_compose_policy_rejects_each_unsafe_open_webui_flag(key: str, unsafe_value: str) -> None:
    compose = clean_compose()
    compose["services"]["open-webui"]["environment"][key] = unsafe_value

    findings = audit_compose(compose)

    assert any(key in finding.message for finding in findings)


def test_compose_policy_requires_explicit_auth_setting() -> None:
    compose = clean_compose()
    del compose["services"]["open-webui"]["environment"]["WEBUI_AUTH"]

    assert any(finding.code == "webui-auth-disabled" for finding in audit_compose(compose))


def test_compose_policy_rejects_chroma_exposure_and_legacy_auth() -> None:
    compose = clean_compose()
    chroma = compose["services"]["chroma"]
    chroma["ports"] = ["8000:8000"]
    chroma["environment"]["CHROMA_SERVER_AUTHN_PROVIDER"] = "legacy.Provider"

    codes = {finding.code for finding in audit_compose(compose)}
    assert "chroma-published" in codes
    assert "legacy-chroma-auth" in codes


def test_network_policy_requires_exact_chroma_membership() -> None:
    compose = clean_compose()
    compose["services"]["chroma"]["networks"].append("model-runtime")

    findings = audit_network_isolation(compose, clean_offline_compose())

    assert any(finding.code == "chroma-network-membership" for finding in findings)


def test_network_policy_accepts_complete_offline_gateway_topology() -> None:
    assert audit_network_isolation(clean_compose(), clean_offline_compose()) == []


@pytest.mark.parametrize(
    ("mutation", "expected_code"),
    [
        (
            lambda offline: offline["services"]["ollama"].update(
                {"ports": ["127.0.0.1:11434:11434"]}
            ),
            "offline-app-port-not-reset",
        ),
        (
            lambda offline: offline["services"].pop("offline-loopback-gateway"),
            "offline-gateway-missing",
        ),
        (
            lambda offline: offline["services"]["offline-loopback-gateway"].update(
                {"ports": ["0.0.0.0:3000:8080", "127.0.0.1:11434:11434"]}
            ),
            "offline-gateway-port",
        ),
        (
            lambda offline: offline["services"]["offline-loopback-gateway"]["networks"].update(
                {"unexpected": {}}
            ),
            "offline-gateway-network-membership",
        ),
        (
            lambda offline: offline["networks"]["loopback-ingress"]["driver_opts"].update(
                {"com.docker.network.bridge.enable_ip_masquerade": "true"}
            ),
            "offline-ingress-masquerade-enabled",
        ),
        (
            lambda offline: offline["networks"]["loopback-ingress"]["driver_opts"].update(
                {"com.docker.network.bridge.host_binding_ipv4": "0.0.0.0"}
            ),
            "offline-ingress-host-bind",
        ),
    ],
)
def test_network_policy_rejects_unsafe_offline_gateway_drift(
    mutation: object,
    expected_code: str,
) -> None:
    offline = clean_offline_compose()
    mutation(offline)

    findings = audit_network_isolation(clean_compose(), offline)

    assert any(finding.code == expected_code for finding in findings)


def test_dependency_free_compose_parser_preserves_service_network_lists(
    tmp_path: Path, monkeypatch: object
) -> None:
    source = tmp_path / "compose.yaml"
    source.write_text(
        dedent(
            """
            services:
              ollama:
                networks:
                  - model-runtime
              chroma:
                networks:
                  - rag-private
              open-webui:
                networks:
                  - model-runtime
                  - rag-private
            networks:
              model-runtime:
                driver: bridge
              rag-private:
                driver: bridge
                internal: true
            """
        ).lstrip(),
        encoding="utf-8",
    )
    original_import = builtins.__import__

    def import_without_yaml(
        name: str,
        globals: object = None,
        locals: object = None,
        fromlist: object = (),
        level: int = 0,
    ) -> object:
        if name == "yaml":
            raise ModuleNotFoundError("PyYAML deliberately unavailable")
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", import_without_yaml)

    parsed = load_compose(source)

    assert parsed["services"]["chroma"]["networks"] == ["rag-private"]
    assert parsed["services"]["open-webui"]["networks"] == [
        "model-runtime",
        "rag-private",
    ]
    assert audit_network_isolation(parsed, clean_offline_compose()) == []


def test_dependency_free_parser_preserves_offline_gateway_policy(monkeypatch: object) -> None:
    original_import = builtins.__import__

    def import_without_yaml(
        name: str,
        globals: object = None,
        locals: object = None,
        fromlist: object = (),
        level: int = 0,
    ) -> object:
        if name == "yaml":
            raise ModuleNotFoundError("PyYAML deliberately unavailable")
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", import_without_yaml)

    compose = load_compose(Path(__file__).resolve().parents[2] / "compose.yaml")
    offline = load_compose(Path(__file__).resolve().parents[2] / "compose.offline.yaml")

    assert audit_network_isolation(compose, offline) == []


def test_compose_loader_accepts_official_reset_tag(tmp_path: Path) -> None:
    source = tmp_path / "compose.offline.yaml"
    source.write_text(
        "services:\n  open-webui:\n    ports: !reset []\n",
        encoding="utf-8",
    )

    parsed = load_compose(source)

    assert parsed["services"]["open-webui"]["ports"] == []


def test_project_policy_checks_ignore_rule_without_treating_runtime_env_as_violation(
    tmp_path: Path,
) -> None:
    (tmp_path / ".env.example").write_text(
        "BIND_ADDRESS=127.0.0.1\nCHAT_MODEL=qwen3:4b\nEMBEDDING_MODEL=embeddinggemma\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("PRIVATE_VALUE=runtime-only\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")

    assert (
        audit_project(
            tmp_path,
            compose_data=clean_compose(),
            offline_compose_data=clean_offline_compose(),
        )
        == []
    )


def test_project_policy_rejects_runtime_generation_marker(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_text(
        "BIND_ADDRESS=127.0.0.1\nCHAT_MODEL=qwen3:4b\nEMBEDDING_MODEL=embeddinggemma\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "WEBUI_ADMIN_PASSWORD=GENERATE_ADMIN_PASSWORD\n", encoding="utf-8"
    )
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")

    findings = audit_project(
        tmp_path,
        compose_data=clean_compose(),
        offline_compose_data=clean_offline_compose(),
    )

    assert any(finding.code == "generation-marker" for finding in findings)
