from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.core.dt import now_utc
from src.model.driver import Driver
from src.model.driver_location import DriverLocation
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.routers.auth import create_access_token
from src.schemas.common import LatLng
from src.schemas.location import DriverLocationCreate


@pytest.fixture
def driver_locations(
    test_db_session: Session, base_drivers: tuple[Driver, ...], base_shipments: tuple[Shipment, ...]
) -> tuple[DriverLocation, ...]:
    loc1 = DriverLocation(
        driver_id=base_drivers[0].id,
        shipment_id=base_shipments[0].id,
        coords=LatLng(latitude=9.0, longitude=38.0),
        recorded_at=now_utc() - timedelta(minutes=5),
        created_by=1,
        updated_by=1,
    )
    loc2 = DriverLocation(
        driver_id=base_drivers[0].id,
        shipment_id=base_shipments[0].id,
        coords=LatLng(latitude=9.1, longitude=38.1),
        recorded_at=now_utc(),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(loc1)
    test_db_session.add(loc2)
    test_db_session.commit()
    return loc1, loc2


def _driver_headers(driver: Driver) -> dict[str, str]:
    token = create_access_token(
        data={"sub": str(driver.id), "user_type": "driver", "email": driver.email},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=token)


def _shipper_headers(shipper: Shipper) -> dict[str, str]:
    token = create_access_token(
        data={"sub": str(shipper.id), "user_type": "shipper", "email": shipper.email},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=token)


def _transporter_headers(transporter: Transporter) -> dict[str, str]:
    token = create_access_token(
        data={"sub": str(transporter.id), "user_type": "transporter", "email": transporter.company_email},
        expires_delta=timedelta(days=1),
    )
    return dict(webToken=token)


def test_post_location_success(
    test_db_session: Session, base_drivers: tuple[Driver, ...], base_shipments: tuple[Shipment, ...]
) -> None:
    headers = _driver_headers(base_drivers[0])
    location_create = DriverLocationCreate(
        shipment_id=base_shipments[0].id,
        coords=LatLng(latitude=9.0, longitude=38.0),
        recorded_at=now_utc(),
    )
    response = get_test_client(headers).post(
        "/api/v1/locations",
        json=json.loads(location_create.model_dump_json(by_alias=True, exclude_unset=True)),
    )
    assert response.status_code == 200, response.text
    resp = response.json()
    assert resp["data"]["driverId"] == base_drivers[0].id
    assert resp["data"]["coords"] == location_create.coords.model_dump()

    loc = (
        test_db_session.query(DriverLocation)
        .filter(DriverLocation.driver_id == base_drivers[0].id)
        .order_by(DriverLocation.id.desc())
        .first()
    )
    assert loc is not None
    assert loc.shipment_id == base_shipments[0].id
    assert loc.coords.latitude == location_create.coords.latitude
    assert loc.coords.longitude == location_create.coords.longitude


def test_post_location_use_active_shipment(
    test_db_session: Session, base_drivers: tuple[Driver, ...], base_shipments: tuple[Shipment, ...]
) -> None:
    driver = base_drivers[0]
    driver.active_shipment_id = base_shipments[0].id
    test_db_session.commit()

    headers = _driver_headers(driver)
    location_create = DriverLocationCreate(
        coords=LatLng(latitude=1.0, longitude=2.0),
        recorded_at=now_utc(),
    )
    response = get_test_client(headers).post(
        "/api/v1/locations",
        json=json.loads(location_create.model_dump_json(by_alias=True, exclude_unset=True)),
    )
    assert response.status_code == 200, response.text
    loc = (
        test_db_session.query(DriverLocation)
        .filter(DriverLocation.driver_id == driver.id)
        .order_by(DriverLocation.id.desc())
        .first()
    )
    assert loc is not None
    assert loc.shipment_id == driver.active_shipment_id


def test_get_locations_shipper(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    base_shipments: tuple[Shipment, ...],
    driver_locations: tuple[DriverLocation, ...],
) -> None:
    headers = _shipper_headers(base_shippers[0])
    response = get_test_client(headers).get(f"/api/v1/locations/shipments/{base_shipments[0].id}")
    assert response.status_code == 200, response.text
    resp = response.json()
    assert len(resp["data"]) >= 2


def test_get_locations_transporter(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    driver_locations: tuple[DriverLocation, ...],
) -> None:
    headers = _transporter_headers(base_transporters[0])
    response = get_test_client(headers).get(f"/api/v1/locations/shipments/{base_shipments[0].id}")
    assert response.status_code == 200, response.text
    resp = response.json()
    assert len(resp["data"]) >= 2


def test_get_locations_transporter_unauthorized(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    driver_locations: tuple[DriverLocation, ...],
) -> None:
    headers = _transporter_headers(base_transporters[1])
    response = get_test_client(headers).get(f"/api/v1/locations/shipments/{base_shipments[0].id}")
    assert response.status_code == 403, response.text

def test_get_shipment_path(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    base_shipments: tuple[Shipment, ...],
    driver_locations: tuple[DriverLocation, ...],
) -> None:
    headers = _shipper_headers(base_shippers[0])
    response = get_test_client(headers).get(
        f"/api/v1/locations/shipments/{base_shipments[0].id}/path"
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert isinstance(data["encodedPolyline"], str)
    assert data["pointCount"] >= 2
