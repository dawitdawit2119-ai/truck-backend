from __future__ import annotations

from datetime import timedelta
from typing import Iterator
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import DriverStatus
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.core.config import CONFIG
from src.main import app
from src.model.address_book_entry import AddressBookEntry
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.auth import create_access_token
from src.routers.auth import verify_password
from src.schemas.driver import DriverCreate
from src.schemas.driver import DriverUpdate

test_client = TestClient(app)


def test_get_driver_list(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_transporters: tuple[Transporter, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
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
    access_token = create_access_token(
        data={
            "sub": str(base_drivers[0].id),
            "email": base_drivers[0].email,
            "user_type": "driver",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/drivers/{driver.id}",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Driver retrieved"
    assert response_body["data"]["email"] == driver.email


def test_get_driver_by_id_not_found(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    driver_create = DriverCreate(
        first_name="Jane",
        last_name="Smith",
        phone_number="+1987654321",
        email="jane.smith@example.com",
        driver_license_number="S7654321",
        transporter_id=base_transporters[0].id,
    )

    response = get_test_client(dict(webToken=access_token)).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["email"] == "jane.smith@example.com"
    assert response_body["data"]["status"] == DriverStatus.INVITED.value


def test_add_driver_duplicate_email(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    driver_create = DriverCreate(
        first_name="John",
        last_name="Doe",
        phone_number="+1234567890",
        email="test@example.com",
        driver_license_number="D1234567",
        transporter_id=base_transporters[0].id,
    )

    response = get_test_client(dict(webToken=access_token)).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 409, response.text
    response_body = response.json()
    assert response_body["msg"] == "Driver with this email already signed up"


def test_add_driver_invited_duplicate_email(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    mock_driver_send_email: Iterator[MagicMock],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    driver_create = DriverCreate(
        first_name="John",
        last_name="Doe",
        phone_number="+1234567890",
        email=base_drivers[1].email,
        driver_license_number="D1234567",
        transporter_id=base_transporters[0].id,
    )

    response = get_test_client(dict(webToken=access_token)).post(
        "/api/v1/drivers/",
        json=driver_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["status"] == DriverStatus.INVITED.value


def test_add_driver_not_authorized(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    driver_create = DriverCreate(
        first_name="Fake",
        last_name="Driver",
        phone_number="+1000000000",
        email="fake.driver@example.com",
        driver_license_number="FAKE1234",
        transporter_id=9999,
    )

    response = get_test_client(dict(webToken=access_token)).post(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(dict(webToken=access_token)).patch(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(dict(webToken=access_token)).patch(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[1].id),
            "email": base_transporters[1].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(dict(webToken=access_token)).patch(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[1].id),
            "email": base_transporters[1].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(dict(webToken=access_token)).patch(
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(f"/api/v1/drivers/{driver.id}/shipments")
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
    access_token = create_access_token(
        data={
            "sub": str(base_drivers[0].id),
            "email": base_drivers[0].email,
            "user_type": "driver",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(f"/api/v1/drivers/{driver.id}/shipments")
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
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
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
    access_token = create_access_token(
        data={
            "sub": str(base_drivers[0].id),
            "email": base_drivers[0].email,
            "user_type": "driver",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/drivers/{driver.id}/shipments/{base_shipments[0].id}"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["id"] == str(base_shipments[0].id)
    assert body["data"].get("base_rate") is None
    assert body["data"]["truck"]["plateNumber"] == base_trucks[0].plate_number


def test_get_driver_for_register(test_db_session: Session, base_drivers: tuple[Driver, ...]) -> None:
    driver = base_drivers[1]
    serializer = URLSafeTimedSerializer(CONFIG.TOKEN_SECRET)
    token = serializer.dumps(dict(driver_id=driver.id), salt="driver-registration")

    response = test_client.get("/api/v1/drivers/registerDriver", params={"token": token})

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["id"] == driver.id


def test_complete_driver_register(test_db_session: Session, base_drivers: tuple[Driver, ...]) -> None:
    driver = base_drivers[1]
    serializer = URLSafeTimedSerializer(CONFIG.TOKEN_SECRET)
    token = serializer.dumps(dict(driver_id=driver.id), salt="driver-registration")

    driver_update = DriverUpdate(
        transporter_id=driver.transporter_id,
        first_name="UpdatedFirst",
        last_name="Driver",
        phone_number="+19999999199",
        email=driver.email,
        driver_license_number="NEW12345",
        account_password="testPassword1234!",
    )

    response = get_test_client().post(
        "/api/v1/drivers/registerDriver",
        params={"token": token},
        json=driver_update.model_dump(exclude_none=True, exclude_unset=True),
    )

    assert response.status_code == 200, response.text
    test_db_session.refresh(driver)
    assert driver.status == DriverStatus.ACTIVE
    assert driver.first_name == "UpdatedFirst"
    assert verify_password(driver_update.account_password, driver.account_password)


def test_complete_driver_register_weak_password(test_db_session: Session, base_drivers: tuple[Driver, ...]) -> None:
    driver = base_drivers[1]
    serializer = URLSafeTimedSerializer(CONFIG.TOKEN_SECRET)
    token = serializer.dumps(dict(driver_id=driver.id), salt="driver-registration")

    data = {
        "transporterId": driver.transporter_id,
        "firstName": "UpdatedFirst",
        "lastName": "Driver",
        "phoneNumber": "+19999999199",
        "email": driver.email,
        "driverLicenseNumber": "NEW12345",
        "accountPassword": "12345678",
    }

    response = get_test_client().post(
        "/api/v1/drivers/registerDriver",
        params={"token": token},
        json=data,
    )

    assert response.status_code == 422, response.text
    assert (
        response.json()["detail"][0]["msg"] == "Value error, Password must be at least 8 chars, include upper"
        " and lower case letters, a number, and a special char (~!@#$%^&*_+-=)"
    )


def test_upload_driver_license(
    test_db_session: Session, base_drivers: tuple[Driver, ...], s3_client_mock: MagicMock
) -> None:
    driver = base_drivers[0]
    access_token = create_access_token(
        data={"sub": str(driver.id), "user_type": "driver", "email": driver.email},
        expires_delta=timedelta(days=1),
    )

    s3_client_mock.upload_file = MagicMock()

    files = {
        "license_front": ("front.jpg", b"fake", "image/jpeg"),
        "license_back": ("back.jpg", b"fake", "image/jpeg"),
    }

    response = get_test_client(dict(webToken=access_token)).post(
        f"/api/v1/drivers/{driver.id}/upload/license",
        files=files,
    )

    assert response.status_code == 200, response.text
    test_db_session.refresh(driver)
    assert driver.is_verified
    assert s3_client_mock.upload_file.call_count == 2


def _driver_headers(driver: Driver) -> dict[str, str]:
    access_token = create_access_token(
        data={"sub": str(driver.id), "user_type": "driver", "email": driver.email},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=access_token)


def test_driver_in_transit_to_pickup(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    shipment = base_shipments[1]
    response = get_test_client(_driver_headers(driver)).post(
        f"/api/v1/drivers/{driver.id}/shipments/{shipment.id}/inTransitToPickup"
    )

    assert response.status_code == 200, response.text
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.shipping_status == ShippingStatus.InProgress
    assert shipment.activities[-1].type == ShipmentActivityType.InTransitToPickup
    assert driver.active_shipment_id == shipment.id


def test_driver_delivery_with_doc(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    driver = base_drivers[0]
    shipment = base_shipments[4]
    driver.active_shipment_id = shipment.id
    test_db_session.flush()
    s3_client_mock.upload_file = MagicMock()

    files = {"signed_doc": ("pod.png", b"fake", "image/png")}

    response = get_test_client(_driver_headers(driver)).post(
        f"/api/v1/drivers/{driver.id}/shipments/{shipment.id}/delivery",
        files=files,
    )

    assert response.status_code == 200, response.text
    s3_client_mock.upload_file.assert_called_once()
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.shipping_status == ShippingStatus.InProgress
    assert shipment.activities[-1].type == ShipmentActivityType.DeliveryCompleted
    assert shipment.is_returning is True
    assert driver.active_shipment_id == shipment.id


def test_driver_returning_containers(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    driver = base_drivers[0]
    shipment = base_shipments[4]
    driver.active_shipment_id = shipment.id
    test_db_session.commit()
    response = get_test_client(_driver_headers(driver)).post(
        f"/api/v1/drivers/{driver.id}/shipments/{shipment.id}/containerReturn"
    )

    assert response.status_code == 200, response.text
    updated_driver = driver
    updated_shipment = shipment
    test_db_session.refresh(updated_shipment)
    test_db_session.refresh(updated_driver)
    assert updated_shipment.shipping_status == ShippingStatus.Past
    assert updated_shipment.activities[-1].type == ShipmentActivityType.ContainerReturned
    assert updated_shipment.is_returning is False
    assert updated_driver.active_shipment_id is None

    body = response.json()
    assert body["data"]["isReturning"] is False


def test_addresses_added_on_past_shipment(
    test_db_session: Session,
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
    base_shippers: tuple[Shipper, ...],
) -> None:
    driver = base_drivers[0]
    shipment = base_shipments[4]
    shipper = base_shippers[0]
    driver.active_shipment_id = shipment.id
    test_db_session.commit()

    assert test_db_session.query(AddressBookEntry).filter(AddressBookEntry.shipper_id == shipper.id).count() == 0

    response = get_test_client(_driver_headers(driver)).post(
        f"/api/v1/drivers/{driver.id}/shipments/{shipment.id}/containerReturn"
    )

    assert response.status_code == 200, response.text

    entries = test_db_session.query(AddressBookEntry).filter(AddressBookEntry.shipper_id == shipper.id).all()
    addresses = {e.address for e in entries}
    assert shipment.pickup_facility.address in addresses
    assert shipment.delivery_facility.address in addresses


def test_search_drivers(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    query = base_drivers[0].first_name[:3]
    response = get_test_client(dict(webToken=access_token)).get(f"/api/v1/drivers/search?q={query}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["msg"] == "Drivers retrieved based on search"
    assert any(d["id"] == base_drivers[0].id for d in body["data"]["list"])


def test_search_drivers_no_match(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "email": base_transporters[0].company_email,
            "user_type": "transporter",
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get("/api/v1/drivers/search?q=nomatch")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["list"] == []
