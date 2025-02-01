import json
from datetime import date
from datetime import timedelta

from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import LoadPriority
from src.constants import ShippingStatus
from src.constants import TruckType
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.routers.auth import create_access_token
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentCreate


def test_base_rate_calculation(base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_base_rate_req = ShipmentBase(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="test city pickup",
        delivery_city="test city delivery",
        load_priority=LoadPriority.Normal,
    )
    data = json.loads(shipment_base_rate_req.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    response = get_test_client(cookies=dict(accessToken=access_token)).post(
        "/api/v1/shipments/calculateBaseRate", json=data
    )
    assert response.status_code == 200, response.text
    response_body = response.json()

    assert response_body["code"] == 200
    assert response_body["msg"] == "Base Rate and Duration Calculated"
    assert response_body["data"]["shipperId"] == str(base_shippers[0].id)


def test_base_rate_calculation_failed(base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_base_rate_req = ShipmentBase(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="test city pickup",
        delivery_city="test city delivery",
        load_priority=LoadPriority.Normal,
    )
    data = json.loads(shipment_base_rate_req.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    data["extraField"] = "hello"
    response = get_test_client(cookies=dict(accessToken=access_token)).post(
        "/api/v1/shipments/calculateBaseRate", json=data
    )
    assert response.status_code == 422, response.text


def test_create_shipment(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="test city pickup",
        delivery_city="test city delivery",
        load_priority=LoadPriority.Normal,
        base_rate=1000000,
        pickup_date=date(2025, 1, 5),
        delivery_date=date(2025, 1, 7),
    )
    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    response = get_test_client(cookies=dict(accessToken=access_token)).post("/api/v1/shipments", json=data)
    assert response.status_code == 200, response.text

    response_body = response.json()
    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.Upcoming
    assert shipment.base_rate == shipment_create.base_rate
    assert shipment.pickup_date == shipment_create.pickup_date


def test_create_shipment_failed(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="test city pickup",
        delivery_city="test city delivery",
        load_priority=LoadPriority.Normal,
        base_rate=1000000,
        pickup_date=date(2025, 1, 5),
        delivery_date=date(2025, 1, 7),
    )
    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))
    data["hello"] = "world"
    response = get_test_client(cookies=dict(accessToken=access_token)).post("/api/v1/shipments", json=data)
    assert response.status_code == 422, response.text


def test_create_shipment_with_facilities_successful(
    test_db_session: Session, base_shippers: tuple[Shipper, ...]
) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))

    shipment_create = ShipmentCreate(
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="Test City Pickup",
        delivery_city="Test City Delivery",
        load_priority=LoadPriority.Normal,
        base_rate=1000000,
        pickup_date=date(2025, 1, 5),
        delivery_date=date(2025, 1, 7),
        pickup_facility=FacilityDetails(
            name="Pickup name",
            address="123 Pickup St",
            contact_name="Pickup Contact",
            contact_phone_number="1234567890",
            contact_email="pickup@example.com",
            scheduling_preference="first come first served",
            notes="Pickup note",
        ),
        delivery_facility=FacilityDetails(
            name="Delivery name",
            address="456 Delivery Ave",
            contact_name="Delivery Contact",
            contact_phone_number="0987654321",
            contact_email="delivery@example.com",
            scheduling_preference="appointment",
            notes="Delivery note",
        ),
    )

    data = json.loads(shipment_create.model_dump_json(by_alias=True, exclude_unset=True, exclude_none=True))

    response = get_test_client(cookies={"accessToken": access_token}).post("/api/v1/shipments", json=data)
    assert response.status_code == 200, response.text

    response_body = response.json()
    shipment_data = response_body.get("data", {})
    assert shipment_data is not None, "No shipment data returned in response"

    assert shipment_data["shippingStatus"] == ShippingStatus.Upcoming
    assert shipment_data["baseRate"] == shipment_create.base_rate
    assert shipment_data["pickupDate"] == shipment_create.pickup_date.isoformat()
    assert shipment_data["deliveryDate"] == shipment_create.delivery_date.isoformat()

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

    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.Upcoming
    assert shipment.pickup_city == "Test City Pickup"
    assert shipment.delivery_city == "Test City Delivery"
    assert shipment.pickup_facility.address == "123 Pickup St"
