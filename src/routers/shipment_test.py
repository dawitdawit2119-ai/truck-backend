import json
from datetime import date
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from src.conftest import get_test_client
from src.constants import LoadPriority
from src.constants import ShippingStatus
from src.constants import TruckType
from src.model.address_book_entry import AddressBookEntry
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.routers.auth import create_access_token
from src.routers.shipment import generate_reference_number
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import PackagingDetails
from src.schemas.shipment import PackagingType
from src.schemas.shipment import ShipmentBase
from src.schemas.shipment import ShipmentCreate
from src.schemas.shipment import ShipmentDetails
from src.schemas.shipment import ShipmentFacilityUpdate


@pytest.fixture
def shipments(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> tuple[Shipment, ...]:
    shipment1 = Shipment(
        reference_number=generate_reference_number(),
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        pickup_city="Test pickup city",
        delivery_city="Teset delivery city",
        load_priority=LoadPriority.Normal,
        pickup_date=date(2025, 1, 9),
        delivery_date=date(2025, 1, 11),
        base_rate=100000.0,
        shipping_status=ShippingStatus.NeedsAttention,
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
        created_by=1,
        updated_by=1,
    )

    test_db_session.add(shipment1)
    test_db_session.commit()

    return (shipment1,)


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
    assert shipment.shipping_status == ShippingStatus.NeedsAttention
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
            address="123 Pickup St, Test City Pickup",
            contact_name="Pickup Contact",
            contact_phone_number="1234567890",
            contact_email="pickup@example.com",
            scheduling_preference="first come first served",
            notes="Pickup note",
        ),
        delivery_facility=FacilityDetails(
            name="Delivery name",
            address="456 Delivery Ave, Test City Delivery",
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

    assert shipment_data["shippingStatus"] == ShippingStatus.NeedsAttention
    assert shipment_data["baseRate"] == shipment_create.base_rate
    assert shipment_data["pickupDate"] == shipment_create.pickup_date.isoformat()
    assert shipment_data["deliveryDate"] == shipment_create.delivery_date.isoformat()

    pickup_facility = shipment_data.get("pickupFacility")
    assert pickup_facility is not None, "No pickup facility data in response"
    assert pickup_facility["address"] == "123 Pickup St, Test City Pickup"
    assert pickup_facility["contactName"] == "Pickup Contact"
    assert pickup_facility["contactPhoneNumber"] == "1234567890"
    assert pickup_facility["contactEmail"] == "pickup@example.com"
    assert pickup_facility["schedulingPreference"] == "first come first served"
    assert pickup_facility["notes"] == "Pickup note"

    delivery_facility = shipment_data.get("deliveryFacility")
    assert delivery_facility is not None, "No delivery facility data in response"
    assert delivery_facility["address"] == "456 Delivery Ave, Test City Delivery"
    assert delivery_facility["contactName"] == "Delivery Contact"
    assert delivery_facility["contactPhoneNumber"] == "0987654321"
    assert delivery_facility["contactEmail"] == "delivery@example.com"
    assert delivery_facility["schedulingPreference"] == "appointment"
    assert delivery_facility["notes"] == "Delivery note"

    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.NeedsAttention
    assert shipment.pickup_city == "Test City Pickup"
    assert shipment.delivery_city == "Test City Delivery"
    assert shipment_create.pickup_facility
    assert shipment_create.delivery_facility
    address1 = (
        test_db_session.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == base_shippers[0].id,
            AddressBookEntry.address == shipment_create.pickup_facility.address,
        )
        .one()
    )
    assert address1 is not None
    address2 = (
        test_db_session.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == base_shippers[0].id,
            AddressBookEntry.address == shipment_create.delivery_facility.address,
        )
        .one()
    )
    assert address2 is not None


