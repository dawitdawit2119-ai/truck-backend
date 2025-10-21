from __future__ import annotations

from datetime import timedelta
from typing import Iterator
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import DriverStatus
from src.core.config import CONFIG
from src.main import app
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.auth import create_access_token
from src.routers.auth import verify_password
from src.schemas.driver import DriverCreate
from src.schemas.driver import DriverUpdate

test_client = TestClient(app)


def _transporter_headers(transporter: Transporter) -> dict[str, str]:
    access_token = create_access_token(
        data={
            "sub": str(transporter.id),
            "email": transporter.company_email,
            "user_type": "transporter",
            "jti": str(uuid4()),
        },
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=access_token)


def _driver_headers(driver: Driver) -> dict[str, str]:
    access_token = create_access_token(
        data={"sub": str(driver.id), "user_type": "driver", "email": driver.email, "jti": str(uuid4())},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=access_token)


def test_get_driver_list(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_transporters: tuple[Transporter, ...],
) -> None:
    response = get_test_client(_transporter_headers(base_transporters[0])).get(
        "/api/v1/drivers",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Drivers retrieved"
    assert len(response_body["data"]["list"]) >= 1
    assert response_body["data"]["list"][0]["email"] == "test@example.com"


def test_get_driver_by_id_by_transporter(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    response = get_test_client(_transporter_headers(base_transporters[0])).get(
        f"/api/v1/drivers/{driver.id}",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Driver retrieved"
    assert response_body["data"]["email"] == driver.email
    assert response_body["data"]["isVerified"] == driver.is_verified


def test_get_driver_by_id_by_driver(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    response = get_test_client(_driver_headers(driver)).get(
        f"/api/v1/drivers/{driver.id}",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Driver retrieved"
    assert response_body["data"]["email"] == driver.email


def test_get_driver_by_id_not_found(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    response = get_test_client(_transporter_headers(base_transporters[0])).get(
        "/api/v1/drivers/999999",
    )
    assert response.status_code == 404, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver not found"


def test_add_driver_success(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    mock_driver_send_email: Iterator[MagicMock],
) -> None:
    driver_create = DriverCreate(
        first_name="Jane",
        last_name="Smith",
        phone_number="+1987654321",
        email="jane.smith@example.com",
        driver_license_number="S7654321",
        transporter_id=base_transporters[0].id,
    )

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["email"] == "jane.smith@example.com"
    assert response_body["data"]["status"] == DriverStatus.INACTIVE.value


def test_add_driver_duplicate_email(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    driver_create = DriverCreate(
        first_name="John",
        last_name="Doe",
        phone_number="+1234567890",
        email="test@example.com",
        driver_license_number="D1234567",
        transporter_id=base_transporters[0].id,
    )

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 409, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver with this email already signed up"


def test_add_driver_not_authorized(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    driver_create = DriverCreate(
        first_name="Fake",
        last_name="Driver",
        phone_number="+1000000000",
        email="fake.driver@example.com",
        driver_license_number="FAKE1234",
        transporter_id=9999,
    )

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 401, response.text
    response_body = response.json()
    assert response_body["msg"] == "Not Authorized"


def test_deactivate_driver_not_verified(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    driver = base_drivers[0]
    assert not driver.is_verified
    response = get_test_client(_transporter_headers(base_transporters[0])).patch(
        f"/api/v1/drivers/{driver.id}/deactivate",
    )
    assert response.status_code == 422, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver not verified"


def test_deactivate_driver_success(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    driver = base_drivers[0]
    driver.is_verified = True
    test_db_session.commit()

    response = get_test_client(_transporter_headers(base_transporters[0])).patch(
        f"/api/v1/drivers/{driver.id}/deactivate",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver deactivated"
    assert response_body["data"]["status"] == DriverStatus.INACTIVE.value


def test_activate_driver_not_verified(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    driver = base_drivers[1]
    assert not driver.is_verified

    response = get_test_client(_transporter_headers(base_transporters[1])).patch(
        f"/api/v1/drivers/{driver.id}/activate",
    )
    assert response.status_code == 422, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver not verified"


def test_activate_driver_success(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    driver = base_drivers[1]
    driver.is_verified = True
    driver.status = DriverStatus.INACTIVE
    test_db_session.commit()

    response = get_test_client(_transporter_headers(base_transporters[1])).patch(
        f"/api/v1/drivers/{driver.id}/activate",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver activated"
    assert response_body["data"]["status"] == DriverStatus.ACTIVE.value


def test_get_driver_shipments_by_transporter(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:

    driver = base_drivers[0]
    response = get_test_client(_transporter_headers(base_transporters[0])).get(f"/api/v1/drivers/{driver.id}/shipments")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) >= 1


def test_get_driver_shipments_by_driver(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    response = get_test_client(_driver_headers(driver)).get(f"/api/v1/drivers/{driver.id}/shipments")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) >= 1
    assert body["data"]["list"][0].get("base_rate") is None


def test_get_driver_shipment_by_id_by_transporter(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    response = get_test_client(_transporter_headers(base_transporters[0])).get(
        f"/api/v1/drivers/{driver.id}/shipments/{base_shipments[0].id}"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["id"] == str(base_shipments[0].id)


def test_get_driver_shipment_by_id_by_driver(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
    base_trucks: tuple[Truck, ...],
) -> None:
    driver = base_drivers[0]
    response = get_test_client(_driver_headers(driver)).get(
        f"/api/v1/drivers/{driver.id}/shipments/{base_shipments[0].id}"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["id"] == str(base_shipments[0].id)
    assert body["data"].get("base_rate") is None
    assert body["data"]["truck"]["plateNumber"] == base_trucks[0].plate_number


def test_search_drivers(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    query = base_drivers[0].first_name[:3]
    response = get_test_client(_transporter_headers(base_transporters[0])).get(f"/api/v1/drivers/search?q={query}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["msg"] == "Drivers retrieved based on search"
    assert any(d["id"] == base_drivers[0].id for d in body["data"]["list"])


def test_search_drivers_no_match(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    response = get_test_client(_transporter_headers(base_transporters[0])).get("/api/v1/drivers/search?q=nomatch")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["list"] == []
