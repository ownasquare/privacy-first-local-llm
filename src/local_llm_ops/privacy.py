"""Static privacy policy checks for local configuration and Compose topology."""

from __future__ import annotations

import ipaddress
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from local_llm_ops.config import ConfigError, load_project_values

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
LEGACY_CHROMA_PREFIXES = (
    "CHROMA_SERVER_AUTHN_",
    "CHROMA_SERVER_AUTHZ_",
    "CHROMA_AUTH_",
)
WEBUI_FALSE_POLICY = (
    ("ENABLE_SIGNUP", "signup-enabled"),
    ("ENABLE_PERSISTENT_CONFIG", "persistent-config-enabled"),
    ("ENABLE_OPENAI_API", "openai-api-enabled"),
    ("ENABLE_OPENAI_API_PASSTHROUGH", "openai-passthrough-enabled"),
    ("ENABLE_DIRECT_CONNECTIONS", "direct-connections-enabled"),
    ("ENABLE_WEB_SEARCH", "web-search-enabled"),
    ("ENABLE_RAG_LOCAL_WEB_FETCH", "rag-web-fetch-enabled"),
    ("ENABLE_GOOGLE_DRIVE_INTEGRATION", "google-drive-enabled"),
    ("ENABLE_USER_WEBHOOKS", "user-webhooks-enabled"),
    ("ENABLE_COMMUNITY_SHARING", "community-sharing-enabled"),
    ("ENABLE_EVALUATION_ARENA_MODELS", "evaluation-arena-enabled"),
    ("ENABLE_ADMIN_CHAT_ACCESS", "admin-chat-access-enabled"),
    ("ENABLE_ADMIN_EXPORT", "admin-export-enabled"),
    ("BYPASS_ADMIN_ACCESS_CONTROL", "admin-access-control-bypassed"),
    ("ENABLE_OTEL", "telemetry-enabled"),
    ("ENABLE_VERSION_UPDATE_CHECK", "version-check-enabled"),
)
WEBUI_TRUE_POLICY = (
    ("WEBUI_AUTH", "webui-auth-disabled"),
    ("ENABLE_LOGIN_FORM", "login-form-disabled"),
    ("ENABLE_OLLAMA_API", "ollama-api-disabled"),
    ("OFFLINE_MODE", "offline-mode-disabled"),
    ("HF_HUB_OFFLINE", "huggingface-offline-disabled"),
    ("SAFE_MODE", "safe-mode-disabled"),
)


@dataclass(frozen=True)
class Finding:
    """A redaction-safe policy finding."""

    code: str
    level: Literal["error", "warning"]
    message: str


def _finding(code: str, message: str, *, level: Literal["error", "warning"] = "error") -> Finding:
    return Finding(code=code, level=level, message=message)


