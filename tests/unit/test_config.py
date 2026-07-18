from decimal import Decimal
from pathlib import Path

import pytest

from local_llm_ops.config import ConfigError, get_decimal, get_int, load_dotenv


def test_load_dotenv_parses_comments_quotes_and_embedded_equals(tmp_path: Path) -> None:
    source = tmp_path / ".env.example"
    source.write_text(
        "# local-only defaults\n"
        "CHAT_MODEL='qwen3:4b'\n"
        'BIND_ADDRESS="127.0.0.1"\n'
        "TOKEN_LABEL=local=value\n",
        encoding="utf-8",
    )

    assert load_dotenv(source) == {
        "CHAT_MODEL": "qwen3:4b",
        "BIND_ADDRESS": "127.0.0.1",
        "TOKEN_LABEL": "local=value",
    }


@pytest.mark.parametrize(
    "line",
    [
        "NOT_AN_ASSIGNMENT",
        "=missing-key",
        "BAD-KEY=value",
        "DUPLICATE=one\nDUPLICATE=two",
        'UNFINISHED="quote',
    ],
)
def test_load_dotenv_rejects_ambiguous_input(tmp_path: Path, line: str) -> None:
    source = tmp_path / ".env"
    source.write_text(f"{line}\n", encoding="utf-8")

    with pytest.raises(ConfigError):
        load_dotenv(source)


def test_numeric_accessors_are_strict_and_bounded() -> None:
    values = {"PORT": "11434", "RATE": "0.30"}
    assert get_int(values, "PORT", minimum=1, maximum=65535) == 11434
    assert get_decimal(values, "RATE", minimum=Decimal("0")) == Decimal("0.30")

    with pytest.raises(ConfigError, match="PORT"):
        get_int({"PORT": "0"}, "PORT", minimum=1)
    with pytest.raises(ConfigError, match="RATE"):
        get_decimal({"RATE": "NaN"}, "RATE")
