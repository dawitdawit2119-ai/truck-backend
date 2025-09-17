from __future__ import annotations

from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from src.clients import dynamodb
from src.core.security import hash_token
from src.main import app
from src.routers.auth import sign_token


class _FakeDynamoBoth:
    def __init__(self) -> None:
        # refresh tokens table: key (pk, rk) -> item map with DynamoDB-typed values
        self.refresh: dict[tuple[str, str], dict[str, dict[str, str]]] = {}
        # blocklist / raw tables: key (table, account) -> item map with DynamoDB-typed values
        self.raw: dict[tuple[str, str], dict[str, dict[str, str]]] = {}

    @staticmethod
    def _ser(value: object) -> dict[str, str]:
        if isinstance(value, int):
            return {"N": str(value)}
        return {"S": str(value)}

    # ---- refresh token table methods (hash+range) ----
    def get_item(self, hash_key: str, range_key: str) -> dict[str, dict[str, str]] | None:
        return self.refresh.get((hash_key, range_key))

    def update_item(self, hash_key: str, range_key: str, attributes: dict[str, object]) -> None:
        cur = self.refresh.get((hash_key, range_key), {})
        for k, v in attributes.items():
            cur[k] = self._ser(v)
        self.refresh[(hash_key, range_key)] = cur

    def put_item(self, hash_key: str, range_key: str, attributes: dict[str, object]) -> None:
        item = {k: self._ser(v) for k, v in attributes.items()}
        self.refresh[(hash_key, range_key)] = item

    def delete_item(self, hash_key: str, range_key: str) -> None:  # pragma: no cover - not used here
        self.refresh.pop((hash_key, range_key), None)

    # ---- generic raw helpers for blocklist table ----
    def get_item_raw(self, table: str, key: dict[str, object]) -> dict[str, dict[str, str]] | None:
        account = str(key.get("account"))
        return self.raw.get((table, account))

    def put_item_raw(self, table: str, item: dict[str, object]) -> None:
        account = str(item.get("account"))
        self.raw[(table, account)] = {k: self._ser(v) for k, v in item.items()}

    def update_item_raw(self, table: str, key: dict[str, object], attributes: dict[str, object]) -> None:
        account = str(key.get("account"))
        cur = self.raw.get((table, account), {"account": self._ser(account)})
        for k, v in attributes.items():
            cur[k] = self._ser(v)
        self.raw[(table, account)] = cur


@pytest.fixture(autouse=True)
def fake_ddb_refresh_and_block(monkeypatch: pytest.MonkeyPatch) -> Iterator[_FakeDynamoBoth]:
    # Patch the shared dynamodb client to our fake
    fake = _FakeDynamoBoth()
    monkeypatch.setattr(dynamodb, "_client", None, raising=False)
    monkeypatch.setattr(dynamodb, "client", lambda: fake)
    # Ensure blocklist table name is non-empty
    from src.core import config as cfg

    monkeypatch.setattr(cfg.CONFIG, "AUTH_BLOCKLIST_TABLE", "account-blocks-test", raising=False)
    yield fake


client = TestClient(app)


def test_refresh_rate_blocks_on_25th_request(monkeypatch: pytest.MonkeyPatch) -> None:
    # Seed refresh token record for id=1,user_type=shipper, deviceId=dev
    pk = "shipper#1"
    rk = "dev"
    raw_refresh = "r1"
    # Prevent rotation: always return the same refresh token so we don't need to parse Set-Cookie
    from src.routers import auth as auth_mod

    monkeypatch.setattr(auth_mod, "generate_refresh_token", lambda: raw_refresh)
    fake: _FakeDynamoBoth = dynamodb.client()  # type: ignore[assignment]
    fake.put_item(
        pk,
        rk,
        dict(
            token_hash=hash_token(raw_refresh),
            expires_at=9999999999,
            ip_address="",
            user_agent="",
            email="test@example.com",
        ),
    )

    signed = sign_token(raw_refresh)
    cookies = {"secondaryToken": signed, "deviceId": rk}

    # First request: pass explicit cookies to seed
    payload = {"id": 1, "user_type": "shipper"}
    resp = client.post("/api/v1/auth/refresh", json=payload, cookies=cookies)
    assert resp.status_code == 200, resp.text
    sec = resp.cookies.get("secondaryToken") or signed

    # Next 23 requests: always pass updated cookies with rotated secondaryToken
    for _ in range(23):
        resp = client.post("/api/v1/auth/refresh", json=payload, cookies={"secondaryToken": sec, "deviceId": rk})
        assert resp.status_code == 200, resp.text
        sec = resp.cookies.get("secondaryToken") or sec

    # 25th within window should block
    resp = client.post("/api/v1/auth/refresh", json=payload, cookies={"secondaryToken": sec, "deviceId": rk})
    assert resp.status_code == 429, resp.text
