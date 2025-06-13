from __future__ import annotations

import asyncio
import json
from datetime import date
from datetime import timedelta
from typing import Iterator
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from src.clients.google_maps import GoogleMapsClient
from src.conftest import get_test_client
from src.constants import LoadPriority
from src.constants import ShipmentActivityType
from src.constants import ShippingStatus
from src.constants import TruckType
from src.core.dt import now_utc
from src.core.dt import now_utc_date
from src.jobs.check_shipment_offer import CheckShipmentOfferJob
from src.jobs.dispatch_shipment import DispatchShipmentJob
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.routers.auth import create_access_token
from src.routers.shipment import generate_reference_number
from src.schemas.common import LatLng
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import PackagingDetails
from src.schemas.shipment import PackagingType
from src.schemas.shipment import RouteInfo
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentCreate
from src.schemas.shipment import ShipmentDetails
from src.schemas.shipment import ShipmentFacilityUpdate


@pytest.fixture
def shipment_offers(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
) -> tuple[ShipmentOffer, ...]:
    shipment_offer1 = ShipmentOffer(
        shipment_id=base_shipments[3].id,
        transporter_id=base_transporters[0].id,
        offered_at=now_utc(),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(shipment_offer1)
    test_db_session.commit()

    return (shipment_offer1,)


@pytest.fixture
def shipments(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> tuple[Shipment, ...]:
    shipment1 = Shipment(
        reference_number=generate_reference_number(),
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        pickup_date=date(2025, 1, 9),
        delivery_date=date(2025, 1, 11),
        base_rate=100000.0,
        weights=300,
        returning_container=False,
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
        shipping_status=ShippingStatus.NeedsAttention,
        pickup_facility=FacilityDetails(country="test pc", region="test pr", address="hello pickup"),
        delivery_facility=FacilityDetails(country="test dc", region="test dr", address="hello delivery"),
        created_by=1,
        updated_by=1,
    )
    shipment2 = Shipment(
        reference_number=generate_reference_number(),
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        pickup_date=now_utc_date() + timedelta(days=2),
        delivery_date=now_utc_date() + timedelta(days=4),
        base_rate=100000.0,
        weights=300,
        returning_container=False,
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
        is_finalized=True,
        shipping_status=ShippingStatus.Upcoming,
        pickup_facility=FacilityDetails(country="test pc", region="test pr", address="hello pickup"),
        delivery_facility=FacilityDetails(country="test dc", region="test dr", address="hello delivery"),
        created_by=1,
        updated_by=1,
    )

    shipment3 = Shipment(
        reference_number=generate_reference_number(),
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        pickup_date=now_utc_date(),
        delivery_date=now_utc_date() + timedelta(days=2),
        base_rate=100000.0,
        weights=300,
        returning_container=False,
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
        is_finalized=True,
        shipping_status=ShippingStatus.Upcoming,
        pickup_facility=FacilityDetails(country="test pc", region="test pr", address="hello pickup"),
        delivery_facility=FacilityDetails(country="test dc", region="test dr", address="hello delivery"),
        shipment_details=ShipmentDetails(
            customer_reference_number="WT-asfasdf",
            bill_of_lading_number="BOL1234",
            commodity="Raw Materials",
            packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
            pickup_number="Pickup1234",
            delivery_number="Delivery1234",
        ),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(shipment1)
    test_db_session.add(shipment2)
    test_db_session.add(shipment3)
    test_db_session.commit()

    return shipment1, shipment2, shipment3


def test_base_rate_calculation(base_shippers: tuple[Shipper, ...], google_maps_mock: GoogleMapsClient) -> None:
    google_maps_mock.get_route_distance_time.return_value = RouteInfo(  # type: ignore[attr-defined]
        origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
        destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
        distance=880.0,
        duration=2,
    )

    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_base_rate_req = ShipmentBase(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_facility=FacilityDetails(country="Djibouti", region="Djibouti City", address="Port of Doraleh"),
        delivery_facility=FacilityDetails(country="Ethiopia", region="Addis Ababa", address="Kality Port"),
        load_priority=LoadPriority.Normal,
        weights=250,
        returning_container=True,
    )
    data = json.loads(shipment_base_rate_req.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        "/api/v1/shipments/calculateBaseRate", json=data
    )
    assert response.status_code == 200, response.text
    response_body = response.json()

    assert response_body["code"] == 200
    assert response_body["msg"] == "Base Rate Calculated"
    assert response_body["data"]["shipperId"] == str(base_shippers[0].id)
    assert response_body["data"]["deliveryFacility"]["country"] == "Ethiopia"
    assert response_body["data"]["deliveryFacility"]["region"] == "Addis Ababa"
    assert response_body["data"]["baseRate"] == 360000


def test_base_rate_calculation_failed(base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_base_rate_req = ShipmentBase(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_facility=FacilityDetails(country="Djibouti", region="Djibouti City", address="Port of Doraleh"),
        delivery_facility=FacilityDetails(country="Ethiopia", region="Addis Ababa", address="Kality Port"),
        load_priority=LoadPriority.Normal,
        weights=250,
        returning_container=True,
    )
    data = json.loads(shipment_base_rate_req.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    data["extraField"] = "hello"
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        "/api/v1/shipments/calculateBaseRate", json=data
    )
    assert response.status_code == 422, response.text


def test_create_shipment(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_facility=FacilityDetails(country="Djibouti", region="Djibouti City", address="Port of Doraleh"),
        delivery_facility=FacilityDetails(country="Ethiopia", region="Addis Ababa", address="Kality Port"),
        load_priority=LoadPriority.Normal,
        weights=250,
        returning_container=True,
        base_rate=217250,
        pickup_date=now_utc_date() + timedelta(days=5),
        delivery_date=now_utc_date() + timedelta(days=5 + 2),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
    )
    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    response = get_test_client(cookies=dict(webToken=access_token)).post("/api/v1/shipments", json=data)
    assert response.status_code == 200, response.text

    response_body = response.json()

    assert response_body["data"]["activities"][0]["type"] == ShipmentActivityType.ShipmentCreated.value

    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.NeedsAttention
    assert shipment.base_rate == shipment_create.base_rate
    assert shipment.pickup_date == shipment_create.pickup_date
    assert len(shipment.activities) == 1
    assert shipment.activities[0].type == ShipmentActivityType.ShipmentCreated


def test_create_shipment_failed(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_facility=FacilityDetails(country="Djibouti", region="Djibouti City", address="Port of Doraleh"),
        delivery_facility=FacilityDetails(country="Ethiopia", region="Addis Ababa", address="Kality Port"),
        load_priority=LoadPriority.Normal,
        weights=250,
        returning_container=True,
        base_rate=217250,
        pickup_date=now_utc_date() + timedelta(days=5),
        delivery_date=now_utc_date() + timedelta(days=5 + 2),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
    )
    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    data["hello"] = "world"
    response = get_test_client(cookies=dict(webToken=access_token)).post("/api/v1/shipments", json=data)
    assert response.status_code == 422, response.text


def test_create_shipment_with_facilities_successful(
    test_db_session: Session, base_shippers: tuple[Shipper, ...]
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        weights=250,
        returning_container=True,
        base_rate=217250,
        pickup_date=now_utc_date() + timedelta(days=5),
        delivery_date=now_utc_date() + timedelta(days=5 + 2),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
            destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
            distance=880.0,
            duration=2,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="Port of Doraleh",
            name="Pickup name",
            contact_name="Pickup Contact",
            contact_phone_number="1234567890",
            contact_email="pickup@example.com",
            scheduling_preference="first come first served",
            notes="Pickup note",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="Kality Port",
            name="Delivery name",
            contact_name="Delivery Contact",
            contact_phone_number="0987654321",
            contact_email="delivery@example.com",
            scheduling_preference="appointment",
            notes="Delivery note",
        ),
    )

    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))

    response = get_test_client(cookies={"webToken": access_token}).post("/api/v1/shipments", json=data)
    assert response.status_code == 200, response.text

    response_body = response.json()
    shipment_data = response_body.get("data", {})
    assert shipment_data is not None, "No shipment data returned in response"

    assert shipment_data["shippingStatus"] == ShippingStatus.NeedsAttention
    assert shipment_data["baseRate"] == shipment_create.base_rate
    assert shipment_data["pickupDate"] == shipment_create.pickup_date.isoformat()
    assert shipment_data["deliveryDate"] == shipment_create.delivery_date.isoformat()

    pickup_facility = shipment_data.get("pickupFacility")
    assert pickup_facility is not None, "No pickup facility data in response"
    assert pickup_facility["address"] == "Port of Doraleh"
    assert pickup_facility["country"] == "Djibouti"
    assert pickup_facility["region"] == "Djibouti City"
    assert pickup_facility["contactName"] == "Pickup Contact"
    assert pickup_facility["contactPhoneNumber"] == "1234567890"
    assert pickup_facility["contactEmail"] == "pickup@example.com"
    assert pickup_facility["schedulingPreference"] == "first come first served"
    assert pickup_facility["notes"] == "Pickup note"

    delivery_facility = shipment_data.get("deliveryFacility")
    assert delivery_facility is not None, "No delivery facility data in response"
    assert delivery_facility["address"] == "Kality Port"
    assert delivery_facility["country"] == "Ethiopia"
    assert delivery_facility["region"] == "Addis Ababa"
    assert delivery_facility["contactName"] == "Delivery Contact"
    assert delivery_facility["contactPhoneNumber"] == "0987654321"
    assert delivery_facility["contactEmail"] == "delivery@example.com"
    assert delivery_facility["schedulingPreference"] == "appointment"
    assert delivery_facility["notes"] == "Delivery note"

    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.NeedsAttention
    assert shipment_create.pickup_facility.country == "Djibouti"
    assert shipment_create.delivery_facility


def test_update_shipment_with_facilities_successful(
    test_db_session: Session,
    google_maps_mock: GoogleMapsClient,
    base_shippers: tuple[Shipper, ...],
    shipments: tuple[Shipment, ...],
) -> None:
    google_maps_mock.get_route_distance_time.return_value = RouteInfo(  # type: ignore[attr-defined]
        origin_coords=LatLng(latitude=11.5938528, longitude=43.1056507),
        destination_coords=LatLng(latitude=8.9409796, longitude=38.7674735),
        distance=880.0,
        duration=2,
    )
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_facility_update = ShipmentFacilityUpdate(
        pickup_facility=FacilityDetails(
            name="Pickup name",
            country="test pickup country",
            region="test pickup region",
            address="123 Pickup St",
            contact_name="Pickup Contact",
            contact_phone_number="1234567890",
            contact_email="pickup@example.com",
            scheduling_preference="first come first served",
            notes="Pickup note",
        ),
        delivery_facility=FacilityDetails(
            name="Delivery name",
            country="test d country",
            region="test d region",
            address="456 Delivery Ave",
            contact_name="Delivery Contact",
            contact_phone_number="0987654321",
            contact_email="delivery@example.com",
            scheduling_preference="appointment",
            notes="Delivery note",
        ),
    )

    data = shipment_facility_update.model_dump(by_alias=True, exclude_unset=True, exclude_none=True)

    response = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{shipments[0].id}/facilities", json=data
    )
    assert response.status_code == 200, response.text

    response_body = response.json()
    shipment_data = response_body.get("data", {})
    assert shipment_data is not None, "No shipment data returned in response"

    assert shipment_data["shippingStatus"] == ShippingStatus.NeedsAttention

    pickup_facility = shipment_data.get("pickupFacility")

    assert pickup_facility is not None, "No pickup facility data in response"
    assert pickup_facility["address"] == "123 Pickup St"
    assert pickup_facility["contactName"] == "Pickup Contact"
    assert pickup_facility["contactPhoneNumber"] == "1234567890"
    assert pickup_facility["contactEmail"] == "pickup@example.com"
    assert pickup_facility["schedulingPreference"] == "first come first served"
    assert pickup_facility["notes"] == "Pickup note"

    delivery_facility = shipment_data.get("deliveryFacility")
    assert delivery_facility is not None, "No delivery facility data in response"
    assert delivery_facility["address"] == "456 Delivery Ave"
    assert delivery_facility["contactName"] == "Delivery Contact"
    assert delivery_facility["contactPhoneNumber"] == "0987654321"
    assert delivery_facility["contactEmail"] == "delivery@example.com"
    assert delivery_facility["schedulingPreference"] == "appointment"
    assert delivery_facility["notes"] == "Delivery note"

    updated_shipment = shipments[0]
    test_db_session.refresh(updated_shipment)
    # test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert updated_shipment.shipper_id == base_shippers[0].id
    assert updated_shipment.shipping_status == ShippingStatus.NeedsAttention
    assert updated_shipment.pickup_facility.address == "123 Pickup St"


