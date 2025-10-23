from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from datetime import datetime
from typing import Dict
from typing import Optional

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.core.db import get_session
from src.main import app
from src.services.rate_limit import PUBLIC_BLOCK_THRESHOLD
from typing import Iterator


@dataclass
class _PublicFacility:
    country: str
    region: str


@dataclass
class _PublicActivity:
    type: ShipmentActivityType
    description: Optional[str]
    created_at: datetime


@dataclass
class _PublicShipment:
    reference_number: str
    shipping_status: ShippingStatus
    pickup_date: date
    delivery_date: date
    pickup_facility: _PublicFacility
    delivery_facility: _PublicFacility
    activities: list[_PublicActivity]


class _FakeQuery:
    def __init__(self, result: Optional[_PublicShipment]) -> None:
        self._result = result

    def options(self, *args: object, **kwargs: object) -> "_FakeQuery":
        return self

    def filter(self, *args: object, **kwargs: object) -> "_FakeQuery":
        return self

    def one_or_none(self) -> Optional[_PublicShipment]:
        return self._result


class _FakeSession:
    def __init__(self, result: Optional[_PublicShipment]) -> None:
        self._result = result

    def query(self, _model: object) -> _FakeQuery:
        return _FakeQuery(self._result)


@pytest.fixture
def public_test_client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def shipment_store() -> Iterator[Dict[str, _PublicShipment]]:
    store: Dict[str, _PublicShipment] = {}

    def _fake_get_session(request: Request) -> _FakeSession:
        ref = request.path_params.get("reference_number")
        return _FakeSession(store.get(ref or ""))

    app.dependency_overrides[get_session] = _fake_get_session
    try:
        yield store
    finally:
        app.dependency_overrides.pop(get_session, None)


def _make_shipment(reference: str, *, activity: Optional[_PublicActivity] = None) -> _PublicShipment:
    shipment = _PublicShipment(
        reference_number=reference,
        shipping_status=ShippingStatus.InProgress,
        pickup_date=date.today(),
        delivery_date=date.today(),
        pickup_facility=_PublicFacility(country="Djibouti", region="Djibouti City"),
        delivery_facility=_PublicFacility(country="Ethiopia", region="Addis Ababa"),
        activities=[activity] if activity else [],
    )
    return shipment


def test_public_shipment_status_success(
    public_test_client: TestClient, shipment_store: Dict[str, _PublicShipment]
) -> None:
    activity = _PublicActivity(
        type=ShipmentActivityType.PickedUp,
        description="latest update",
        created_at=datetime.utcnow(),
    )
    shipment = _make_shipment("REF123", activity=activity)
    shipment_store[shipment.reference_number] = shipment

    headers = {"x-forwarded-for": "203.0.113.1"}
    resp = public_test_client.get(f"/api/v1/public/shipments/{shipment.reference_number}", headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]

    assert data["referenceNumber"] == shipment.reference_number
    assert data["shippingStatusLabel"] == shipment.shipping_status.name
    assert data["origin"]["country"] == shipment.pickup_facility.country
    assert data["destination"]["region"] == shipment.delivery_facility.region
    assert data["latestActivity"]["type"] == activity.type.value
    assert data["latestActivity"]["description"] == activity.description


def test_public_shipment_status_rate_limit(
    public_test_client: TestClient, shipment_store: Dict[str, _PublicShipment]
) -> None:
    reference = "RATE1"
    shipment_store[reference] = _make_shipment(reference)
    headers = {"x-forwarded-for": "203.0.113.2"}

    first = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
    assert first.status_code == 200

    second = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
    assert second.status_code == 429
    assert second.json()["msg"] == "Too many requests, try again later."


def test_public_shipment_status_ip_blocked_after_repeated_attempts(
    public_test_client: TestClient,
    shipment_store: Dict[str, _PublicShipment],
) -> None:
    reference = "BLOCK1"
    shipment_store[reference] = _make_shipment(reference)
    headers = {"x-forwarded-for": "203.0.113.3"}

    first = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
    assert first.status_code == 200

    for attempt in range(2, PUBLIC_BLOCK_THRESHOLD):
        response = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
        assert response.status_code == 429
        assert response.json()["msg"] == "Too many requests, try again later."

    block_attempt = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
    assert block_attempt.status_code == 429
    assert block_attempt.json()["msg"] == "Too many requests. IP temporarily blocked."

    blocked = public_test_client.get(f"/api/v1/public/shipments/{reference}", headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["msg"] == "Too many requests. IP temporarily blocked."
