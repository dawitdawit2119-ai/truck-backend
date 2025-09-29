from __future__ import annotations

from typing import Iterator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.constants import UserType
from src.main import app
from src.model.shipper import Shipper


class _FakeDynamo:
    def __init__(self) -> None:
        self._store: dict[tuple[str, str], dict[str, dict[str, str]]] = {}

    @staticmethod
    def _ser(value: object) -> dict[str, str]:
        if isinstance(value, int):
            return {"N": str(value)}
        return {"S": str(value)}

    def get_item_raw(self, table: str, key: dict[str, object]) -> dict[str, dict[str, str]] | None:
        account = str(key.get("account"))
        return self._store.get((table, account))

    def put_item_raw(self, table: str, item: dict[str, object]) -> None:
        account = str(item.get("account"))
        self._store[(table, account)] = {k: self._ser(v) for k, v in item.items()}

    def update_item_raw(self, table: str, key: dict[str, object], attributes: dict[str, object]) -> None:
        account = str(key.get("account"))
        existing = self._store.get((table, account), {"account": self._ser(account)})
        for k, v in attributes.items():
            existing[k] = self._ser(v)
        self._store[(table, account)] = existing


@pytest.fixture(autouse=True)
def fake_dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator[_FakeDynamo]:
    # Patch the shared dynamodb client used by the app with a fake that supports *raw helpers
    from src.clients import dynamodb as ddb_mod

    fake = _FakeDynamo()
    monkeypatch.setattr(ddb_mod, "_client", None, raising=False)
    monkeypatch.setattr(ddb_mod, "client", lambda: fake)
    # Ensure a non-empty table name is configured for tests
    from src.core import config as cfg

    monkeypatch.setattr(cfg.CONFIG, "AUTH_BLOCKLIST_TABLE", "account-blocks-test", raising=False)
    yield fake


test_client = TestClient(app)


def _send_code(email: str = "test@example.com", user_type: UserType = UserType.Shipper) -> int:
    resp = test_client.post(
        "/api/v1/auth/sendVerificationCode",
        json={"email": email, "codeType": 2, "userType": user_type.value},
    )
    return resp.status_code


def test_send_verification_code_blocks_on_25th_request(
    base_shippers: tuple[Shipper, ...],
    mock_send_email: Iterator[MagicMock],
) -> None:
    # Make 24 successful requests
    for _ in range(24):
        assert _send_code() in (200, 404, 409)

    # 25th hit should block
    status = _send_code()
    assert status == 429

    # Further requests remain blocked
    assert _send_code() == 429
