from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import UserType
from src.model.device import Device
from src.model.shipper import Shipper
from src.routers.auth import create_access_token


def _shipper_headers(shipper: Shipper) -> dict[str, str]:
    token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": UserType.Shipper.value,
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=token)


def test_add_device(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    shipper = base_shippers[0]
    headers = _shipper_headers(shipper)

    resp = get_test_client(headers).post(
        "/api/v1/devices",
        json={
            "user_id": str(shipper.id),
            "platform": "android",
            "fcm_token": "token1",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["msg"] == "Device added"

    device = (
        test_db_session.query(Device)
        .filter(
            Device.user_id == str(shipper.id),
            Device.user_type == UserType.Shipper,
            Device.platform == "android",
        )
        .one()
    )
    assert device.fcm_token == "token1"


def test_update_device(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    shipper = base_shippers[0]
    device = Device(
        user_id=str(shipper.id),
        user_type=UserType.Shipper,
        platform="android",
        fcm_token="old",
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(device)
    test_db_session.commit()

    headers = _shipper_headers(shipper)
    resp = get_test_client(headers).post(
        "/api/v1/devices",
        json={
            "user_id": str(shipper.id),
            "platform": "android",
            "fcm_token": "new",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["msg"] == "Device updated"

    test_db_session.refresh(device)
    assert device.fcm_token == "new"


def test_add_device_unauthenticated(base_shippers: tuple[Shipper, ...]) -> None:
    shipper = base_shippers[0]
    resp = get_test_client().post(
        "/api/v1/devices",
        json={
            "user_id": str(shipper.id),
            "platform": "android",
            "fcm_token": "token1",
        },
    )
    assert resp.status_code == 401, resp.text
    assert resp.json()["msg"] == "Missing AccessToken"
