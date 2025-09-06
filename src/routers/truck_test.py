from __future__ import annotations

from datetime import timedelta
from typing import Iterator
from unittest.mock import MagicMock

from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import TruckStatus
from src.constants import TruckType
from src.model.shipment import Shipment
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.auth import create_access_token
from uuid import uuid4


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


def test_add_truck_success(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    headers = _auth_headers(base_transporters[0])
    data = {
        "truckType": TruckType.Trailer,
        "vin": "12345678901234567",
        "plateNumber": "ABC123",
        "registrationDate": "2025-01-01",
        "capacityQuintal": 200,
        "transporterId": base_transporters[0].id,
    }
    response = get_test_client(headers).post("/api/v1/trucks", json=data)
    assert response.status_code == 200, response.text
    response_body = response.json()

    assert response_body["data"]["status"] == TruckStatus.INACTIVE.value
    assert response_body["data"]["truckType"] == TruckType.Trailer.value
    assert response_body["data"]["vin"] == "12345678901234567"
    assert response_body["data"]["plateNumber"] == "ABC123"
    assert response_body["data"]["registrationDate"] == "2025-01-01"
    assert response_body["data"]["capacityQuintal"] == 200

    new_truck = test_db_session.query(Truck).filter(Truck.vin == "12345678901234567").one()
    assert new_truck.capacity_quintal == 200
    assert new_truck.truck_type == TruckType.Trailer.value


def test_get_truck_by_id_success(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    truck = base_trucks[0]
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).get(f"/api/v1/trucks/{truck.id}")
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["code"] == 200
    assert response_body["msg"] == "Truck retrieved"
    assert response_body["data"]["id"] == truck.id


def test_get_truck_by_id_not_found(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).get("/api/v1/trucks/999999")
    assert response.status_code == 404, response.text
    assert response.json()["msg"] == "Truck not found"


def test_add_truck_duplicate(
    test_db_session: Session, base_transporters: tuple[Transporter, ...], base_trucks: tuple[Truck, ...]
) -> None:
    headers = _auth_headers(base_transporters[0])
    data = {
        "truckType": TruckType.Flatbed,
        "vin": base_trucks[0].vin,
        "plateNumber": "XYZ999",
        "registrationDate": "2025-01-01",
        "capacityQuintal": 100,
        "transporterId": base_transporters[0].id,
    }
    response = get_test_client(headers).post("/api/v1/trucks", json=data)
    assert response.status_code == 409, response.text
    assert response.json()["msg"] == "A truck with the same VIN or plate number already exists."


def test_add_truck_not_authorized(test_db_session: Session, base_transporters: tuple[Transporter, ...]) -> None:
    headers = _auth_headers(base_transporters[0])
    data = {
        "truckType": TruckType.Flatbed,
        "vin": "98765432109876543",
        "plateNumber": "ZZZ111",
        "registrationDate": "2025-01-01",
        "capacityQuintal": 100,
        "transporterId": 9999,
    }
    response = get_test_client(headers).post("/api/v1/trucks", json=data)
    assert response.status_code == 401, response.text
    assert response.json()["msg"] == "Not Authorized"


def test_deactivate_truck_no_libre(
    test_db_session: Session, base_transporters: tuple[Transporter, ...], base_trucks: tuple[Truck, ...]
) -> None:
    truck = base_trucks[0]
    truck.libre_key = None
    test_db_session.commit()
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).patch(f"/api/v1/trucks/{truck.id}/deactivate")
    assert response.status_code == 422, response.text
    assert response.json()["msg"] == "No libre document"


def test_deactivate_truck_success(
    test_db_session: Session, base_transporters: tuple[Transporter, ...], base_trucks: tuple[Truck, ...]
) -> None:
    truck = base_trucks[0]
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).patch(f"/api/v1/trucks/{truck.id}/deactivate")
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == TruckStatus.INACTIVE.value


def test_activate_truck_no_libre(
    test_db_session: Session, base_transporters: tuple[Transporter, ...], base_trucks: tuple[Truck, ...]
) -> None:
    truck = base_trucks[1]
    truck.libre_key = None
    test_db_session.commit()
    headers = _auth_headers(base_transporters[1])
    response = get_test_client(headers).patch(f"/api/v1/trucks/{truck.id}/activate")
    assert response.status_code == 422, response.text
    assert response.json()["msg"] == "No libre document"


def test_activate_truck_success(
    test_db_session: Session, base_transporters: tuple[Transporter, ...], base_trucks: tuple[Truck, ...]
) -> None:
    truck = base_trucks[1]
    truck.status = TruckStatus.INACTIVE
    test_db_session.commit()
    headers = _auth_headers(base_transporters[1])
    response = get_test_client(headers).patch(f"/api/v1/trucks/{truck.id}/activate")
    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == TruckStatus.ACTIVE.value


def test_upload_libre_invalid_type(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    s3_client_mock: Iterator[MagicMock],
) -> None:
    headers = _auth_headers(base_transporters[0])
    files = {"libre": ("libre.txt", b"fake", "text/plain")}
    response = get_test_client(headers).post(f"/api/v1/trucks/{base_trucks[0].id}/libre", files=files)
    assert response.status_code == 400, response.text
    assert "Unsupported file type" in response.json()["msg"]


def test_upload_libre_success(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    s3_client_mock: Iterator[MagicMock],
) -> None:
    headers = _auth_headers(base_transporters[0])
    files = {"libre": ("libre.pdf", b"pdfdata", "application/pdf")}
    s3_client_mock.upload_file = MagicMock()  # type: ignore[attr-defined]
    response = get_test_client(headers).post(f"/api/v1/trucks/{base_trucks[0].id}/libre", files=files)
    assert response.status_code == 200, response.text
    s3_client_mock.upload_file.assert_called_once()  # type: ignore[attr-defined]


def test_get_truck_shipments(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    truck = base_trucks[0]
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).get(f"/api/v1/trucks/{truck.id}/shipments")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["data"]["list"]) >= 1


def test_get_truck_shipment_by_id(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    truck = base_trucks[0]
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).get(f"/api/v1/trucks/{truck.id}/shipments/{base_shipments[0].id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["id"] == str(base_shipments[0].id)


def test_search_trucks(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_trucks: tuple[Truck, ...],
) -> None:
    headers = _auth_headers(base_transporters[0])
    query = base_trucks[0].vin[:5]
    response = get_test_client(headers).get(f"/api/v1/trucks/search?q={query}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["msg"] == "Trucks retrieved based on search"
    assert any(t["id"] == base_trucks[0].id for t in body["data"]["list"])


def test_search_trucks_no_match(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> None:
    headers = _auth_headers(base_transporters[0])
    response = get_test_client(headers).get("/api/v1/trucks/search?q=nomatch")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["list"] == []