def test_finalize_shipment_successful(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    updated_shipment1 = shipments[0]
    assert updated_shipment1.shipping_status == ShippingStatus.NeedsAttention
    assert updated_shipment1.is_finalized is False
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF123",
        bill_of_lading_number="BOL456",
        commodity="Electronics",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
        pickup_number="PU789",
        delivery_number="DE012",
    )

    response = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{shipments[0].id}/finalize",
        json=shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["isFinalized"] is True
    assert response_body["data"]["weights"] == 300
    assert response_body["data"]["shipmentDetails"]["customerReferenceNumber"] == "CUSTREF123"
    assert response_body["data"]["shipmentDetails"]["billOfLadingNumber"] == "BOL456"
    assert response_body["data"]["shipmentDetails"]["commodity"] == "Electronics"
    assert response_body["data"]["shipmentDetails"]["packaging"]["packagingType"] == "Container"
    assert response_body["data"]["shipmentDetails"]["packaging"]["amount"] == 2
    assert response_body["data"]["shipmentDetails"]["pickupNumber"] == "PU789"
    assert response_body["data"]["shipmentDetails"]["deliveryNumber"] == "DE012"
    assert response_body["data"]["shippingStatus"] == ShippingStatus.Upcoming.value
    assert response_body["data"]["activities"][0]["type"] == ShipmentActivityType.MatchingCarrier.value

    test_db_session.refresh(updated_shipment1)
    assert updated_shipment1.is_finalized is True
    assert updated_shipment1.weights == 300
    assert updated_shipment1.shipment_details.bill_of_lading_number == "BOL456"
    assert updated_shipment1.shipment_details.customer_reference_number == "CUSTREF123"
    assert updated_shipment1.shipment_details.commodity == "Electronics"
    assert updated_shipment1.shipment_details.packaging.packaging_type == PackagingType.Container.value
    assert updated_shipment1.shipment_details.packaging.amount == 2
    assert updated_shipment1.shipment_details.pickup_number == "PU789"
    assert updated_shipment1.shipment_details.delivery_number == "DE012"
    assert updated_shipment1.shipping_status == ShippingStatus.Upcoming
    assert len(updated_shipment1.activities) == 1
    assert updated_shipment1.activities[0].type == ShipmentActivityType.MatchingCarrier


