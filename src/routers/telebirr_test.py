from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.core.dt import now_utc
from src.model.shipment import Shipment
from src.model.telebirr_payment import TelebirrPayment


@pytest.fixture
def api_client() -> TestClient:
    return get_test_client()


@pytest.fixture
def telebirr_payments(test_db_session: Session, base_shipments: tuple[Shipment,]) -> tuple[TelebirrPayment, ...]:
    shipment = base_shipments[0]
    payment = TelebirrPayment(
        shipment_id=shipment.id,
        app_id="app-123",
        merch_code="merch-123",
        prepay_id="prepay-123",
        merch_order_id="order-123",
        trade_type="WebCheckout",
        payment_order_id=None,
        total_amount="1500",
        trans_currency="ETB",
        trade_end_time=None,
        trans_id=None,
        notify_time=None,
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(payment)
    test_db_session.commit()

    return (payment,)


@pytest.fixture
def telebirr_callback_payload():  # type: ignore [no-untyped-def]
    def _build(
        *,
        merch_order_id: str,
        appid: str = "app-123",
        merch_code: str = "merch-123",
        total_amount: str = "1500",
        trans_currency: str = "ETB",
        trade_status: str = "Completed",
    ) -> dict[str, str]:
        return {
            "notify_url": "https://callback.test",
            "appid": appid,
            "notify_time": now_utc().isoformat(),
            "merch_code": merch_code,
            "merch_order_id": merch_order_id,
            "payment_order_id": "pay-123",
            "total_amount": total_amount,
            "trans_id": "trans-123",
            "trans_currency": trans_currency,
            "trade_status": trade_status,
            "trans_end_time": now_utc().isoformat(),
            "sign": "signature",
            "sign_type": "SHA256WithRSA",
        }

    return _build


def test_callback_returns_not_found(  # type: ignore [no-untyped-def]
    api_client: TestClient,
    telebirr_callback_payload,
    monkeypatch,
):
    captured = {}

    def _noop_enqueue(*args, **kwargs):  # type: ignore [no-untyped-def]
        captured["called"] = True

    monkeypatch.setattr("src.routers.telebirr.enqueue_job", _noop_enqueue)

    response = api_client.post(
        "/external/telebirr/callback",
        json=telebirr_callback_payload(merch_order_id="unknown"),
    )

    assert response.status_code == 200
    assert response.json() == {"code": "200", "msg": "payment not found"}
    assert "called" not in captured


def test_callback_rejects_inconsistent_details(  # type: ignore [no-untyped-def]
    api_client: TestClient,
    telebirr_payments: tuple[TelebirrPayment, ...],
    telebirr_callback_payload,
    monkeypatch,
) -> None:
    payment = telebirr_payments[0]
    captured = {}

    def _noop_enqueue(*args, **kwargs) -> None:  # type: ignore [no-untyped-def]
        captured["called"] = True

    monkeypatch.setattr("src.routers.telebirr.enqueue_job", _noop_enqueue)

    response = api_client.post(
        "/external/telebirr/callback",
        json=telebirr_callback_payload(merch_order_id=payment.merch_order_id, total_amount="999"),
    )

    assert response.status_code == 200
    assert response.json() == {"code": "200", "msg": "payment detail inconsistent"}
    assert "called" not in captured


def test_callback_success_updates_payment_and_enqueue_job(  # type: ignore [no-untyped-def]
    api_client: TestClient,
    telebirr_payments: tuple[TelebirrPayment, ...],
    base_shipments: tuple[Shipment, ...],
    telebirr_callback_payload,
    test_db_session,
    monkeypatch,
):
    payment = telebirr_payments[0]
    enqueued = {}

    def _capture_enqueue(job_type, payload, *, delay_seconds=0):  # type: ignore [no-untyped-def]
        enqueued["job_type"] = job_type
        enqueued["payload"] = payload
        enqueued["delay_seconds"] = delay_seconds

    monkeypatch.setattr("src.routers.telebirr.enqueue_job", _capture_enqueue)

    response = api_client.post(
        "/external/telebirr/callback",
        json=telebirr_callback_payload(merch_order_id=payment.merch_order_id),
    )

    assert response.status_code == 200
    assert response.json() == {"code": "200", "msg": "success"}
    updated_payment = payment
    test_db_session.refresh(updated_payment)
    assert updated_payment.trade_status == "Completed"
    assert updated_payment.payment_order_id == "pay-123"
    assert updated_payment.trans_id == "trans-123"

    assert enqueued == {
        "job_type": "dispatch_shipment",
        "payload": {"shipment_id": str(base_shipments[0].id)},
        "delay_seconds": 0,
    }
