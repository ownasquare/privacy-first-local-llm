from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(name: str) -> dict:
    parsed = yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    return parsed


def test_images_are_version_pinned_and_client_server_versions_match() -> None:
    text = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert "ollama/ollama:0.32.1" in text
    assert "ghcr.io/open-webui/open-webui:v0.10.2" in text
    assert "chromadb/chroma:1.5.9" in text
    assert "image: ollama/ollama:latest" not in text
    assert "image: chromadb/chroma:latest" not in text
    assert "open-webui/open-webui:main" not in text


def test_only_loopback_services_are_published() -> None:
    compose = load_yaml("compose.yaml")
    services = compose["services"]
    assert services["open-webui"]["ports"] == [
        "${BIND_ADDRESS:-127.0.0.1}:${WEBUI_PORT:-3000}:8080"
    ]
    assert services["ollama"]["ports"] == ["${BIND_ADDRESS:-127.0.0.1}:${OLLAMA_PORT:-11434}:11434"]
    assert "ports" not in services["chroma"]


def test_chroma_uses_current_v1_server_contract() -> None:
    env = load_yaml("compose.yaml")["services"]["chroma"]["environment"]
    assert env["CHROMA_PERSIST_PATH"] == "/data"
    assert env["CHROMA_ALLOW_RESET"] == "false"
    assert env["CHROMA_PORT"] == "8000"
    assert env["CHROMA_SQLITEDB__HASH_TYPE"] == "sha256"
    for legacy in (
        "IS_PERSISTENT",
        "PERSIST_DIRECTORY",
        "ANONYMIZED_TELEMETRY",
        "CHROMA_SERVER_AUTHN_PROVIDER",
    ):
        assert legacy not in env


def test_open_webui_uses_native_local_rag() -> None:
    env = load_yaml("compose.yaml")["services"]["open-webui"]["environment"]
    assert env["VECTOR_DB"] == "chroma"
    assert env["CHROMA_HTTP_HOST"] == "chroma"
    assert env["CHROMA_HTTP_PORT"] == "8000"
    assert env["RAG_EMBEDDING_ENGINE"] == "ollama"
    assert env["RAG_EMBEDDING_MODEL"] == "${EMBEDDING_MODEL:-embeddinggemma}"
    assert env["RAG_OLLAMA_BASE_URL"] == "http://ollama:11434"
    assert env["ENABLE_RAG_HYBRID_SEARCH"] == "True"
    assert env["RAG_EMBEDDING_CONCURRENT_REQUESTS"] == "1"


def test_privacy_sensitive_open_webui_features_are_fail_closed() -> None:
    env = load_yaml("compose.yaml")["services"]["open-webui"]["environment"]
    expected = {
        "WEBUI_AUTH": "True",
        "ENABLE_SIGNUP": "False",
        "ENABLE_PERSISTENT_CONFIG": "False",
        "ENABLE_OPENAI_API": "False",
        "ENABLE_OPENAI_API_PASSTHROUGH": "False",
        "ENABLE_DIRECT_CONNECTIONS": "False",
        "ENABLE_WEB_SEARCH": "False",
        "ENABLE_RAG_LOCAL_WEB_FETCH": "False",
        "ENABLE_USER_WEBHOOKS": "False",
        "ENABLE_COMMUNITY_SHARING": "False",
        "ENABLE_ADMIN_CHAT_ACCESS": "False",
        "ENABLE_ADMIN_EXPORT": "False",
        "ENABLE_OTEL": "False",
        "OFFLINE_MODE": "True",
        "ENABLE_VERSION_UPDATE_CHECK": "False",
    }
    for key, value in expected.items():
        assert env[key] == value


def test_ollama_cloud_is_disabled_and_models_are_local_tags() -> None:
    compose = load_yaml("compose.yaml")
    ollama_env = compose["services"]["ollama"]["environment"]
    assert ollama_env["OLLAMA_NO_CLOUD"] == "1"
    assert ollama_env["OLLAMA_MAX_LOADED_MODELS"] == "1"
    assert ollama_env["OLLAMA_NUM_PARALLEL"] == "1"
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "CHAT_MODEL=qwen3:4b" in example
    assert "EMBEDDING_MODEL=embeddinggemma" in example
    assert "-cloud" not in example


def test_bootstrap_models_are_separate_one_shot_services() -> None:
    services = load_yaml("compose.yaml")["services"]
    for name, variable in (
        ("pull-chat-model", "${CHAT_MODEL:-qwen3:4b}"),
        ("pull-embedding-model", "${EMBEDDING_MODEL:-embeddinggemma}"),
    ):
        service = services[name]
        assert service["profiles"] == ["bootstrap"]
        assert service["restart"] == "no"
        assert service["entrypoint"] == ["ollama"]
        assert service["command"] == ["pull", variable]


def test_offline_override_removes_container_egress() -> None:
    offline = load_yaml("compose.offline.yaml")
    assert offline["networks"]["model-runtime"]["internal"] is True


def test_chroma_network_is_always_internal_and_segmented() -> None:
    compose = load_yaml("compose.yaml")
    assert compose["networks"]["rag-private"]["internal"] is True
    assert compose["services"]["chroma"]["networks"] == ["rag-private"]
    assert set(compose["services"]["open-webui"]["networks"]) == {
        "model-runtime",
        "rag-private",
    }


def test_native_host_override_keeps_local_endpoint_explicit() -> None:
    host = load_yaml("compose.host-ollama.yaml")
    env = host["services"]["open-webui"]["environment"]
    assert set(env.values()) == {"http://host.docker.internal:11434"}
    assert host["services"]["open-webui"]["extra_hosts"] == ["host.docker.internal:host-gateway"]


def test_native_host_verifier_never_depends_on_container_ollama() -> None:
    host = load_yaml("compose.host-ollama.yaml")
    verifier = host["services"]["verifier-host"]
    assert verifier["profiles"] == ["verify-host"]
    assert verifier["environment"]["OLLAMA_URL"] == "http://host.docker.internal:11434"
    assert "ollama" not in verifier["depends_on"]
    assert set(verifier["depends_on"]) == {"chroma", "open-webui"}
    assert set(verifier["networks"]) == {"model-runtime", "rag-private"}


def test_base_stack_does_not_add_a_host_gateway_alias() -> None:
    services = load_yaml("compose.yaml")["services"]
    assert "extra_hosts" not in services["open-webui"]


def test_offline_and_host_verification_make_contracts_are_explicit() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    offline = next(line for line in makefile.splitlines() if "up -d --wait --pull never" in line)
    assert "compose.offline.yaml" in offline
    assert "--profile container-ollama" in offline
    host_verify = next(
        line for line in makefile.splitlines() if "run --rm --build verifier-host" in line
    )
    assert "compose.host-ollama.yaml" in host_verify
    assert "--profile verify-host" in host_verify


def test_live_verifier_is_opt_in_and_redacted_by_contract() -> None:
    compose = load_yaml("compose.yaml")
    verifier = compose["services"]["verifier"]
    assert verifier["profiles"] == ["verify"]
    assert verifier["security_opt"] == ["no-new-privileges:true"]
    script = (ROOT / "tests/runtime/verify_stack.py").read_text(encoding="utf-8")
    assert "not Open WebUI black-box citation proof" in script
    assert "prompts and document bodies were not written" in script
