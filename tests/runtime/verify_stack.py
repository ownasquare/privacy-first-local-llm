"""Opt-in live verification for the local Ollama, Chroma, and Open WebUI stack."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import chromadb

DEFAULT_CHAT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
REASONING_TAGS = ("<think>", "</think>", "<thinking>", "</thinking>")


def request_json(
    url: str, payload: dict[str, Any] | None = None, timeout: float = 30
) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"} if body else {},
        method="POST" if body else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        parsed = json.loads(response.read().decode("utf-8"))
    if not isinstance(parsed, dict):
        raise AssertionError(f"Expected an object response from {url}")
    return parsed


def wait_for_json(url: str, attempts: int = 24) -> dict[str, Any]:
    delay = 0.5
    for attempt in range(attempts):
        try:
            return request_json(url, timeout=5)
        except (OSError, ValueError, urllib.error.URLError):
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 1.5, 5)
    raise AssertionError("Unreachable wait loop")


def validate_embedding(response: dict[str, Any]) -> list[float]:
    embeddings = response.get("embeddings")
    if not isinstance(embeddings, list) or not embeddings or not isinstance(embeddings[0], list):
        raise AssertionError("Embedding response did not contain a vector")
    vector = embeddings[0]
    if not vector or not all(isinstance(value, int | float) for value in vector):
        raise AssertionError("Embedding vector was empty or non-numeric")
    return [float(value) for value in vector]


def main() -> int:
    ollama_url = os.environ.get("OLLAMA_URL", "http://ollama:11434").rstrip("/")
    open_webui_url = os.environ.get("OPEN_WEBUI_URL", "http://open-webui:8080").rstrip("/")
    chroma_host = os.environ.get("CHROMA_HOST", "chroma")
    chroma_port = int(os.environ.get("CHROMA_PORT", "8000"))
    chat_model = os.environ.get("CHAT_MODEL", DEFAULT_CHAT_MODEL)
    embedding_model = os.environ.get("EMBEDDING_MODEL", "embeddinggemma")
    verification_mode = os.environ.get("VERIFICATION_MODE", "online")
    if verification_mode not in {"online", "offline", "native-host"}:
        raise AssertionError("VERIFICATION_MODE must identify a supported runtime boundary")
    artifact_path = Path(os.environ.get("ARTIFACT_PATH", "/artifacts/runtime-verification.json"))

    started = time.monotonic()
    wait_for_json(f"{ollama_url}/api/version")
    wait_for_json(f"{open_webui_url}/health")

    tags = request_json(f"{ollama_url}/api/tags")
    installed = {item.get("name") for item in tags.get("models", []) if isinstance(item, dict)}
    if not any(
        (name and name.startswith(f"{chat_model}:")) or name == chat_model for name in installed
    ):
        raise AssertionError(f"Chat model is not installed: {chat_model}")
    if not any(
        (name and name.startswith(f"{embedding_model}:")) or name == embedding_model
        for name in installed
    ):
        raise AssertionError(f"Embedding model is not installed: {embedding_model}")

    embedding_response = request_json(
        f"{ollama_url}/api/embed",
        {"model": embedding_model, "input": ["local retrieval verification"]},
        timeout=120,
    )
    vector = validate_embedding(embedding_response)

    generation = request_json(
        f"{ollama_url}/api/chat",
        {
            "model": chat_model,
            "messages": [{"role": "user", "content": "Reply with exactly LOCAL_OK"}],
            "stream": False,
            "think": False,
            "options": {"temperature": 0},
        },
        timeout=180,
    )
    message = generation.get("message")
    if not isinstance(message, dict):
        raise AssertionError("Local generation did not return an assistant message")
    content = message.get("content", "")
    if not isinstance(content, str):
        raise AssertionError("Local generation returned invalid assistant content")
    if "LOCAL_OK" not in content:
        raise AssertionError("Local generation did not return the required marker")
    thinking = message.get("thinking")
    if thinking is not None and thinking != "":
        raise AssertionError("Selected chat model returned a structured reasoning trace")
    folded_content = content.casefold()
    if any(tag in folded_content for tag in REASONING_TAGS):
        raise AssertionError("Selected chat model returned tagged reasoning content")

    client = chromadb.HttpClient(host=chroma_host, port=chroma_port)
    collection_name = f"runtime-verification-{uuid.uuid4().hex}"
    document = "Local RAG verification fact: heliotrope-7291."
    collection = client.create_collection(name=collection_name)
    try:
        collection.add(ids=["fact-1"], embeddings=[vector], documents=[document])
        result = collection.query(query_embeddings=[vector], n_results=1)
        documents = result.get("documents") or []
        if not documents or not documents[0] or document not in documents[0]:
            raise AssertionError("Chroma did not return the inserted local document")
    finally:
        client.delete_collection(collection_name)

    artifact = {
        "schema_version": 1,
        "verified_at": datetime.now(UTC).isoformat(),
        "mode": verification_mode,
        "scope": "live local component proof; not Open WebUI black-box citation proof",
        "services": {"ollama": "pass", "chroma": "pass", "open_webui_health": "pass"},
        "models": {"chat": chat_model, "embedding": embedding_model},
        "embedding_dimension": len(vector),
        "generation_metrics": {
            "prompt_tokens": generation.get("prompt_eval_count"),
            "output_tokens": generation.get("eval_count"),
            "total_duration_ns": generation.get("total_duration"),
            "reasoning_output": "absent",
        },
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    print(
        "Runtime verification passed; prompts and document bodies were not written to the artifact."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
