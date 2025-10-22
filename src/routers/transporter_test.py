from __future__ import annotations

from datetime import timedelta
from uuid import uuid4
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.constants import TransporterStatus
from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.dt import now_utc
from src.main import app
from src.model.address_book_entry import AddressBookEntry
from src.model.business_developer import BusinessDeveloper
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.transporter import Transporter
from src.model.verification_code import VerificationCode
from src.routers.auth import create_access_token
from src.schemas.transporter import TransporterCreate

test_client = TestClient(app)


def _auth_headers(transporter: Transporter) -> dict[str, str]:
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


@pytest.fixture
def verification_codes(test_db_session: Session) -> tuple[VerificationCode, ...]:
    verification_code1 = VerificationCode(
        code=111111,
        email="test@test.com",
        user_type=UserType.Transporter,
        code_type=VerificationCodeType.Register,
        expires_at=now_utc() + timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(verification_code1)
    test_db_session.commit()

    return (verification_code1,)


def test_get_by_id(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    response = get_test_client(_auth_headers(base_transporters[0])).get(
        f"/api/v1/transporters/{base_transporters[0].id}",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["companyEmail"] == "test@example.com"


def test_get_by_id_unauthed_user(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    access_token = create_access_token(
        data={"sub": str(1), "email": "x@example.com", "user_type": "transporter"},
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/transporters/{base_transporters[0].id}",
    )
    assert response.status_code == 401, response.text
    response_body = response.json()

    assert response_body["msg"] == "Unauthorized user"


def test_register_transporter_existed_email(
    test_db_session: Session,
    verification_codes: tuple[VerificationCode, ...],
    base_transporters: tuple[Transporter, ...],
) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email=base_transporters[0].company_email,
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy123",
        account_password="testAbc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=transporter_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 302, response.text


def test_register_transporter(test_db_session: Session, verification_codes: tuple[VerificationCode, ...]) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy223",
        account_password="testAbc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=transporter_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text

    transporter = (
        test_db_session.query(Transporter).filter(Transporter.company_email == transporter_create.company_email).one()
    )
    assert transporter.uploaded_verification_docs is None
    assert transporter.first_name == "testerfirst"
    assert transporter.last_name == "testerlast"
    assert transporter.phone_number == "+19999999999"
    assert transporter.company_address == "1 Test Dr, New York NY 11011"
    assert transporter.company_phone_number == "+19999999999"
    assert transporter.company_address == "1 Test Dr, New York NY 11011"
    assert transporter.status_id == TransporterStatus.Registered


def test_register_transporter_with_referral_code(
    test_db_session: Session,
    verification_codes: tuple[VerificationCode, ...],
    base_bds: tuple[BusinessDeveloper, ...],
) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy223",
        account_password="testAbc!23456789",
        verification_code=111111,
        referral_code=base_bds[0].referral_code,
    )

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=transporter_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text

    transporter = (
        test_db_session.query(Transporter).filter(Transporter.company_email == transporter_create.company_email).one()
    )
    assert transporter.bd_id == base_bds[0].id


def test_register_transporter_failed_code(test_db_session: Session) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy123",
        account_password="testAbc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=transporter_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 401, response.text

    response_body = response.json()
    assert response_body["msg"] == "Invalid code, please request verification code again"


def test_register_transporter_no_email(test_db_session: Session) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy123",
        account_password="testAbc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=transporter_create.model_dump(exclude_unset=True, exclude_none=True, exclude={"company_email"}),
    )
    assert response.status_code == 422, response.text

    response_body = response.json()

    assert response_body["detail"][0]["msg"] == "Field required"
    assert response_body["detail"][0]["loc"] == ["body", "companyEmail"]


def test_register_transporter_incorrect_email_format(test_db_session: Session) -> None:
    transporter_create = TransporterCreate(
        first_name="testerfirst",
        last_name="testerlast",
        company_email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        insurance_policy_number="testpolicy123",
        account_password="testAbc!23456789",
        verification_code=111111,
    )
    json_data = transporter_create.model_dump(exclude_unset=True, exclude_none=True)
    json_data.update(company_email="testattest.com")

    response = test_client.post(
        "/api/v1/transporters/registerTransporter",
        json=json_data,
    )
    assert response.status_code == 422, response.text

    response_body = response.json()

    assert (
        response_body["detail"][0]["msg"] == "value is not a valid email address: An email address must have an @-sign."
    )
    assert response_body["detail"][0]["loc"] == ["body", "company_email"]


def test_get_transporter_shipments(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    response = get_test_client(_auth_headers(base_transporters[0])).get(
        f"/api/v1/transporters/{base_transporters[0].id}/shipments"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) >= 1


def test_get_transporter_shipments_by_assignemnt_status(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    response = get_test_client(_auth_headers(base_transporters[0])).get(
        f"/api/v1/transporters/{base_transporters[0].id}/shipments?assignmentStatus=pending"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) == 1


def test_get_transporter_shipments_by_shipping_status(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    response = get_test_client(_auth_headers(base_transporters[0])).get(
        f"/api/v1/transporters/{base_transporters[0].id}/shipments?shippingStatus=3"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) == 1


def test_get_transporter_shipment_by_id(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:

    response = get_test_client(_auth_headers(base_transporters[0])).get(
        f"/api/v1/transporters/{base_transporters[0].id}/shipments/{base_shipments[0].id}"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["id"] == str(base_shipments[0].id)


def test_pickup_marks_in_progress(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    transporter = base_transporters[0]
    shipment = base_shipments[0]
    driver = base_drivers[0]
    shipment.shipping_status = ShippingStatus.Upcoming
    driver.active_shipment_id = None
    test_db_session.commit()

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/pickup"
    )
    assert response.status_code == 200, response.text
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.shipping_status == ShippingStatus.InProgress
    assert shipment.activities[-1].type == ShipmentActivityType.PickedUp
    assert driver.active_shipment_id == shipment.id


def test_pickup_requires_upcoming(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    transporter = base_transporters[0]
    shipment = base_shipments[4]
    shipment.shipping_status = ShippingStatus.InProgress
    test_db_session.commit()

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/pickup"
    )
    assert response.status_code == 400, response.text
    assert response.json()["msg"] == "Shipment must be upcoming to mark as in progress"


def test_pickup_conflict_with_active_driver(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    transporter = base_transporters[0]
    driver = base_drivers[0]
    shipment = base_shipments[0]
    shipment.shipping_status = ShippingStatus.Upcoming
    driver.active_shipment_id = base_shipments[1].id
    test_db_session.commit()

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/pickup"
    )
    assert response.status_code == 409, response.text
    assert response.json()["msg"] == "Assigned driver already active on another shipment"


def test_upload_driver_license_documents(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    s3_client_mock: MagicMock,
) -> None:
    transporter = base_transporters[0]
    driver = base_drivers[0]

    s3_client_mock.upload_file = MagicMock()

    files = {
        "license_front": ("front.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 10, "image/jpeg"),
        "license_back": ("back.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 10, "image/jpeg"),
    }

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/drivers/{driver.id}/upload/license",
        files=files,
    )

    assert response.status_code == 200, response.text
    test_db_session.refresh(driver)
    assert driver.is_verified
    assert s3_client_mock.upload_file.call_count == 2


def test_transporter_shipment_flow_returning_container(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    transporter = base_transporters[0]
    shipment = base_shipments[0]
    driver = base_drivers[0]
    shipment.shipping_status = ShippingStatus.Upcoming
    driver.active_shipment_id = None
    test_db_session.commit()
    s3_client_mock.upload_file = MagicMock()

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/pickup",
        files={},
    )

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/delivery",
        files={},
    )
    assert response.status_code == 200, response.text
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.is_returning is True
    assert shipment.shipping_status == ShippingStatus.InProgress
    assert driver.active_shipment_id == shipment.id
    assert s3_client_mock.upload_file.call_count == 0

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/containerReturn",
        files={"signed_doc": ("pod.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 10, "image/png")},
    )
    assert response.status_code == 200, response.text
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.is_returning is False
    assert shipment.shipping_status == ShippingStatus.Past
    assert driver.active_shipment_id is None
    assert shipment.activities[-1].type == ShipmentActivityType.ContainerReturned
    assert s3_client_mock.upload_file.call_count == 1

    entries = test_db_session.query(AddressBookEntry).filter(AddressBookEntry.shipper_id == shipment.shipper_id).all()
    addresses = {entry.address for entry in entries}
    assert shipment.pickup_facility.address in addresses
    assert shipment.delivery_facility.address in addresses


def test_transporter_delivery_without_container_return(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    transporter = base_transporters[0]
    driver = base_drivers[0]
    shipment = base_shipments[0]
    shipment.returning_container = False
    test_db_session.commit()

    s3_client_mock.upload_file = MagicMock()

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/delivery"
    )
    assert response.status_code == 400, response.text
    assert response.json()["msg"] == "Signed document required to complete delivery"

    response = get_test_client(_auth_headers(transporter)).post(
        f"/api/v1/transporters/{transporter.id}/shipments/{shipment.id}/delivery",
        files={"signed_doc": ("pod.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 10, "image/png")},
    )
    assert response.status_code == 200, response.text
    test_db_session.refresh(shipment)
    test_db_session.refresh(driver)
    assert shipment.is_returning is False
    assert shipment.shipping_status == ShippingStatus.Past
    assert driver.active_shipment_id is None
    assert shipment.activities[-1].type == ShipmentActivityType.DeliveryCompleted
    assert s3_client_mock.upload_file.call_count == 1

    entries = test_db_session.query(AddressBookEntry).filter(AddressBookEntry.shipper_id == shipment.shipper_id).all()
    addresses = {entry.address for entry in entries}
    assert shipment.pickup_facility.address in addresses
    assert shipment.delivery_facility.address in addresses
