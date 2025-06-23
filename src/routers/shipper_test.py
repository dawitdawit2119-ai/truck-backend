from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Iterator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import VerificationCodeType
from src.core.dt import now_utc
from src.main import app
from src.model.business_developer import BusinessDeveloper
from src.model.shipper import Shipper
from src.model.verification_code import VerificationCode
from src.routers.auth import create_access_token
from src.schemas.shipper import ShipperCreate
from src.schemas.shipper import ShipperUpdate

test_client = TestClient(app)


@pytest.fixture
def verification_codes(test_db_session: Session) -> tuple[VerificationCode, ...]:
    verification_code1 = VerificationCode(
        code=111111,
        email="test@test.com",
        code_type=VerificationCodeType.Register.value,
        expires_at=now_utc() + timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(verification_code1)
    test_db_session.commit()

    return (verification_code1,)


def test_get_by_id(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/shippers/{base_shippers[0].id}",
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["uploadedVerificationDocs"] is None
    assert response_body["data"]["isActive"] is True
    assert response_body["data"]["isVerified"] is False
    assert response_body["data"]["email"] == "test@example.com"


def test_get_by_id_unauthed_user(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(uuid.uuid4()),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(dict(webToken=access_token)).get(
        f"/api/v1/shippers/{base_shippers[0].id}",
    )
    assert response.status_code == 401, response.text
    response_body = response.json()

    assert response_body["msg"] == "Unauthorized user"


def test_register_shipper(test_db_session: Session, verification_codes: tuple[VerificationCode, ...]) -> None:
    shipper_create = ShipperCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        account_password="testabc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/shippers/registerShipper", json=shipper_create.model_dump(exclude_unset=True, exclude_none=True)
    )
    assert response.status_code == 200, response.text

    shipper = test_db_session.query(Shipper).filter(Shipper.email == shipper_create.email).one()
    assert shipper.is_verified is False
    assert shipper.is_active is True
    assert shipper.uploaded_verification_docs is None
    assert shipper.first_name == "testerfirst"
    assert shipper.last_name == "testerlast"
    assert shipper.phone_number == "+19999999999"
    assert shipper.company_address == "1 Test Dr, New York NY 11011"
    assert shipper.company_phone_number == "+19999999999"
    assert shipper.company_address == "1 Test Dr, New York NY 11011"


def test_register_shipper_with_referral_code(
    test_db_session: Session, verification_codes: tuple[VerificationCode, ...], base_bds: tuple[BusinessDeveloper, ...]
) -> None:
    shipper_create = ShipperCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test_ref@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        account_password="testabc!23456789",
        verification_code=111111,
        referral_code=base_bds[0].referral_code,
    )

    response = test_client.post(
        "/api/v1/shippers/registerShipper",
        json=shipper_create.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text

    shipper = test_db_session.query(Shipper).filter(Shipper.email == shipper_create.email).one()
    assert shipper.bd_id == base_bds[0].id


def test_register_shipper_failed_code(test_db_session: Session) -> None:
    shipper_create = ShipperCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        account_password="testabc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/shippers/registerShipper", json=shipper_create.model_dump(exclude_unset=True, exclude_none=True)
    )
    assert response.status_code == 401, response.text

    response_body = response.json()
    assert response_body["msg"] == "Invalid code, please request verification code again"


def test_register_shipper_no_email(test_db_session: Session) -> None:
    shipper_create = ShipperCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        account_password="testabc!23456789",
        verification_code=111111,
    )

    response = test_client.post(
        "/api/v1/shippers/registerShipper",
        json=shipper_create.model_dump(exclude_unset=True, exclude_none=True, exclude={"email"}),
    )
    assert response.status_code == 422, response.text

    response_body = response.json()

    assert response_body["detail"][0]["msg"] == "Field required"
    assert response_body["detail"][0]["loc"] == ["body", "email"]


def test_register_shipper_incorrect_email_format(test_db_session: Session) -> None:
    shipper_create = ShipperCreate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
        account_password="testabc!23456789",
        verification_code=111111,
    )
    json_data = shipper_create.model_dump(exclude_unset=True, exclude_none=True)
    json_data.update(email="testattest.com")

    response = test_client.post(
        "/api/v1/shippers/registerShipper",
        json=json_data,
    )
    assert response.status_code == 422, response.text

    response_body = response.json()

    assert (
        response_body["detail"][0]["msg"] == "value is not a valid email address: An email address must have an @-sign."
    )
    assert response_body["detail"][0]["loc"] == ["body", "email"]