def test_finalize_shipment_not_found(base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    # Use a fake shipment ID that should not exist.
    fake_shipment_id = "00000000-0000-0000-0000-000000000000"
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF_NOT_FOUND",
        bill_of_lading_number="BOL_NOT_FOUND",
        commodity="Test Commodity",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=1),
        pickup_number="PU000",
        delivery_number="DE000",
    )

    response = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{fake_shipment_id}/finalize",
        json=shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 404, response.text


def test_finalize_shipment_unauthorized(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    """
    Test that a shipment cannot be finalized by a shipper who does not own it.
    This test assumes that shipments[0] belongs to base_shippers[0].
    """
    # Create an access token for a different shipper.
    # Make sure we have at least two shippers.
    if len(base_shippers) < 2:
        pytest.skip("Not enough shippers to test unauthorized access")

    # Create an access token for a different shipper.
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[1].id),
            "user_type": "shipper",
            "email": base_shippers[1].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF_UNAUTH",
        bill_of_lading_number="BOL_UNAUTH",
        commodity="Unauthorized Commodity",
        packaging=PackagingDetails(packaging_type=PackagingType.Pallet, amount=3),
        pickup_number="PU111",
        delivery_number="DE111",
    )

    response = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{shipments[0].id}/finalize",
        json=shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 403, response.text