def _is_loopback(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized == "localhost":
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def _is_cloud_model(value: str) -> bool:
    normalized = value.strip().lower()
    tagged_cloud = "-cloud" in normalized or normalized.endswith(":cloud")
    return tagged_cloud or normalized.startswith("cloud/")


def audit_values(
    values: Mapping[str, str], *, reject_generation_markers: bool = True
) -> list[Finding]:
    """Audit host exposure and ensure both configured models are local tags."""

    findings: list[Finding] = []
    if reject_generation_markers and any(
        "GENERATE_" in key or "GENERATE_" in value for key, value in values.items()
    ):
        findings.append(
            _finding(
                "generation-marker",
                "Runtime configuration must not contain generation placeholders",
            )
        )
    bind_address = values.get("BIND_ADDRESS", "")
    if not bind_address:
        findings.append(_finding("missing-bind", "BIND_ADDRESS must be configured explicitly"))
    elif not _is_loopback(bind_address):
        findings.append(_finding("public-bind", "Host services must bind to a loopback address"))

    for key in ("CHAT_MODEL", "EMBEDDING_MODEL"):
        model = values.get(key, "").strip()
        if not model:
            findings.append(_finding("missing-model", f"{key} must name a local Ollama model"))
        elif _is_cloud_model(model):
            findings.append(
                _finding("cloud-model", f"{key} must not use an Ollama cloud model tag")
            )
    return findings


def _environment(service: Mapping[str, Any]) -> dict[str, str]:
    raw = service.get("environment", {})
    if isinstance(raw, Mapping):
        return {str(key): str(value) for key, value in raw.items()}
    if isinstance(raw, list):
        result: dict[str, str] = {}
        for item in raw:
            key, separator, value = str(item).partition("=")
            if separator:
                result[key] = value
        return result
    return {}


def _default_fragment(value: object) -> str:
    normalized = str(value).strip().strip(chr(34)).strip(chr(39)).lower()
    match = re.search(r":-([^}]+)}", normalized)
    return match.group(1).strip().lower() if match else normalized


def _is_true(value: object) -> bool:
    return _default_fragment(value) in TRUE_VALUES


def _is_false(value: object) -> bool:
    return _default_fragment(value) in FALSE_VALUES


def _published_ports_are_loopback(ports: object) -> bool:
    if not isinstance(ports, list) or not ports:
        return False
    for item in ports:
        if isinstance(item, Mapping):
            host_ip = str(item.get("host_ip", ""))
            if not _is_loopback(host_ip):
                return False
            continue
        value = str(item).strip().strip(chr(34)).strip(chr(39))
        if value.startswith("${BIND_ADDRESS:-127.0.0.1}:"):
            continue
        if value.startswith("["):
            closing = value.find("]:")
            if closing < 0 or not _is_loopback(value[1:closing]):
                return False
        else:
            host, separator, _remainder = value.partition(":")
            if not separator or not _is_loopback(host):
                return False
    return True


def _required_boolean(
    findings: list[Finding],
    environment: Mapping[str, str],
    key: str,
    expected: bool,
    code: str,
) -> None:
    value = environment.get(key)
    matches = _is_true(value) if expected else _is_false(value)
    if value is None or not matches:
        state = "enabled" if expected else "disabled"
        findings.append(_finding(code, f"{key} must be explicitly {state}"))


def audit_compose(compose: Mapping[str, Any]) -> list[Finding]:
    """Audit normal or resolved Compose data for local-only invariants."""

    findings: list[Finding] = []
    services_value = compose.get("services", {})
    if not isinstance(services_value, Mapping):
        return [_finding("missing-services", "Compose must define a services mapping")]
    services = services_value

    required_services = ("ollama", "chroma", "open-webui")
    for name in required_services:
        if not isinstance(services.get(name), Mapping):
            findings.append(_finding("missing-service", f"Compose must define the {name} service"))
    if findings:
        return findings

    ollama = services["ollama"]
    chroma = services["chroma"]
    webui = services["open-webui"]

    ollama_environment = _environment(ollama)
    _required_boolean(
        findings,
        ollama_environment,
        "OLLAMA_NO_CLOUD",
        True,
        "ollama-cloud-enabled",
    )
    if not _published_ports_are_loopback(ollama.get("ports")):
        findings.append(_finding("ollama-public-port", "Ollama must publish only on loopback"))

    webui_environment = _environment(webui)
    for key, code in WEBUI_FALSE_POLICY:
        _required_boolean(findings, webui_environment, key, False, code)
    for key, code in WEBUI_TRUE_POLICY:
        _required_boolean(findings, webui_environment, key, True, code)
    if not _published_ports_are_loopback(webui.get("ports")):
        findings.append(_finding("webui-public-port", "Open WebUI must publish only on loopback"))

    chroma_environment = _environment(chroma)
    if chroma.get("ports"):
        findings.append(_finding("chroma-published", "Chroma must not publish a host port"))
    if str(chroma.get("network_mode", "")).strip().lower() == "host":
        findings.append(_finding("chroma-host-network", "Chroma must not use host networking"))
    if _is_true(chroma_environment.get("CHROMA_ALLOW_RESET", "false")):
        findings.append(_finding("chroma-reset-enabled", "Chroma reset must be disabled"))
    legacy_keys = sorted(
        key
        for key in chroma_environment
        if any(key.startswith(prefix) for prefix in LEGACY_CHROMA_PREFIXES)
    )
    if legacy_keys:
        findings.append(
            _finding(
                "legacy-chroma-auth",
                "Legacy Chroma authentication settings are unsupported; keep Chroma internal-only",
            )
        )
    return findings


def audit_network_isolation(
    compose: Mapping[str, Any], offline_compose: Mapping[str, Any]
) -> list[Finding]:
    """Require an always-private RAG network and an offline model override."""

    findings: list[Finding] = []
    networks = compose.get("networks", {})
    if not isinstance(networks, Mapping):
        networks = {}
    rag_private = networks.get("rag-private", {})
    if not isinstance(rag_private, Mapping) or not _is_true(rag_private.get("internal", False)):
        findings.append(
            _finding("rag-network-not-internal", "rag-private must always be an internal network")
        )

    services = compose.get("services", {})
    if isinstance(services, Mapping):
        chroma = services.get("chroma", {})
        chroma_networks = chroma.get("networks", []) if isinstance(chroma, Mapping) else []
        chroma_names = _network_names(chroma_networks)
        if chroma_names != {"rag-private"}:
            findings.append(
                _finding(
                    "chroma-network-membership",
                    "Chroma must join only the internal rag-private network",
                )
            )

        webui = services.get("open-webui", {})
        webui_networks = webui.get("networks", []) if isinstance(webui, Mapping) else []
        if "rag-private" not in _network_names(webui_networks):
            findings.append(
                _finding(
                    "rag-service-network-missing",
                    "open-webui must join the internal rag-private network",
                )
            )

    offline_networks = offline_compose.get("networks", {})
    if not isinstance(offline_networks, Mapping):
        offline_networks = {}
    offline_model = offline_networks.get("model-runtime", {})
    if not isinstance(offline_model, Mapping) or not _is_true(offline_model.get("internal", False)):
        findings.append(
            _finding(
                "offline-model-network-not-internal",
                "compose.offline.yaml must make model-runtime internal after bootstrap",
            )
        )
    return findings


def _network_names(value: object) -> set[str]:
    if isinstance(value, list):
        return {str(item) for item in value}
    if isinstance(value, Mapping):
        return {str(item) for item in value}
    return set()


def _minimal_compose_parse(text: str) -> dict[str, Any]:
    """Parse the small policy-relevant subset when PyYAML is unavailable."""

    services: dict[str, dict[str, Any]] = {}
    networks: dict[str, dict[str, Any]] = {}
    current_service: dict[str, Any] | None = None
    current_network: dict[str, Any] | None = None
    section = ""
    in_services = False
    in_networks = False
    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        stripped = raw_line.strip()
        if indent == 0:
            in_services = stripped == "services:"
            in_networks = stripped == "networks:"
            current_service = None
            current_network = None
            section = ""
            continue
        if in_networks:
            if indent == 2 and stripped.endswith(":"):
                current_network = networks.setdefault(stripped[:-1], {})
            elif indent == 4 and current_network is not None and ":" in stripped:
                key, _, value = stripped.partition(":")
                current_network[key] = value.strip().strip(chr(34)).strip(chr(39))
            continue
        if not in_services:
            continue
        if indent == 2 and stripped.endswith(":"):
            service_name = stripped[:-1]
            current_service = services.setdefault(service_name, {})
            section = ""
            continue
        if current_service is None:
            continue
        if indent == 4 and stripped.endswith(":"):
            section = stripped[:-1]
            if section == "environment":
                current_service[section] = {}
            elif section in {"networks", "ports"}:
                current_service[section] = []
            continue
        if indent == 4 and ":" in stripped:
            key, _, value = stripped.partition(":")
            current_service[key] = value.strip().strip(chr(34)).strip(chr(39))
            section = ""
            continue
        if indent >= 6 and section == "environment" and ":" in stripped:
            key, _, value = stripped.partition(":")
            current_service["environment"][key] = value.strip().strip(chr(34)).strip(chr(39))
        elif indent >= 6 and section == "ports" and stripped.startswith("-"):
            current_service["ports"].append(stripped[1:].strip().strip(chr(34)).strip(chr(39)))
        elif indent >= 6 and section == "networks" and stripped.startswith("-"):
            current_service["networks"].append(stripped[1:].strip().strip(chr(34)).strip(chr(39)))
    return {"services": services, "networks": networks}


def load_compose(path: Path) -> dict[str, Any]:
    """Load Compose YAML, with a dependency-free policy subset fallback."""

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Unable to read Compose file: {path}") from exc
    try:
        import yaml
    except ModuleNotFoundError:
        return _minimal_compose_parse(text)
    try:
        payload = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError("Compose YAML is invalid") from exc
    if not isinstance(payload, dict):
        raise ConfigError("Compose YAML must contain a mapping")
    return payload


def _env_is_ignored(root: Path) -> bool:
    path = root / ".gitignore"
    if not path.is_file():
        return False
    patterns = {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    return bool(patterns.intersection({".env", "/.env", ".env*", "/.env*"}))


def _env_is_tracked(root: Path) -> bool:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--error-unmatch", ".env"],
            check=False,
            capture_output=True,
            text=False,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def audit_project(
    root: Path,
    *,
    compose_data: Mapping[str, Any] | None = None,
    offline_compose_data: Mapping[str, Any] | None = None,
) -> list[Finding]:
    """Run the complete static privacy policy without exposing secret values."""

    root = root.resolve()
    try:
        values = load_project_values(root)
    except ConfigError:
        return [_finding("invalid-config", "Local configuration could not be validated")]

    findings = audit_values(values, reject_generation_markers=False)
    runtime_env = root / ".env"
    if runtime_env.is_file():
        try:
            runtime_text = runtime_env.read_text(encoding="utf-8")
        except OSError:
            return [_finding("invalid-config", "Local configuration could not be validated")]
        if "GENERATE_" in runtime_text:
            findings.append(
                _finding(
                    "generation-marker",
                    "Runtime configuration must not contain generation placeholders",
                )
            )
    try:
        compose = compose_data if compose_data is not None else load_compose(root / "compose.yaml")
        offline_compose = (
            offline_compose_data
            if offline_compose_data is not None
            else load_compose(root / "compose.offline.yaml")
        )
    except ConfigError:
        findings.append(_finding("invalid-compose", "Compose configuration could not be validated"))
    else:
        findings.extend(audit_compose(compose))
        findings.extend(audit_network_isolation(compose, offline_compose))

    if not _env_is_ignored(root):
        findings.append(_finding("env-not-ignored", "The private .env file must be ignored by Git"))
    if _env_is_tracked(root):
        findings.append(_finding("env-committed", "The private .env file must not be tracked"))
    return findings
