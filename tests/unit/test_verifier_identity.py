from __future__ import annotations

from pathlib import Path

import pytest

from local_llm_ops.verifier_identity import (
    VERIFIER_INPUTS,
    VerifierIdentityError,
    verifier_source_sha256,
)


def write_verifier_inputs(root: Path) -> None:
    for index, relative in enumerate(VERIFIER_INPUTS):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"input-{index}\n".encode())


def test_verifier_identity_is_deterministic_and_content_bound(tmp_path: Path) -> None:
    write_verifier_inputs(tmp_path)
    baseline = verifier_source_sha256(tmp_path)

    assert len(baseline) == 64
    assert set(baseline) <= set("0123456789abcdef")
    assert verifier_source_sha256(tmp_path) == baseline

    for relative in VERIFIER_INPUTS:
        path = tmp_path / relative
        original = path.read_bytes()
        path.write_bytes(original + b"changed\n")
        assert verifier_source_sha256(tmp_path) != baseline
        path.write_bytes(original)


def test_verifier_identity_fails_redacted_when_an_input_is_missing(
    tmp_path: Path,
    capsys: object,
) -> None:
    write_verifier_inputs(tmp_path)
    (tmp_path / VERIFIER_INPUTS[-1]).unlink()

    with pytest.raises(VerifierIdentityError, match="inputs are unavailable"):
        verifier_source_sha256(tmp_path)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
