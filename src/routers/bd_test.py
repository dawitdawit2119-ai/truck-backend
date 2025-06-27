from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.dt import now_utc
from src.main import app
from src.model.business_developer import BusinessDeveloper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.model.shipment import Shipment
from src.model.business_developer_payout import BusinessDeveloperPayout
from src.model.verification_code import VerificationCode
from src.routers.auth import create_access_token
from src.schemas.bussiness_developer import BDCreate
from src.schemas.common import PageParams

test_client = TestClient(app)


@pytest.fixture
def verification_codes(test_db_session: Session) -> tuple[VerificationCode, ...]:
    verification_code1 = VerificationCode(
        code=111111,
        email="test@test.com",
        code_type=VerificationCodeType.Register.value,
        user_type=UserType.BD,
        expires_at=now_utc() + timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(verification_code1)
    test_db_session.commit()

    return (verification_code1,)


def test_get_bd_by_id(
    test_db_session: Session,
    base_bds: tuple[BusinessDeveloper, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_bds[0].id),
            "email": base_bds[0].email,
            "user_type": "business developer",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/bds/{base_bds[0].id}",
    )
    assert response.status_code == 200, response.text


def test_register_shipper(test_db_session: Session, verification_codes: tuple[VerificationCode, ...]) -> None:
    shipper_create = BDCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19998880000",
        account_password="testabc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/bds/register", json=shipper_create.model_dump(exclude_unset=True, exclude_none=True)
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Account Registered"


def _bd_headers(bd: BusinessDeveloper) -> dict[str, str]:
    token = create_access_token(
        data={"sub": str(bd.id), "email": bd.email, "user_type": "business developer"},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=token)


def test_get_referred_transporters(
    test_db_session: Session,
    base_bds: tuple[BusinessDeveloper, ...],
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
) -> None:
    for t in base_transporters:
        t.bd_id = base_bds[0].id
    test_db_session.commit()

    headers = _bd_headers(base_bds[0])
    page_params = PageParams()
    resp = get_test_client(headers).get(
        f"/api/v1/bds/{base_bds[0].id}/transporters?sortOrder=desc&pageNo={page_params.page_no}&pageSize={page_params.page_size}"
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data["data"]["list"]) == len(base_transporters)


def test_get_bd_commission(
    test_db_session: Session,
    base_bds: tuple[BusinessDeveloper, ...],
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
) -> None:
    for t in base_transporters:
        t.bd_id = base_bds[0].id
    test_db_session.commit()

    headers = _bd_headers(base_bds[0])
    resp = get_test_client(headers).get(f"/api/v1/bds/{base_bds[0].id}/commission")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["data"]["totalTrucks"] == len(base_trucks)
    assert data["data"]["commissionRate"] == 0.15


def test_get_payout_summary(
    test_db_session: Session,
    base_bds: tuple[BusinessDeveloper, ...],
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    base_shipments: tuple[Shipment, ...],
    base_bd_payouts: tuple[BusinessDeveloperPayout, ...],
) -> None:
    for t in base_transporters:
        t.bd_id = base_bds[0].id
    test_db_session.commit()

    headers = _bd_headers(base_bds[0])
    resp = get_test_client(headers).get(f"/api/v1/bds/{base_bds[0].id}/payouts/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["totalPayout"] >= data["currentMonthPayout"]


def test_get_payout_history(
    test_db_session: Session,
    base_bds: tuple[BusinessDeveloper, ...],
    base_bd_payouts: tuple[BusinessDeveloperPayout, ...],
) -> None:
    headers = _bd_headers(base_bds[0])
    resp = get_test_client(headers).get(
        f"/api/v1/bds/{base_bds[0].id}/payouts/history?pageNo=1&pageSize=10"
    )
    assert resp.status_code == 200, resp.text
    assert len(resp.json()["data"]["list"]) == len(base_bd_payouts)