def test_update_shipment_with_facilities_successful(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_facility_update = ShipmentFacilityUpdate(
        pickup_facility=FacilityDetails(
            name="Pickup name",
            address="123 Pickup St, Test pickup city",
            contact_name="Pickup Contact",
            contact_phone_number="1234567890",
            contact_email="pickup@example.com",
            scheduling_preference="first come first served",
            notes="Pickup note",
        ),
        delivery_facility=FacilityDetails(
            name="Delivery name",
            address="456 Delivery Ave, Teset delivery city",
            contact_name="Delivery Contact",
            contact_phone_number="0987654321",
            contact_email="delivery@example.com",
            scheduling_preference="appointment",
            notes="Delivery note",
        ),
    )

    data = shipment_facility_update.model_dump(by_alias=True, exclude_unset=True, exclude_none=True)

    response = get_test_client(cookies={"accessToken": access_token}).put(
        f"/api/v1/shipments/{shipments[0].id}/facilities", json=data
    )
    assert response.status_code == 200, response.text

    response_body = response.json()
    shipment_data = response_body.get("data", {})
    assert shipment_data is not None, "No shipment data returned in response"

    assert shipment_data["shippingStatus"] == ShippingStatus.NeedsAttention

    pickup_facility = shipment_data.get("pickupFacility")
    assert pickup_facility is not None, "No pickup facility data in response"
    assert pickup_facility["address"] == "123 Pickup St, Test pickup city"
    assert pickup_facility["contactName"] == "Pickup Contact"
    assert pickup_facility["contactPhoneNumber"] == "1234567890"
    assert pickup_facility["contactEmail"] == "pickup@example.com"
    assert pickup_facility["schedulingPreference"] == "first come first served"
    assert pickup_facility["notes"] == "Pickup note"

    delivery_facility = shipment_data.get("deliveryFacility")
    assert delivery_facility is not None, "No delivery facility data in response"
    assert delivery_facility["address"] == "456 Delivery Ave, Teset delivery city"
    assert delivery_facility["contactName"] == "Delivery Contact"
    assert delivery_facility["contactPhoneNumber"] == "0987654321"
    assert delivery_facility["contactEmail"] == "delivery@example.com"
    assert delivery_facility["schedulingPreference"] == "appointment"
    assert delivery_facility["notes"] == "Delivery note"

    shipment = test_db_session.query(Shipment).filter(Shipment.id == response_body["data"]["id"]).one()
    assert shipment.shipper_id == base_shippers[0].id
    assert shipment.shipping_status == ShippingStatus.NeedsAttention
    assert shipment.pickup_city == shipments[0].pickup_city
    assert shipment.delivery_city == shipments[0].delivery_city
    assert shipment.pickup_facility.address == "123 Pickup St"
    address1 = (
        test_db_session.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == base_shippers[0].id,
            AddressBookEntry.address == shipment_facility_update.pickup_facility.address,
        )
        .one()
    )
    assert address1 is not None
    address2 = (
        test_db_session.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == base_shippers[0].id,
            AddressBookEntry.address == shipment_facility_update.delivery_facility.address,
        )
        .one()
    )
    assert address2 is not None


def test_finalize_shipment_successful(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    updated_shipment1 = shipments[0]
    assert updated_shipment1.shipping_status == ShippingStatus.NeedsAttention
    assert updated_shipment1.is_finalized is False
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF123",
        bill_of_lading_number="BOL456",
        weights=1500.75,
        commodity="Electronics",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
        pickup_number="PU789",
        delivery_number="DE012",
    )

    response = get_test_client(cookies={"accessToken": access_token}).put(
        f"/api/v1/shipments/{shipments[0].id}/finalize",
        json=shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True),
    )
    assert response.status_code == 200, response.text
    response_body = response.json()
    assert response_body["data"]["isFinalized"] is True
    assert response_body["data"]["shipmentDetails"]["weights"] == 1500.75
    assert response_body["data"]["shipmentDetails"]["customerReferenceNumber"] == "CUSTREF123"
    assert response_body["data"]["shipmentDetails"]["billOfLadingNumber"] == "BOL456"
    assert response_body["data"]["shipmentDetails"]["commodity"] == "Electronics"
    assert response_body["data"]["shipmentDetails"]["packaging"]["packagingType"] == "Container"
    assert response_body["data"]["shipmentDetails"]["packaging"]["amount"] == 2
    assert response_body["data"]["shipmentDetails"]["pickupNumber"] == "PU789"
    assert response_body["data"]["shipmentDetails"]["deliveryNumber"] == "DE012"
    assert response_body["data"]["shippingStatus"] == ShippingStatus.Upcoming.value

    test_db_session.refresh(updated_shipment1)
    assert updated_shipment1.is_finalized is True
    assert updated_shipment1.shipment_details.weights == 1500.75
    assert updated_shipment1.shipment_details.bill_of_lading_number == "BOL456"
    assert updated_shipment1.shipment_details.customer_reference_number == "CUSTREF123"
    assert updated_shipment1.shipment_details.commodity == "Electronics"
    assert updated_shipment1.shipment_details.packaging.packaging_type == PackagingType.Container.value
    assert updated_shipment1.shipment_details.packaging.amount == 2
    assert updated_shipment1.shipment_details.pickup_number == "PU789"
    assert updated_shipment1.shipment_details.delivery_number == "DE012"
    assert updated_shipment1.shipping_status == ShippingStatus.Upcoming


