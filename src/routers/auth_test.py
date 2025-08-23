from __future__ import annotations

from typing import Iterator
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.main import app
from src.model.shipper import Shipper
from src.model.verification_code import VerificationCode
from src.routers.auth import verify_password

test_client = TestClient(app)


def test_send_code_type_2_404(test_db_session: Session, mock_send_email: Iterator[MagicMock]) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": "test@example.com", "codeType": 2, "userType": "shipper"},
    )
    assert response.status_code == 404, response.text
    assert response.json() == {"code": 404, "msg": "Account not found", "data": None}


def test_send_code_type_1_400(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": base_shippers[0].email, "codeType": 1, "userType": "shipper"},
    )
    assert response.status_code == 409, response.text
    assert response.json() == {"code": 409, "msg": "User exists already", "data": None}


def test_send_code_type_3_404(test_db_session: Session) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": "test@example.com", "codeType": 3, "userType": "shipper"},
    )
    assert response.status_code == 404, response.text
    assert response.json() == {"code": 404, "msg": "Account not found", "data": None}


def test_send_code_type_3_ok(
    test_db_session: Session, mock_send_email: Iterator[MagicMock], base_shippers: tuple[Shipper, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": "test@example.com", "codeType": 3, "userType": "shipper"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"code": 200, "msg": "Verification code sent", "data": None}


def test_send_code_type_1_ok(test_db_session: Session, mock_send_email: Iterator[MagicMock]) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": "test@example.com", "codeType": 1, "userType": "shipper"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"code": 200, "msg": "Verification code sent", "data": None}


def test_send_code_type_2_ok(
    test_db_session: Session, mock_send_email: Iterator[MagicMock], base_shippers: tuple[Shipper, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/sendVerificationCode",
        json={"email": "test@example.com", "codeType": 2, "userType": "shipper"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"code": 200, "msg": "Verification code sent", "data": None}


def test_login_404(test_db_session: Session) -> None:
    response = test_client.post(
        "api/v1/auth/login",
        json={"email": "test@example.com", "password": "test12314!", "userType": "shipper"},
    )
    assert response.status_code == 404, response.text


def test_login_ok(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.post(
        "api/v1/auth/login",
        json={"email": "test@example.com", "password": "testpassword1234!", "userType": "shipper"},
    )
    assert response.status_code == 200, response.text


def test_login_401(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.post(
        "api/v1/auth/login",
        json={"email": "test@example.com", "password": "testpassword1234", "userType": "shipper"},
    )
    assert response.status_code == 401, response.text


def test_login_code_ok(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], base_verification_codes: tuple[VerificationCode, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/loginWithCode",
        json={"email": "test@example.com", "code": base_verification_codes[0].code, "userType": "shipper"},
    )
    assert response.status_code == 200, response.text


def test_login_code_404(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], base_verification_codes: tuple[VerificationCode, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/loginWithCode",
        json={"email": "randome@random.com", "code": 333333, "userType": "shipper"},
    )
    assert response.status_code == 404, response.text
    assert response.json() == {"code": 404, "msg": "Account not found", "data": None}


def test_login_code_401(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], base_verification_codes: tuple[VerificationCode, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/loginWithCode",
        json={"email": base_verification_codes[0].email, "code": 333333, "userType": "shipper"},
    )
    assert response.status_code == 401, response.text
    assert response.json() == {"code": 401, "msg": "Invalid verification code", "data": None}


def test_login_code_401_email_mismatch(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], base_verification_codes: tuple[VerificationCode, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/loginWithCode",
        json={"email": base_shippers[1].email, "code": base_verification_codes[0].code, "userType": "shipper"},
    )
    assert response.status_code == 401, response.text
    assert response.json() == {"code": 401, "msg": "Invalid verification code", "data": None}


def test_login_code_401_expired_code(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], base_verification_codes: tuple[VerificationCode, ...]
) -> None:
    response = test_client.post(
        "api/v1/auth/loginWithCode",
        json={"email": base_shippers[0].email, "code": base_verification_codes[1].code, "userType": "shipper"},
    )
    assert response.status_code == 401, response.text
    assert response.json() == {"code": 401, "msg": "Expired verification code", "data": None}


def test_change_password_ok(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.put(
        "api/v1/auth/changePassword",
        json={
            "email": base_shippers[0].email,
            "password": "testpassword1234!",
            "newPass": "newPass1234!",
            "userType": "shipper",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"code": 200, "msg": "Password changed successfully", "data": None}
    updated_shipper = base_shippers[0]
    test_db_session.refresh(updated_shipper)
    assert verify_password("newPass1234!", updated_shipper.account_password)


def test_change_password_failed_401(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.put(
        "api/v1/auth/changePassword",
        json={
            "email": base_shippers[0].email,
            "password": "testpassword1234",
            "newPass": "newPass1234!",
            "userType": "shipper",
        },
    )
    assert response.status_code == 401, response.text
    assert response.json() == {"code": 401, "msg": "Invalid credentials", "data": None}


def test_change_password_failed_422_invalid_new_password(
    test_db_session: Session, base_shippers: tuple[Shipper, ...]
) -> None:
    response = test_client.put(
        "api/v1/auth/changePassword",
        json={
            "email": base_shippers[0].email,
            "password": "testpassword1234!",
            "newPass": "12345678",
            "userType": "shipper",
        },
    )
    assert response.status_code == 422, response.text
    assert (
        response.json()["detail"][0]["msg"]
        == "Value error, Password must be at least 8 chars, include upper and lower case "
        "letters, a number, and a special char (~!@#$%^&*_+-=)"
    )


def test_change_password_failed_404(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    response = test_client.put(
        "api/v1/auth/changePassword",
        json={
            "email": "test123@test.com",
            "password": "testpassword1234",
            "newPass": "newPass1234!",
            "userType": "shipper",
        },
    )
    assert response.status_code == 404, response.text
    assert response.json() == {"code": 404, "msg": "Account not found", "data": None}
