"""Deterministic source identity for the cached runtime verifier image."""

from __future__ import annotations

import hashlib
import sys
from collections.abc import Sequence
from pathlib import Path

VERIFIER_INPUTS = (
    "tests/runtime/Dockerfile",
    "tests/runtime/requirements.txt",
    "tests/runtime/verify_stack.py",
)


class VerifierIdentityError(RuntimeError):
    """Raised when the verifier source identity cannot be calculated safely."""


def verifier_source_sha256(root: Path) -> str:
    """Hash each verifier input path and raw content with unambiguous framing."""

    digest = hashlib.sha256()
    for relative in VERIFIER_INPUTS:
        name = relative.encode("utf-8")
        try:
            content = (root / relative).read_bytes()
        except OSError as exc:
            raise VerifierIdentityError("Verifier identity inputs are unavailable") from exc
        digest.update(len(name).to_bytes(8, "big"))
        digest.update(name)
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def _default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def main(arguments: Sequence[str] | None = None) -> int:
    """Print only the verifier source digest for Make orchestration."""

    if tuple(sys.argv[1:] if arguments is None else arguments):
        print("error: verifier identity accepts no arguments", file=sys.stderr)
        return 2
    try:
        identity = verifier_source_sha256(_default_root())
    except VerifierIdentityError:
        print("error: verifier identity inputs are unavailable", file=sys.stderr)
        return 2
    print(identity)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
