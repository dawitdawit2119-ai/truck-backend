from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from src.clients import dynamodb
from src.constants import UserType
from src.core.security import hash_token
from src.main import app
from src.routers.auth import sign_token


class _FakeDynamo:
    def __init__(self, refresh_token: str) -> None:
        self.refresh_token = refresh_token
        self.deleted = False

    def get_item(self, hash_key: str, range_key: str) -> dict[str, Any]:  # noqa: D401 - simple fake
        return {
            "token_hash": {"S": hash_token(self.refresh_token)},
            "expires_at": {"N": "9999999999"},
            "ip_address": {"S": "1.1.1.1"},
            "user_agent": {"S": "ua"},
            "email": {"S": "test@example.com"},
        }

    def delete_item(self, hash_key: str, range_key: str) -> None:
        self.deleted = True


client = TestClient(app)


def test_refresh_detects_suspicious_activity(monkeypatch):  # type: ignore [no-untyped-def]
    raw_refresh = "refresh-token"
    fake = _FakeDynamo(raw_refresh)
    monkeypatch.setattr(dynamodb, "client", lambda: fake)

    signed = sign_token(raw_refresh)
    cookies = {"secondaryToken": signed, "deviceId": "dev"}
    # Different user agent triggers suspicious activity
    headers = {"User-Agent": "other"}
    payload = {"id": 1, "user_type": UserType.Shipper.value}

    resp = client.post("/api/v1/auth/refresh", json=payload, cookies=cookies, headers=headers)

    assert resp.status_code == 401
    assert resp.cookies.get("webToken") == ""
    assert resp.cookies.get("secondaryToken") == ""
    assert fake.deleted is True