def test_finalize_shipment_already_finalized(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    """
    Test that trying to finalize a shipment that is already finalized returns a 400.
    """
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_id = shipments[0].id

    # Build the shipment details payload.
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF123",
        bill_of_lading_number="BOL456",
        commodity="Electronics",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
        pickup_number="PU789",
        delivery_number="DE012",
    )
    data = shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True)

    response1 = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{shipment_id}/finalize", json=data
    )
    assert response1.status_code == 200, response1.text

    response2 = get_test_client(cookies={"webToken": access_token}).put(
        f"/api/v1/shipments/{shipment_id}/finalize", json=data
    )
    assert response2.status_code == 400, response2.text


def test_get_shipments(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get("/api/v1/shipments?pageNo=1&pageSize=20&sortOrder=desc")

    assert response.status_code == 200, response.text
    response_body = response.json()

    # Ensure data is returned as a list
    shipments_data = response_body.get("data")
    assert isinstance(shipments_data["list"], list)

    # Ensure at least one shipment exists
    assert len(shipments_data["list"]) >= 1

    first_shipment = shipments_data["list"][0]
    assert "id" in first_shipment
    assert "referenceNumber" in first_shipment
    assert "shipperId" in first_shipment
    assert first_shipment["shippingStatus"] == ShippingStatus.Upcoming.value


def test_get_shipments_with_status(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get("/api/v1/shipments?shippingStatus=1&pageNo=1&pageSize=20&sortOrder=desc")

    assert response.status_code == 200, response.text
    response_body = response.json()

    # Ensure data is returned as a list
    shipments_data = response_body.get("data")
    assert isinstance(shipments_data["list"], list)

    # Ensure at least one shipment exists
    assert len(shipments_data["list"]) == 2


def test_get_single_shipment(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:

    shipper = base_shippers[0]
    shipment = shipments[0]  # Assume shipments fixture provides at least one shipment

    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get(f"/api/v1/shipments/{shipment.id}")

    assert response.status_code == 200, response.text
    response_body = response.json()

    shipment_data = response_body.get("data")
    assert shipment_data["id"] == str(shipment.id)
    assert shipment_data["referenceNumber"] == shipment.reference_number
    assert shipment_data["shipperId"] == str(shipper.id)
    assert shipment_data["isReturning"] is False


def test_get_nonexistent_shipment(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    shipper = base_shippers[0]
    non_existent_shipment_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get(f"/api/v1/shipments/{non_existent_shipment_id}")

    assert response.status_code == 404, response.text


def test_search_shipments_by_reference(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    """
    Test searching shipments by reference number.
    """
    shipper = base_shippers[0]
    shipment = shipments[0]
    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get(f"/api/v1/shipments/search?q={shipment.reference_number}")

    assert response.status_code == 200, response.text
    response_body = response.json()

    shipments_data = response_body.get("data")
    assert isinstance(shipments_data["list"], list)
    assert len(shipments_data["list"]) >= 1

    matched_shipment = next(
        (s for s in shipments_data["list"] if s["referenceNumber"] == shipment.reference_number), None
    )
    assert matched_shipment is not None


def test_search_shipments_no_match(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    """
    Test searching shipments with a non-matching reference number.
    """
    shipper = base_shippers[0]
    non_existent_reference = "NONEXISTENT123"

    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )

    client = get_test_client(cookies={"webToken": access_token})
    response = client.get(f"/api/v1/shipments/search?q={non_existent_reference}")

    assert response.status_code == 200, response.text
    response_body = response.json()

    shipments_data = response_body.get("data")
    assert isinstance(shipments_data["list"], list)
    assert len(shipments_data["list"]) == 0  # No results expected


def test_shipment_counts(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.get("/api/v1/shipments/counts")
    assert response.status_code == 200, response.text
    response_body = response.json()

    assert response_body["msg"] == "Shipment Counts Returned"
    assert response_body["data"]["total"] == 3
    assert response_body["data"]["needsAttention"] == 1
    assert response_body["data"]["inProgress"] == 0
    assert response_body["data"]["past"] == 0
    assert response_body["data"]["canceled"] == 0
    assert response_body["data"]["upcoming"] == 2


def test_shipment_cancel_failed_within_24_hours(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.put(f"/api/v1/shipments/{shipments[2].id}/cancel")
    assert response.status_code == 403, response.text
    response_body = response.json()
    assert (
        response_body["msg"] == "Finalized shipment cannot be canceled within 24 hours, "
        "please contact customer service for further assistance"
    )
    assert response_body["data"] is None


def test_shipment_cancel_success(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.put(f"/api/v1/shipments/{shipments[1].id}/cancel")
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Shipment Canceled"
    assert response_body["data"]["shippingStatus"] == 4
    updated_shipment = shipments[1]
    test_db_session.refresh(updated_shipment)
    assert updated_shipment.shipping_status == ShippingStatus.Canceled

    assert len(updated_shipment.activities) == 1
    assert updated_shipment.activities[0].type == ShipmentActivityType.ShipmentCanceled


def test_shipment_cancel_needs_attention_good(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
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
    client = get_test_client(cookies={"webToken": access_token})
    response = client.put(f"/api/v1/shipments/{shipments[0].id}/cancel")
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["msg"] == "Shipment Canceled"
    assert response_body["data"]["shippingStatus"] == 4


def test_upload_bol_doc(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    shipper = base_shippers[0]
    shipment = shipments[0]

    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )

    s3_client_mock.upload_file = MagicMock()

    file = {"bol_doc": ("bol.pdf", b"fake-pdf-content", "application/pdf")}

    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shipments/{shipment.id}/bolDoc",
        files=file,
    )

    assert response.status_code == 200, response.text
    response_data = response.json()
    assert response_data["code"] == 200
    assert response_data["msg"] == "BOL uploaded"
    s3_client_mock.upload_file.assert_called_once()

    test_db_session.refresh(shipment)
    assert shipment.uploaded_bol is True


def test_get_bol_doc(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    shipper = base_shippers[0]
    shipment = shipments[0]

    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )

    key = f"{shipment.id}/bol/bol-doc.pdf"

    s3_client_mock.find_object_keys.return_value = {
        "Contents": [{"Key": key, "LastModified": now_utc() - timedelta(days=1)}]
    }
    s3_client_mock.get_presigned_url_read = lambda k: f"https://mock-s3/{k}"

    response = get_test_client(cookies=dict(webToken=access_token)).get(f"/api/v1/shipments/{shipment.id}/bolDoc")

    assert response.status_code == 200, response.text
    response_data = response.json()
    assert response_data["code"] == 200
    assert response_data["msg"] == "BOL Retrieved"
    assert response_data["data"]["docUrl"] == f"https://mock-s3/{key}"


def test_get_bol_doc_transporter_assigned(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    transporter = base_transporters[0]
    shipment = base_shipments[0]

    access_token = create_access_token(
        data={
            "sub": str(transporter.id),
            "user_type": "transporter",
            "email": transporter.company_email,
        },
        expires_delta=timedelta(days=1),
    )

    key = f"{shipment.id}/bol/bol-doc.pdf"

    s3_client_mock.find_object_keys.return_value = {
        "Contents": [{"Key": key, "LastModified": now_utc() - timedelta(days=1)}]
    }
    s3_client_mock.get_presigned_url_read = lambda k: f"https://mock-s3/{k}"

    response = get_test_client(cookies=dict(webToken=access_token)).get(f"/api/v1/shipments/{shipment.id}/bolDoc")

    assert response.status_code == 200, response.text
    response_data = response.json()
    assert response_data["code"] == 200
    assert response_data["msg"] == "BOL Retrieved"
    assert response_data["data"]["docUrl"] == f"https://mock-s3/{key}"


def test_get_bol_doc_transporter_unassigned(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    s3_client_mock: MagicMock,
) -> None:
    transporter = base_transporters[1]
    shipment = base_shipments[0]

    access_token = create_access_token(
        data={
            "sub": str(transporter.id),
            "user_type": "transporter",
            "email": transporter.company_email,
        },
        expires_delta=timedelta(days=1),
    )

    response = get_test_client(cookies=dict(webToken=access_token)).get(f"/api/v1/shipments/{shipment.id}/bolDoc")

    assert response.status_code == 403, response.text


def test_shipment_assignment(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    base_drivers: tuple[Driver, ...],
    base_trucks: tuple[Truck, ...],
    shipment_offers: tuple[ShipmentOffer, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "user_type": "transporter",
            "email": base_transporters[0].company_email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shipments/{base_shipments[3].id}/assignment",
        json={"driver_id": base_drivers[0].id, "truck_id": base_trucks[0].id},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["driver"]["firstName"] == base_drivers[0].first_name
    assert body["data"]["driver"]["lastName"] == base_drivers[0].last_name
    assert body["data"]["driver"]["phoneNumber"] == base_drivers[0].phone_number
    assert body["data"]["truck"]["plateNumber"] == base_trucks[0].plate_number


def test_shipment_assignment_invalid_shipping_status(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    base_drivers: tuple[Driver, ...],
    base_trucks: tuple[Truck, ...],
) -> None:

    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "user_type": "transporter",
            "email": base_transporters[0].company_email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shipments/{base_shipments[2].id}/assignment",
        json={"driver_id": base_drivers[0].id, "truck_id": base_trucks[0].id},
    )

    assert response.status_code == 400, response.text
    body = response.json()
    assert body["msg"] == "Shipment is not allowed to be assigned"


def test_shipment_reject(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    shipment_offers: tuple[ShipmentOffer, ...],
    mock_send_dispatch_email: Iterator[MagicMock],
    base_drivers: tuple[Driver, ...],
    base_trucks: tuple[Truck, ...],
) -> None:
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "user_type": "transporter",
            "email": base_transporters[0].company_email,
        },
        expires_delta=timedelta(days=1),
    )
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shipments/{base_shipments[3].id}/reject",
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["msg"] == "Shipment rejected"
    updated_shipment = base_shipments[3]
    test_db_session.refresh(updated_shipment)

    assert updated_shipment.assigned_transporter_id != base_transporters[0].id


def test_rate_shipment_success(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    shipper = base_shippers[0]
    shipment = base_shipments[2]
    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    payload = {"rating": 5, "review": "great"}
    response = get_test_client(cookies=dict(webToken=access_token)).post(
        f"/api/v1/shipments/{shipment.id}/rating",
        json=payload,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["data"]["rating"] == 5
    test_db_session.refresh(shipment)
    assert shipment.rating == 5
    assert shipment.review == "great"


def test_rate_shipment_twice(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    shipper = base_shippers[0]
    shipment = base_shipments[2]
    access_token = create_access_token(
        data={
            "sub": str(shipper.id),
            "user_type": "shipper",
            "email": shipper.email,
        },
        expires_delta=timedelta(days=1),
    )
    client = get_test_client(cookies=dict(webToken=access_token))
    payload = {"rating": 4}
    resp1 = client.post(f"/api/v1/shipments/{shipment.id}/rating", json=payload)
    assert resp1.status_code == 200, resp1.text
    resp2 = client.post(f"/api/v1/shipments/{shipment.id}/rating", json=payload)
    assert resp2.status_code == 400, resp2.text


def test_finalize_shipment_enqueues_jobs(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    shipments: tuple[Shipment, ...],
):
    access_token = create_access_token(
        data={
            "sub": str(base_shippers[0].id),
            "user_type": "shipper",
            "email": base_shippers[0].email,
        },
        expires_delta=timedelta(days=1),
    )
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF123",
        bill_of_lading_number="BOL456",
        commodity="Electronics",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
        pickup_number="PU789",
        delivery_number="DE012",
    )
    with patch("src.jobs.queue.enqueue_job") as mock_enqueue:
        response = get_test_client(cookies={"webToken": access_token}).put(
            f"/api/v1/shipments/{shipments[0].id}/finalize",
            json=shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True),
        )
        assert response.status_code == 200, response.text
        mock_enqueue.assert_any_call(
            "dispatch_shipment",
            {"shipment_id": str(shipments[0].id)},
        )
        mock_enqueue.assert_any_call(
            "check_shipment_offer",
            {"shipment_id": str(shipments[0].id)},
            delay_seconds=15 * 60,
        )


def test_reject_shipment_enqueues_job(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    shipment_offers: tuple[ShipmentOffer, ...],
):
    access_token = create_access_token(
        data={
            "sub": str(base_transporters[0].id),
            "user_type": "transporter",
            "email": base_transporters[0].company_email,
        },
        expires_delta=timedelta(days=1),
    )
    with patch("src.jobs.queue.enqueue_job") as mock_enqueue:
        response = get_test_client(cookies=dict(webToken=access_token)).post(
            f"/api/v1/shipments/{base_shipments[3].id}/reject",
        )
        assert response.status_code == 200, response.text
        mock_enqueue.assert_called_with(
            "dispatch_shipment",
            {"shipment_id": str(base_shipments[3].id)},
        )


def test_dispatch_and_check_jobs(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
    base_shipments: tuple[Shipment, ...],
    base_drivers: tuple[Driver, ...],
    base_trucks: tuple[Truck, ...],
):
    shipment = base_shipments[3]
    job = DispatchShipmentJob()
    with patch("src.routers.shipment.send_dispatch_notification"), patch("src.routers.shipment.escalate_notification"):
        asyncio.run(job.run({"shipment_id": str(shipment.id)}))

    test_db_session.refresh(shipment)
    assert shipment.assigned_transporter_id == base_transporters[1].id
    offer = (
        test_db_session.query(ShipmentOffer)
        .filter(
            ShipmentOffer.shipment_id == shipment.id,
            ShipmentOffer.transporter_id == base_transporters[1].id,
        )
        .one()
    )
    offer.offered_at = now_utc() - timedelta(minutes=16)
    test_db_session.flush()

    check_job = CheckShipmentOfferJob()
    with patch("src.routers.shipment.send_dispatch_notification"), patch("src.routers.shipment.escalate_notification"):
        asyncio.run(check_job.run({"shipment_id": str(shipment.id)}))

    test_db_session.refresh(offer)
    test_db_session.refresh(shipment)
    assert offer.response_status == ShipmentOfferStatus.REJECTED
    assert shipment.assigned_transporter_id is None
