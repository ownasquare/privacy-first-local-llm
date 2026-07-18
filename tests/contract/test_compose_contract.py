from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


class ComposeLoader(yaml.SafeLoader):
    """Safe loader that understands Compose's sequence-reset tag."""


def _construct_reset(loader: ComposeLoader, node: yaml.Node) -> object:
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return loader.construct_scalar(node)


ComposeLoader.add_constructor("!reset", _construct_reset)


def load_yaml(name: str) -> dict:
    parsed = yaml.load((ROOT / name).read_text(encoding="utf-8"), Loader=ComposeLoader)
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


def test_chroma_healthcheck_uses_only_pinned_image_runtime_tools() -> None:
    healthcheck = load_yaml("compose.yaml")["services"]["chroma"]["healthcheck"]["test"]
    assert healthcheck[:3] == ["CMD", "/bin/bash", "-ec"]
    assert "/dev/tcp/127.0.0.1/8000" in healthcheck[3]
    assert "/api/v2/heartbeat" in healthcheck[3]
    assert "$$status" in healthcheck[3]
    assert "curl" not in healthcheck[3]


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


def test_open_webui_mounts_the_product_home_read_only() -> None:
    service = load_yaml("compose.yaml")["services"]["open-webui"]
    assert service["volumes"] == [
        "./data/open-webui:/app/backend/data",
        "./ui/workbench:/app/backend/open_webui/static/workbench:ro",
    ]


def test_open_webui_defaults_are_task_oriented_and_quiet() -> None:
    env = load_yaml("compose.yaml")["services"]["open-webui"]["environment"]
    assert env["WEBUI_NAME"] == "Private Workbench"
    assert env["DEFAULT_PINNED_MODELS"] == "${CHAT_MODEL:-qwen3:4b-instruct-2507-q4_K_M}"
    assert env["DEFAULT_LOCALE"] == "en"
    suggestions = json.loads(env["DEFAULT_PROMPT_SUGGESTIONS"])
    assert [item["title"] for item in suggestions] == [
        ["Review", "a document"],
        ["Compare", "sources"],
        ["Turn notes", "into a plan"],
        ["Improve", "a draft"],
    ]
    assert all(set(item) == {"title", "content"} for item in suggestions)
    for key in (
        "ENABLE_ADMIN_ANALYTICS",
        "ENABLE_AUTOMATIONS",
        "ENABLE_CALENDAR",
        "ENABLE_CHANNELS",
        "ENABLE_CODE_EXECUTION",
        "ENABLE_CODE_INTERPRETER",
        "ENABLE_EASTER_EGGS",
        "ENABLE_MEMORIES",
        "ENABLE_MEMORY_SYSTEM_CONTEXT",
        "ENABLE_MESSAGE_RATING",
        "ENABLE_NOTES",
        "ENABLE_USER_STATUS",
        "USER_PERMISSIONS_CHAT_CALL",
        "USER_PERMISSIONS_CHAT_STT",
        "USER_PERMISSIONS_CHAT_TTS",
    ):
        assert env[key] == "False"