def test_finalize_shipment_not_found(base_shippers: tuple[Shipper, ...]) -> None:

    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))

    # Use a fake shipment ID that should not exist.
    fake_shipment_id = "00000000-0000-0000-0000-000000000000"
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF_NOT_FOUND",
        bill_of_lading_number="BOL_NOT_FOUND",
        weights=1000.0,
        commodity="Test Commodity",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=1),
        pickup_number="PU000",
        delivery_number="DE000",
    )

    response = get_test_client(cookies={"accessToken": access_token}).put(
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
    access_token = create_access_token(data={"sub": str(base_shippers[1].id)}, expires_delta=timedelta(days=1))

    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF_UNAUTH",
        bill_of_lading_number="BOL_UNAUTH",
        weights=1100.0,
        commodity="Unauthorized Commodity",
        packaging=PackagingDetails(packaging_type=PackagingType.Pallet, amount=3),
        pickup_number="PU111",
        delivery_number="DE111",
    )

    response = get_test_client(cookies={"accessToken": access_token}).put(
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
    access_token = create_access_token(data={"sub": str(base_shippers[0].id)}, expires_delta=timedelta(days=1))

    shipment_id = shipments[0].id

    # Build the shipment details payload.
    shipment_details = ShipmentDetails(
        customer_reference_number="CUSTREF123",
        bill_of_lading_number="BOL456",
        weights=1500.75,
        commodity="Electronics",
        packaging=PackagingDetails(packaging_type=PackagingType.Container, amount=2),
        pickup_number="PU789",
        delivery_number="DE012",
    )
    data = shipment_details.model_dump(by_alias=True, exclude_unset=True, exclude_none=True)

    response1 = get_test_client(cookies={"accessToken": access_token}).put(
        f"/api/v1/shipments/{shipment_id}/finalize", json=data
    )
    assert response1.status_code == 200, response1.text

    response2 = get_test_client(cookies={"accessToken": access_token}).put(
        f"/api/v1/shipments/{shipment_id}/finalize", json=data
    )
    assert response2.status_code == 400, response2.text


def test_get_shipments(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    shipper = base_shippers[0]
    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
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
    assert first_shipment["shippingStatus"] == 5


def test_get_shipments_with_status(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:
    shipper = base_shippers[0]
    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
    response = client.get("/api/v1/shipments?shippingStatus=1&pageNo=1&pageSize=20&sortOrder=desc")

    assert response.status_code == 200, response.text
    response_body = response.json()

    # Ensure data is returned as a list
    shipments_data = response_body.get("data")
    assert isinstance(shipments_data["list"], list)

    # Ensure at least one shipment exists
    assert len(shipments_data["list"]) == 0


def test_get_single_shipment(
    test_db_session: Session, base_shippers: tuple[Shipper, ...], shipments: tuple[Shipment, ...]
) -> None:

    shipper = base_shippers[0]
    shipment = shipments[0]  # Assume shipments fixture provides at least one shipment

    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
    response = client.get(f"/api/v1/shipments/{shipment.id}")

    assert response.status_code == 200, response.text
    response_body = response.json()

    shipment_data = response_body.get("data")
    assert shipment_data["id"] == str(shipment.id)
    assert shipment_data["referenceNumber"] == shipment.reference_number
    assert shipment_data["shipperId"] == str(shipper.id)


def test_get_nonexistent_shipment(test_db_session: Session, base_shippers: tuple[Shipper, ...]) -> None:
    shipper = base_shippers[0]
    non_existent_shipment_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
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
    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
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

    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))

    client = get_test_client(cookies={"accessToken": access_token})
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
    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))
    client = get_test_client(cookies={"accessToken": access_token})
    response = client.get("/api/v1/shipments/counts")
    assert response.status_code == 200, response.text
    response_body = response.json()
    print(response_body)
    assert response_body["msg"] == "Shipment Counts Returned"
    assert response_body["data"]["total"] == 1
    assert response_body["data"]["needsAttention"] == 1
    assert response_body["data"]["inProgress"] == 0
    assert response_body["data"]["past"] == 0
    assert response_body["data"]["canceled"] == 0
    assert response_body["data"]["upcoming"] == 0
