from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.main import app
from src.model.gps_device import GpsDevice
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.auth import create_access_token
from src.schemas.truck_gps import TruckGpsAssignmentPayload
from src.schemas.truck_gps import TruckGpsUnAssignmentPayload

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


# def test_get_gps_devices(test_db_session: Session, base_gps_devices: tuple[GpsDevice, ...]) -> None:
#     response = get_test_client().get("/api/v1/gps/devices")
#     assert response.status_code == 200, response.text
#     response_body = response.json()
#     assert response_body["code"] == 200
#     assert response_body["msg"] == "gps devices retrieved"
#     assert len(response_body["data"]["list"]) >= 1


# def test_get_gps_device_by_id(test_db_session: Session, base_gps_devices: tuple[GpsDevice, ...]) -> None:
#     gps_device = base_gps_devices[0]
#     response = get_test_client().get(f"/api/v1/gps/devices/{gps_device.id}")
#     assert response.status_code == 200, response.text
#     response_body = response.json()
#     assert response_body["code"] == 200
#     assert response_body["msg"] == ""
#     assert response_body["data"]["imeiNumber"] == gps_device.imei_number


# def test_get_gps_device_by_id_not_found(test_db_session: Session) -> None:
#     response = get_test_client().get("/api/v1/gps/devices/1222")
#     assert response.status_code == 404, response.text
#     response_body = response.json()
#     assert response_body["msg"] == "Gps device not found"


def test_assign_gps_to_truck_success(
    base_trucks: tuple[Truck, ...],
    base_gps_devices: tuple[GpsDevice, ...],
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    truck = base_trucks[0]
    gps_device = base_gps_devices[0]
    truck_gps_assignment_payload = TruckGpsAssignmentPayload(truck_id=truck.id, gps_device_id=gps_device.id)

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/assign-gps", json=truck_gps_assignment_payload.model_dump()
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 201
    assert response_body["msg"] == "successfully assigned GPS device to truck"


def test_assign_gps_to_truck_duplicate(
    base_trucks: tuple[Truck, ...],
    base_gps_devices: tuple[GpsDevice, ...],
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    truck = base_trucks[0]
    gps_device = base_gps_devices[0]

    payload = TruckGpsAssignmentPayload(truck_id=truck.id, gps_device_id=gps_device.id)
    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/assign-gps", json=payload.model_dump()
    )
    assert response.status_code == 200

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/assign-gps", json=payload.model_dump()
    )
    assert response.status_code == 400
    response_body = response.json()
    assert response_body["code"] == 400
    assert response_body["msg"] == "Truck already has an active GPS device"


def test_unassign_gps_from_truck_success(
    base_trucks: tuple[Truck, ...],
    base_gps_devices: tuple[GpsDevice, ...],
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    truck = base_trucks[0]
    gps_device = base_gps_devices[0]

    payload = TruckGpsAssignmentPayload(truck_id=truck.id, gps_device_id=gps_device.id)
    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/assign-gps", json=payload.model_dump()
    )

    assert response.status_code == 200

    truck_gps_unassignment_payload = TruckGpsUnAssignmentPayload(
        truck_id=truck.id, gps_device_id=gps_device.id, unassigned_reason="truck is not avaliable anymore"
    )

    response2 = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/unassign-gps", json=truck_gps_unassignment_payload.model_dump()
    )

    assert response2.status_code == 200
    response_body = response2.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Successfully unassigned GPS device from truck"


def test_unassign_gps_from_truck_failure(
    base_trucks: tuple[Truck, ...],
    base_gps_devices: tuple[GpsDevice, ...],
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    truck = base_trucks[0]
    gps_device = base_gps_devices[0]

    truck_gps_unassignment_payload = TruckGpsUnAssignmentPayload(
        truck_id=truck.id, gps_device_id=gps_device.id, unassigned_reason="truck is not avaliable anymore"
    )

    response = get_test_client(_transporter_headers(base_transporters[0])).post(
        "/api/v1/gps/trucks/unassign-gps", json=truck_gps_unassignment_payload.model_dump()
    )
    assert response.status_code == 400, response.text
    response_body = response.json()
    assert response_body["code"] == 400
    assert response_body["msg"] == "Truck has no active GPS device assigned"