def test_privacy_sensitive_open_webui_features_are_fail_closed() -> None:
    env = load_yaml("compose.yaml")["services"]["open-webui"]["environment"]
    expected = {
        "WEBUI_AUTH": "True",
        "ENABLE_SIGNUP": "False",
        "ENABLE_PERSISTENT_CONFIG": "False",
        "DEFAULT_MODELS": "${CHAT_MODEL:-qwen3:4b-instruct-2507-q4_K_M}",
        "ENABLE_OPENAI_API": "False",
        "ENABLE_OPENAI_API_PASSTHROUGH": "False",
        "ENABLE_DIRECT_CONNECTIONS": "False",
        "ENABLE_WEB_SEARCH": "False",
        "ENABLE_RAG_LOCAL_WEB_FETCH": "False",
        "ENABLE_USER_WEBHOOKS": "False",
        "ENABLE_COMMUNITY_SHARING": "False",
        "ENABLE_TITLE_GENERATION": "False",
        "ENABLE_TAGS_GENERATION": "False",
        "ENABLE_FOLLOW_UP_GENERATION": "False",
        "ENABLE_SEARCH_QUERY_GENERATION": "False",
        "ENABLE_RETRIEVAL_QUERY_GENERATION": "False",
        "ENABLE_AUTOCOMPLETE_GENERATION": "False",
        "ENABLE_ADMIN_CHAT_ACCESS": "False",
        "ENABLE_ADMIN_EXPORT": "False",
        "BYPASS_ADMIN_ACCESS_CONTROL": "False",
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
    assert "CHAT_MODEL=qwen3:4b-instruct-2507-q4_K_M" in example
    assert "EMBEDDING_MODEL=embeddinggemma" in example
    assert "-cloud" not in example


def test_bootstrap_models_are_separate_one_shot_services() -> None:
    services = load_yaml("compose.yaml")["services"]
    for name, variable in (
        (
            "pull-chat-model",
            "${CHAT_MODEL:-qwen3:4b-instruct-2507-q4_K_M}",
        ),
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
    verifier_env = offline["services"]["verifier"]["environment"]
    assert verifier_env["VERIFICATION_MODE"] == "offline"
    assert verifier_env["ARTIFACT_PATH"] == "/artifacts/runtime-verification-offline.json"


def test_offline_gateway_is_the_only_loopback_publisher() -> None:
    offline_text = (ROOT / "compose.offline.yaml").read_text(encoding="utf-8")
    offline = load_yaml("compose.offline.yaml")
    services = offline["services"]
    gateway = services["offline-loopback-gateway"]

    assert offline_text.count("ports: !reset []") == 2
    assert services["ollama"]["ports"] == []
    assert services["open-webui"]["ports"] == []
    assert gateway["image"] == "${OPEN_WEBUI_IMAGE:-ghcr.io/open-webui/open-webui:v0.10.2}"
    assert gateway["pull_policy"] == "never"
    assert gateway["entrypoint"] == ["python3", "/opt/local-llm/offline_gateway.py"]
    assert gateway["healthcheck"]["test"] == [
        "CMD",
        "python3",
        "/opt/local-llm/offline_gateway.py",
        "--check",
    ]
    assert gateway["ports"] == [
        "127.0.0.1:${WEBUI_PORT:-3000}:8080",
        "127.0.0.1:${OLLAMA_PORT:-11434}:11434",
    ]
    assert gateway["volumes"] == [
        "./src/local_llm_ops/offline_gateway.py:/opt/local-llm/offline_gateway.py:ro"
    ]
    assert gateway["read_only"] is True
    assert gateway["cap_drop"] == ["ALL"]
    assert gateway["pids_limit"] == 64
    assert gateway["deploy"]["resources"]["limits"]["pids"] == 64
    assert gateway["security_opt"] == ["no-new-privileges=true"]

    gateway_networks = gateway["networks"]
    assert set(gateway_networks) == {"model-runtime", "loopback-ingress"}
    assert gateway_networks["loopback-ingress"]["gw_priority"] == 1
    assert all(
        "loopback-ingress" not in (service.get("networks") or {})
        for name, service in services.items()
        if name != "offline-loopback-gateway"
    )


def test_offline_ingress_bridge_disables_masquerading() -> None:
    ingress = load_yaml("compose.offline.yaml")["networks"]["loopback-ingress"]
    assert ingress["driver"] == "bridge"
    assert ingress["driver_opts"] == {
        "com.docker.network.bridge.enable_ip_masquerade": "false",
        "com.docker.network.bridge.host_binding_ipv4": "127.0.0.1",
    }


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
    offline_verify = next(
        line for line in makefile.splitlines() if "--exit-code-from verifier" in line
    )
    assert "compose.offline.yaml" in offline_verify
    assert "--profile verify" in offline_verify
    assert "--no-deps" in offline_verify
    assert "--no-build" in offline_verify
    assert "--pull never" in offline_verify
    assert "--abort-on-container-exit" in offline_verify
    assert "$(VERIFIER_IDENTITY)" in makefile
    assert "$(VERIFIER_IMAGE_REPOSITORY):source-$$source_sha" in makefile
    assert "io.local-llm.verifier-source-sha256" in makefile
    assert "privacy-first-local-llm-verifier:local" not in makefile


def test_offline_make_contract_probes_both_boundaries_and_cleans_gateway() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "verify-offline: init verify-offline-identity verify-offline-egress" in makefile
    assert "verify-offline-identity:" in makefile
    assert "for service in open-webui offline-loopback-gateway" in makefile
    assert "http://1.1.1.1/cdn-cgi/trace" in makefile
    down_line = next(line for line in makefile.splitlines() if " down --remove-orphans" in line)
    assert "compose.offline.yaml" in down_line


def test_start_targets_remove_stale_mode_specific_services() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    lines = makefile.splitlines()
    targets = ("bootstrap", "up", "up-host", "up-offline", "up-nvidia", "up-amd")
    for target in targets:
        start = next(index for index, line in enumerate(lines) if line.startswith(f"{target}:"))
        command = next(line for line in lines[start + 1 :] if " up -d --wait" in line)
        assert "--remove-orphans" in command


def test_live_verifier_is_opt_in_and_redacted_by_contract() -> None:
    compose = load_yaml("compose.yaml")
    verifier = compose["services"]["verifier"]
    assert verifier["image"] == "${VERIFIER_IMAGE:-privacy-first-local-llm-verifier:source-unbound}"
    assert verifier["build"]["args"] == {
        "VERIFIER_SOURCE_SHA256": "${VERIFIER_SOURCE_SHA256:-unbound}"
    }
    assert verifier["environment"]["VERIFICATION_MODE"] == "online"
    host = load_yaml("compose.host-ollama.yaml")
    assert host["services"]["verifier-host"]["image"] == verifier["image"]
    assert host["services"]["verifier-host"]["build"]["args"] == verifier["build"]["args"]
    assert host["services"]["verifier-host"]["environment"]["VERIFICATION_MODE"] == "native-host"
    assert verifier["profiles"] == ["verify"]
    assert verifier["security_opt"] == ["no-new-privileges=true"]
    script = (ROOT / "tests/runtime/verify_stack.py").read_text(encoding="utf-8")
    assert "not Open WebUI black-box citation proof" in script
    assert "prompts and document bodies were not written" in script
    dockerfile = (ROOT / "tests/runtime/Dockerfile").read_text(encoding="utf-8")
    assert "ARG VERIFIER_SOURCE_SHA256" in dockerfile
    assert "io.local-llm.verifier-source-sha256" in dockerfile
    assert '"think": False' in script
    assert 'message.get("thinking")' in script
    assert '"reasoning_output": "absent"' in script


def test_every_supported_start_provisions_private_chat_model_access() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    lines = makefile.splitlines()

    for target in ("up", "up-host", "up-offline", "up-nvidia", "up-amd"):
        start = next(index for index, line in enumerate(lines) if line.startswith(f"{target}:"))
        end = next(
            (
                index
                for index in range(start + 1, len(lines))
                if lines[index] and not lines[index][0].isspace()
            ),
            len(lines),
        )
        block = lines[start:end]
        compose_index = next(index for index, line in enumerate(block) if "up -d --wait" in line)
        provision_index = block.index("\t$(CLI) provision-models")
        assert provision_index > compose_index
