from __future__ import annotations

from src.core.config import parse_dotenv


def test_parse_dotenv() -> None:
    CONFIG = parse_dotenv()
    assert CONFIG.ENV.value == "local_test"