def test_update_shipper(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipper_update = ShipperUpdate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@example.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
    )

    response = get_test_client(cookies=dict(webToken=access_token)).put(
        f"/api/v1/shippers/{base_shippers[0].id}",
        json=shipper_update.model_dump(exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200

    updated_shipper = base_shippers[0]
    test_db_session.refresh(updated_shipper)

    assert updated_shipper.first_name == "testerfirst"
    assert updated_shipper.last_name == "testerlast"
    assert updated_shipper.phone_number == "+19999999999"
    assert updated_shipper.company_address == "1 Test Dr, New York NY 11011"
    assert updated_shipper.company_phone_number == "+19999999999"
    assert updated_shipper.company_address == "1 Test Dr, New York NY 11011"


def test_update_shipper_failed(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(uuid.uuid4()),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipper_update = ShipperUpdate(
        first_name="testerfirst",
        last_name="testerlast",
        email="test@test.com",
        phone_number="+19999999999",
        company_name="tester company name",
        company_phone_number="+19999999999",
        company_address="1 Test Dr, New York NY 11011",
    )

    response = get_test_client(cookies=dict(webToken=access_token)).put(
        f"/api/v1/shippers/{base_shippers[0].id}", json=shipper_update.model_dump(exclude_unset=True, exclude_none=True)
    )
    assert response.status_code == 401, response.text


def test_update_shipper_failed_extra_field(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipper_update = ShipperUpdate(email="hello@test.com")
    data = shipper_update.model_dump(exclude_none=True, exclude_unset=True)
    data["accountPassword"] = "2312sjfa!#$"
    response = get_test_client(cookies=dict(webToken=access_token)).put(
        f"/api/v1/shippers/{base_shippers[0].id}", json=data
    )

    assert response.status_code == 422, response.text


def test_upload_verification_docs(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], s3_client_mock: Iterator[MagicMock]
) -> None:
    shipper = base_shippers[0]
    assert shipper.verification_docs_key is None
    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )

    # Mock S3 methods
    s3_client_mock.upload_file = MagicMock()  # type: ignore[attr-defined]

    # Simulate file uploads
    files = {
        "id_front": ("id_front.jpg", b"fake-image-bytes", "image/jpeg"),
        "id_back": ("id_back.jpg", b"fake-image-bytes", "image/jpeg"),
        "license_front": ("license_front.pdf", b"fake-pdf-bytes", "application/pdf"),
        "license_back": ("license_back.png", b"fake-image-bytes", "image/png"),
    }

    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shippers/{shipper.id}/upload/verificationDocs",
        files=files,
    )

    assert response.status_code == 200, response.text
    response_data = response.json()
    assert response_data["code"] == 200
    assert response_data["msg"] == "Documents uploaded successfully"
    assert s3_client_mock.upload_file.call_count == 4  # type: ignore[attr-defined]
    test_db_session.refresh(shipper)
    assert shipper.verification_docs_key is not None
    assert shipper.uploaded_verification_docs is True


def test_get_verification_docs(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], s3_client_mock: Iterator[MagicMock]
) -> None:
    shipper = base_shippers[0]
    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )

    timestamp = "2025-03-20T12:34:56"
    shipper.verification_docs_key = timestamp
    test_db_session.commit()

    # Mock S3 list and presign methods
    s3_client_mock.find_object_keys.return_value = {  # type: ignore[attr-defined]
        "Contents": [
            {"Key": f"{shipper.id}/{timestamp}/id_front.jpg"},
            {"Key": f"{shipper.id}/{timestamp}/id_back.jpg"},
            {"Key": f"{shipper.id}/{timestamp}/license_front.pdf"},
            {"Key": f"{shipper.id}/{timestamp}/license_back.png"},
        ]
    }
    s3_client_mock.get_presigned_url_read = lambda key: f"https://mock-s3/{key}"  # type: ignore[attr-defined]

    response = get_test_client(cookies=dict(webToken=access_token)).get(
        f"/api/v1/shippers/{shipper.id}/review/verificationDocs",
    )

    assert response.status_code == 200, response.text
    response_data = response.json()
    assert response_data["code"] == 200
    assert response_data["msg"] == "Verification Docs Retrieved"

    data = response_data["data"]
    assert data["idFront"] == f"https://mock-s3/{shipper.id}/{timestamp}/id_front.jpg"
    assert data["idBack"] == f"https://mock-s3/{shipper.id}/{timestamp}/id_back.jpg"
    assert data["licenseFront"] == f"https://mock-s3/{shipper.id}/{timestamp}/license_front.pdf"
    assert data["licenseBack"] == f"https://mock-s3/{shipper.id}/{timestamp}/license_back.png"
