from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any
from typing import Iterator
from unittest import mock
from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from src.clients import dynamodb as dynamodb_mod
from src.clients import google_maps
from src.clients import s3
from src.clients import sqs
from src.clients.google_maps import GoogleMapsClient
from src.clients.s3 import S3Client
from src.clients.sqs import SQSClient
from src.constants import AssignmentStatus
from src.constants import DriverStatus
from src.constants import LoadPriority
from src.constants import ShippingStatus
from src.constants import TransporterStatus
from src.constants import TruckStatus
from src.constants import TruckType
from src.constants import VerificationCodeType
from src.core.db import get_session_registry
from src.core.dt import now_utc
from src.core.dt import now_utc_date
from src.main import app
from src.model.base import Base
from src.model.business_developer import BusinessDeveloper
from src.model.business_developer_payout import BusinessDeveloperPayout
from src.model.dispatcher_queue import DispatcherQueue
from src.model.driver import Driver
from src.model.gps_device import GpsDevice
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.model.truck_gps import TruckGpsAssignment
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password
from src.routers.bd import _generate_referral_code
from src.schemas.common import LatLng
from src.schemas.shipment import FacilityDetails
from src.schemas.shipment import PackagingDetails
from src.schemas.shipment import PackagingType
from src.schemas.shipment import RouteInfo
from src.schemas.shipment import ShipmentDetails


def get_test_client(cookies: dict[str, str] = {}) -> TestClient:
    # Ensure a default deviceId is always present for authenticated routes
    merged = dict(cookies or {})
    merged.setdefault("deviceId", str(uuid4()))
    return TestClient(app, cookies=merged)


class _FakeDynamoGlobal:
    def __init__(self) -> None:
        # store for hash+range key items (refresh/session records)
        self._hr_store: dict[tuple[str, str], dict[str, dict[str, str]]] = {}
        # store for raw-table items keyed by (table, account)
        self._raw_store: dict[tuple[str, str], dict[str, dict[str, str]]] = {}

    @staticmethod
    def _ser(value: object) -> dict[str, str]:
        if isinstance(value, (int, float)):
            return {"N": str(int(value))}
        return {"S": str(value)}

    # Methods used by auth/session code (hash+range)
    def get_item(self, hash_key: str, range_key: str) -> dict[str, Any] | None:
        return self._hr_store.get((hash_key, range_key))

    def delete_item(self, hash_key: str, range_key: str) -> None:
        self._hr_store.pop((hash_key, range_key), None)

    def put_item(self, hash_key: str, range_key: str, attributes: dict[str, object]) -> None:
        item = {k: self._ser(v) for k, v in attributes.items()}
        self._hr_store[(hash_key, range_key)] = item

    def update_item(self, hash_key: str, range_key: str, attributes: dict[str, object]) -> None:
        existing = self._hr_store.get((hash_key, range_key), {})
        for k, v in attributes.items():
            existing[k] = self._ser(v)
        self._hr_store[(hash_key, range_key)] = existing

    # Raw helpers used by rate limit service
    def get_item_raw(self, table: str, key: dict[str, object]) -> dict[str, Any] | None:
        account = str(key.get("account"))
        return self._raw_store.get((table, account))

    def put_item_raw(self, table: str, item: dict[str, object]) -> None:
        account = str(item.get("account"))
        self._raw_store[(table, account)] = {k: self._ser(v) for k, v in item.items()}

    def update_item_raw(self, table: str, key: dict[str, object], attributes: dict[str, object]) -> None:
        account = str(key.get("account"))
        existing = self._raw_store.get((table, account), {"account": self._ser(account)})
        for k, v in attributes.items():
            existing[k] = self._ser(v)
        self._raw_store[(table, account)] = existing


@pytest.fixture(autouse=True)
def fake_global_dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator[_FakeDynamoGlobal]:
    fake = _FakeDynamoGlobal()
    monkeypatch.setattr(dynamodb_mod, "_client", None, raising=False)
    monkeypatch.setattr(dynamodb_mod, "client", lambda: fake)
    # Ensure rate limiter has a table name in tests
    from src.core import config as cfg

    monkeypatch.setattr(cfg.CONFIG, "AUTH_BLOCKLIST_TABLE", "account-blocks-test", raising=False)
    yield fake


@pytest.fixture
def test_db_session() -> Iterator[Session]:
    session_registry = get_session_registry()
    sess = session_registry()

    engine = sess.get_bind()
    assert isinstance(engine, Engine)
    assert "localhost" in engine.url

    for table in Base.metadata.tables.values():
        sess.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
    sess.commit()

    try:
        yield sess
        sess.commit()

    except Exception:
        sess.rollback()

    finally:
        sess.close()


@pytest.fixture
def base_shippers(
    test_db_session: Session,
) -> tuple[Shipper, ...]:
    shipper1 = Shipper(
        id=uuid4(),
        email="test@example.com",
        account_password=hash_password("testpassword1234!"),
        is_active=True,
        is_verified=True,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    shipper2 = Shipper(
        id=uuid4(),
        email="test@test.com",
        account_password=hash_password("testpass999999!"),
        is_active=True,
        created_by=1,
        updated_by=1,
        created_at=now_utc() + timedelta(minutes=1),
        updated_at=now_utc() + timedelta(minutes=1),
    )

    test_db_session.add(shipper1)
    test_db_session.add(shipper2)
    test_db_session.commit()

    return (shipper1, shipper2)


@pytest.fixture
def mock_send_email() -> Iterator[MagicMock]:
    """Fixture to mock the email sending function."""
    with patch("src.routers.auth.send_verification_code_email") as mock_email:
        yield mock_email


# @pytest.fixture
# def mock_driver_send_email() -> Iterator[MagicMock]:
#     """Fixture to mock the email sending function."""
#     with patch("src.routers.driver.send_driver_register_email") as mock_email:
#         yield mock_email


@pytest.fixture
def mock_send_dispatch_email() -> Iterator[MagicMock]:
    """Fixture to mock the email sending function."""
    with patch("src.services.dispatch_shipment.send_dispatch_notification") as mock_email:
        yield mock_email


@pytest.fixture
def base_verification_codes(test_db_session: Session) -> tuple[VerificationCode, ...]:
    verification_code1 = VerificationCode(
        code=111111,
        email="test@example.com",
        code_type=VerificationCodeType.Login.value,
        expires_at=now_utc() + timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )

    verification_code2 = VerificationCode(
        code=222222,
        email="test@example.com",
        code_type=VerificationCodeType.Login.value,
        expires_at=now_utc() - timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )

    test_db_session.add(verification_code1)
    test_db_session.add(verification_code2)
    test_db_session.commit()

    return (verification_code1, verification_code2)


@pytest.fixture
def google_maps_mock() -> Iterator[GoogleMapsClient]:
    mocked_client = mock.Mock(spec=GoogleMapsClient)
    google_maps._client = mocked_client
    yield mocked_client
    google_maps._client = None


@pytest.fixture
def s3_client_mock() -> Iterator[S3Client]:
    mocked_client = mock.Mock(spec=S3Client)
    s3._client = mocked_client
    yield mocked_client
    s3._client = None


@pytest.fixture
def sqs_client_mock() -> Iterator[SQSClient]:
    mocked_client = mock.Mock(spec=SQSClient)
    sqs._client = mocked_client
    yield mocked_client
    sqs._client = None


@pytest.fixture
def base_bds(
    test_db_session: Session,
) -> tuple[BusinessDeveloper, ...]:
    referral_code = _generate_referral_code(test_db_session)
    bd1 = BusinessDeveloper(
        first_name="bdFirst",
        last_name="bdLast",
        email="BD@wetruck.ai",
        phone_number="18889992222",
        account_password=hash_password("testpassword1234!"),
        referral_code=referral_code,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    test_db_session.add(bd1)
    test_db_session.commit()
    return (bd1,)


@pytest.fixture
def base_transporters(
    test_db_session: Session,
) -> tuple[Transporter, ...]:
    transporter1 = Transporter(
        company_name="test company name",
        company_phone_number="+19999999999",
        company_email="test@example.com",
        company_address="1 Test Dr, New York NY 11011",
        first_name="testFirst",
        last_name="testLast",
        phone_number="+19999999998",
        insurance_policy_number="testpolicy1",
        status_id=TransporterStatus.Registered,
        account_password=hash_password("testpassword1234!"),
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    transporter2 = Transporter(
        company_name="test company name2",
        company_phone_number="+18888888888",
        company_email="test@examplef.com",
        company_address="2 Test Dr, New York NY 11011",
        first_name="testFirst2",
        last_name="testLast2",
        phone_number="+18888888887",
        insurance_policy_number="testpolicy2",
        status_id=TransporterStatus.Registered,
        account_password=hash_password("testpassword1234!"),
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    test_db_session.add(transporter1)
    test_db_session.add(transporter2)
    test_db_session.flush()

    dq1 = DispatcherQueue(
        transporter_id=transporter1.id,
        created_by=1,
        updated_by=1,
    )
    dq2 = DispatcherQueue(
        transporter_id=transporter2.id,
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(dq1)
    test_db_session.add(dq2)
    test_db_session.commit()

    return (transporter1, transporter2)


@pytest.fixture
def base_trucks(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> tuple[Truck, ...]:
    truck1 = Truck(
        truck_type=TruckType.Flatbed,
        vin="12345678901234560",
        plate_number="ABC1233",
        registration_date="2024-01-01",
        capacity_quintal=500,
        status=TruckStatus.ACTIVE,
        libre_key=str(uuid4()),
        transporter_id=base_transporters[0].id,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    truck2 = Truck(
        truck_type=TruckType.Trailer,
        vin="12345678901234500",
        plate_number="ABC1244",
        registration_date="2024-02-01",
        capacity_quintal=500,
        status=TruckStatus.ACTIVE,
        libre_key=str(uuid4()),
        transporter_id=base_transporters[1].id,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    truck3 = Truck(
        truck_type=TruckType.Flatbed,
        vin="123456700901234500",
        plate_number="EFG2314",
        registration_date="2024-02-01",
        capacity_quintal=500,
        status=TruckStatus.ACTIVE,
        libre_key=str(uuid4()),
        transporter_id=base_transporters[1].id,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    test_db_session.add(truck1)
    test_db_session.add(truck2)
    test_db_session.add(truck3)
    test_db_session.commit()

    return truck1, truck2, truck3


@pytest.fixture
def base_drivers(
    test_db_session: Session,
    base_transporters: tuple[Transporter, ...],
) -> tuple[Driver, ...]:
    driver1 = Driver(
        first_name="testFirst",
        last_name="testLast",
        phone_number="+19999999998",
        email="test@example.com",
        driver_license_number="testDriverLicenseNumber",
        transporter_id=base_transporters[0].id,
        status=DriverStatus.ACTIVE,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    driver2 = Driver(
        first_name="testFirst2",
        last_name="testLast2",
        phone_number="+19999999198",
        email="test@example2.com",
        driver_license_number="testDriverLicenseNumber2",
        transporter_id=base_transporters[1].id,
        status=DriverStatus.INACTIVE,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    driver3 = Driver(
        first_name="testFirst3",
        last_name="testLast3",
        phone_number="+19999999298",
        email="test@example2.com",
        driver_license_number="testDriverLicenseNumber3",
        transporter_id=base_transporters[1].id,
        status=DriverStatus.ACTIVE,
        is_verified=True,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    test_db_session.add(driver1)
    test_db_session.add(driver2)
    test_db_session.add(driver3)
    test_db_session.commit()

    return driver1, driver2, driver3


@pytest.fixture
def base_shipments(
    test_db_session: Session,
    base_shippers: tuple[Shipper, ...],
    base_transporters: tuple[Transporter, ...],
    base_drivers: tuple[Driver, ...],
    base_trucks: tuple[Truck, ...],
) -> tuple[Shipment, ...]:
    shipment1 = Shipment(
        id=uuid.uuid4(),
        reference_number="WT3141241414124",
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        shipping_status=ShippingStatus.Upcoming,
        base_rate=10000000,
        weights=300,
        returning_container=True,
        pickup_date=now_utc_date() + timedelta(days=4),
        delivery_date=now_utc_date() + timedelta(days=8),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=0, longitude=0),
            destination_coords=LatLng(latitude=0, longitude=0),
            distance=10000,
            duration=4,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="456 Main St",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="123 Main St",
        ),
        shipment_details=ShipmentDetails(
            customer_reference_number="ABC123",
            bill_of_lading_number="123ABC",
            commodity="Fruits",  # noqa: E501
            packaging=PackagingDetails(
                packaging_type=PackagingType.Container,
                amount=2,
            ),
            pickup_number="123ABC",
            delivery_number="123ABC",
        ),
        is_finalized=True,
        uploaded_bol=True,
        assignment_status=AssignmentStatus.Pending,
        assigned_transporter_id=base_transporters[0].id,
        assigned_driver_id=base_drivers[0].id,
        assigned_truck_id=base_trucks[0].id,
        created_by=1,
        updated_by=1,
    )

    shipment2 = Shipment(
        id=uuid.uuid4(),
        reference_number="WT3141241414155",
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Trailer,
        load_priority=LoadPriority.Normal,
        shipping_status=ShippingStatus.Upcoming,
        base_rate=11000000,
        weights=400,
        returning_container=True,
        pickup_date=now_utc_date() + timedelta(days=8),
        delivery_date=now_utc_date() + timedelta(days=12),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=0, longitude=0),
            destination_coords=LatLng(latitude=0, longitude=0),
            distance=10000,
            duration=4,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="456 Main St",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="123 Main St",
        ),
        shipment_details=ShipmentDetails(
            customer_reference_number="crn123",
            bill_of_lading_number="bol123",
            commodity="Fruits",  # noqa: E501
            packaging=PackagingDetails(
                packaging_type=PackagingType.Container,
                amount=2,
            ),
            pickup_number="pickup456",
            delivery_number="delivery456",
        ),
        is_finalized=True,
        uploaded_bol=True,
        assignment_status=AssignmentStatus.Accepted,
        assigned_transporter_id=base_transporters[0].id,
        assigned_driver_id=base_drivers[0].id,
        assigned_truck_id=base_trucks[0].id,
        created_by=1,
        updated_by=1,
    )

    shipment3 = Shipment(
        id=uuid.uuid4(),
        reference_number="WT3141241414199",
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Trailer,
        load_priority=LoadPriority.Normal,
        shipping_status=ShippingStatus.Past,
        base_rate=11000000,
        weights=400,
        returning_container=True,
        pickup_date=now_utc_date() - timedelta(days=8),
        delivery_date=now_utc_date() - timedelta(days=12),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=0, longitude=0),
            destination_coords=LatLng(latitude=0, longitude=0),
            distance=10000,
            duration=4,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="456 Main St",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="123 Main St",
        ),
        shipment_details=ShipmentDetails(
            customer_reference_number="crn123",
            bill_of_lading_number="bol123",
            commodity="Fruits",  # noqa: E501
            packaging=PackagingDetails(
                packaging_type=PackagingType.Container,
                amount=2,
            ),
            pickup_number="pickup456",
            delivery_number="delivery456",
        ),
        is_finalized=True,
        uploaded_bol=True,
        assignment_status=AssignmentStatus.Accepted,
        assigned_transporter_id=base_transporters[0].id,
        assigned_driver_id=base_drivers[0].id,
        assigned_truck_id=base_trucks[0].id,
        created_by=1,
        updated_by=1,
    )

    shipment4 = Shipment(
        id=uuid.uuid4(),
        reference_number="WT22141241414124",
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        shipping_status=ShippingStatus.Upcoming,
        base_rate=10000000,
        weights=300,
        returning_container=True,
        pickup_date=now_utc_date() + timedelta(days=4),
        delivery_date=now_utc_date() + timedelta(days=8),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=0, longitude=0),
            destination_coords=LatLng(latitude=0, longitude=0),
            distance=10000,
            duration=4,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="456 Main St",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="123 Main St",
        ),
        shipment_details=ShipmentDetails(
            customer_reference_number="WTadfasf",
            bill_of_lading_number="BOLsdfasfasfd",
            commodity="Fruits",  # noqa: E501
            packaging=PackagingDetails(
                packaging_type=PackagingType.Container,
                amount=2,
            ),
            pickup_number="123EEE",
            delivery_number="456FFF",
        ),
        is_finalized=True,
        uploaded_bol=True,
        assigned_transporter_id=base_transporters[0].id,
        created_by=1,
        updated_by=1,
    )

    shipment5 = Shipment(
        id=uuid.uuid4(),
        reference_number="WT9988987777",
        shipper_id=base_shippers[0].id,
        truck_type=TruckType.Flatbed,
        load_priority=LoadPriority.Normal,
        shipping_status=ShippingStatus.InProgress,
        base_rate=10000000,
        weights=300,
        returning_container=True,
        pickup_date=now_utc_date() - timedelta(days=1),
        delivery_date=now_utc_date() + timedelta(days=6),
        route_info=RouteInfo(
            origin_coords=LatLng(latitude=0, longitude=0),
            destination_coords=LatLng(latitude=0, longitude=0),
            distance=10000,
            duration=4,
        ),
        pickup_facility=FacilityDetails(
            country="Djibouti",
            region="Djibouti City",
            address="456 Main St",
        ),
        delivery_facility=FacilityDetails(
            country="Ethiopia",
            region="Addis Ababa",
            address="123 Main St",
        ),
        shipment_details=ShipmentDetails(
            customer_reference_number="WT9988987777",
            bill_of_lading_number="BOLkkjjjii",
            commodity="Fruits",  # noqa: E501
            packaging=PackagingDetails(
                packaging_type=PackagingType.Container,
                amount=2,
            ),
            pickup_number="pickup838384",
            delivery_number="delivery010101",
        ),
        is_finalized=True,
        uploaded_bol=True,
        assigned_transporter_id=base_transporters[0].id,
        assigned_driver_id=base_drivers[0].id,
        assigned_truck_id=base_trucks[0].id,
        created_by=1,
        updated_by=1,
    )

    test_db_session.add(shipment1)
    test_db_session.add(shipment2)
    test_db_session.add(shipment3)
    test_db_session.add(shipment4)
    test_db_session.add(shipment5)
    test_db_session.commit()

    return (shipment1, shipment2, shipment3, shipment4, shipment5)


@pytest.fixture
def base_bd_payouts(
    test_db_session: Session, base_bds: tuple[BusinessDeveloper, ...]
) -> tuple[BusinessDeveloperPayout, ...]:
    payout1 = BusinessDeveloperPayout(
        bd_id=base_bds[0].id,
        payout_month=now_utc().date().replace(day=1) - timedelta(days=30),
        commission_rate=0.15,
        total_amount=1000.0,
        paid_at=now_utc() - timedelta(days=15),
        created_by=1,
        updated_by=1,
    )
    payout2 = BusinessDeveloperPayout(
        bd_id=base_bds[0].id,
        payout_month=now_utc().date().replace(day=1) - timedelta(days=60),
        commission_rate=0.15,
        total_amount=500.0,
        paid_at=now_utc() - timedelta(days=45),
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(payout1)
    test_db_session.add(payout2)
    test_db_session.commit()
    return payout1, payout2


@pytest.fixture
def base_gps_devices(test_db_session: Session) -> tuple[GpsDevice, ...]:
    gps_device_1 = GpsDevice(
        # id=1001,
        external_device_id="d4797f6e-9d22-4415-b1c7-5f460a0681ff",
        device_name="JT8084081093",
        imei_number="11124081093",
        device_model="JT808",
        expire_date=now_utc(),
        last_synced_at=now_utc(),
        #
        created_at=now_utc(),
        updated_at=now_utc(),
        is_active=True,
        created_by=1,
        updated_by=1,
    )
    gps_device_2 = GpsDevice(
        # id=1002,
        external_device_id="e4797f6e-9d22-4415-b1c7-5f460a0681fd",
        device_name="tailing_test_11R",
        imei_number="11321071152",
        device_model="808Θâ¿µáç",
        expire_date=now_utc(),
        last_synced_at=now_utc(),
        #
        created_at=now_utc(),
        updated_at=now_utc(),
        is_active=True,
        created_by=1,
        updated_by=1,
    )
    test_db_session.add(gps_device_1)
    test_db_session.add(gps_device_2)
    test_db_session.commit()

    return (gps_device_1, gps_device_2)


@pytest.fixture
def base_truck_gps(
    test_db_session: Session,
    base_trucks: tuple[Truck, ...],
    base_gps_devices: tuple[GpsDevice, ...],
    base_transporters: tuple[Transporter, ...],
) -> tuple[TruckGpsAssignment, ...]:

    assignment1 = TruckGpsAssignment(
        truck_id=base_trucks[0].id,
        gps_device_id=base_gps_devices[0].id,
        assigned_at=now_utc(),
        is_active=True,
        created_by=base_transporters[0].id,
        updated_by=base_transporters[0].id,
    )

    assignment2 = TruckGpsAssignment(
        truck_id=base_trucks[1].id,
        gps_device_id=base_gps_devices[1].id,
        assigned_at=now_utc(),
        is_active=True,
        created_by=base_transporters[0].id,
        updated_by=base_transporters[0].id,
    )

    test_db_session.add(assignment1)
    test_db_session.add(assignment2)
    test_db_session.commit()

    return (assignment1, assignment2)
