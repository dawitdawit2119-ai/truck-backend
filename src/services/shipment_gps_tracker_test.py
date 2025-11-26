from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock
from unittest.mock import patch

from sqlalchemy.orm import Session

from src.model.shipment import Shipment
from src.model.shipment_gps_trajectory import ShipmentGpsTrajectory
from src.model.truck_gps import TruckGpsAssignment
from src.schemas.gps import GpsDeviceKey
from src.schemas.gps import GpsDeviceLocationData
from src.schemas.gps import GpsDeviceRecord
from src.schemas.gps import GpsGetBatchDeviceLocationResponse
from src.services.shipment_gps_tracker import shipment_gps_tracker


def make_batch_location_response() -> GpsGetBatchDeviceLocationResponse:

    sample_time = int(datetime.now().timestamp() * 1000)

    sample_key = GpsDeviceKey(
        sys_time=0,
        user_name=1,
        jingdu=2,
        weidu=3,
        ljingdu=4,
        lweidu=5,
        datetime=6,
        heart_time=7,
        su=8,
        status=9,
        hangxiang=10,
        sim_id=11,
        user_id=12,
        sale_type=13,
        icon_type=14,
        server_time=15,
        product_type=16,
        expire_date=17,
        group_id=18,
        statenumber=19,
        electric=20,
        describe=21,
        sim=22,
        precision=23,
        is_follow=24,
        plate_number=25,
        auth=26,
        auth_list=27,
        deptname=28,
        is_show_location=29,
        temp_ext=30,
        card_expire=31,
    )

    device_record = GpsDeviceRecord(
        sys_time=sample_time,
        user_name="JT8084081093",
        jingdu=38.769402,
        weidu=8.99817,
        ljingdu=38.769402,
        lweidu=8.99817,
        datetime=sample_time,
        heart_time=sample_time,
        su="0",
        status="001000100",
        hangxiang=312,
        sim_id="11124081093",
        user_id="d4797f6e9d224415b1c75f460a0681ff",
        sale_type=0,
        icon_type="22",
        server_time=sample_time,
        product_type="JT808",
        expire_date=1792587419796,
        group_id="0",
        statenumber="1453.968,0,0,,100,12.95,0,100,0,1,0,0,0,0,0.000,23,0,,Parking,0",
        electric=100,
        describe="SameDayMil:0,ICCID:8935711220008878699F",
        sim="",
        precision=10,
        is_follow="0",
        plate_number="",
        auth=0,
        auth_list="",
        deptname="",
        is_show_location=0,
        temp_ext="",
        card_expire=0,
    )

    return GpsGetBatchDeviceLocationResponse(
        success="true",
        error_code="200",
        error_describe="ok",
        data=[GpsDeviceLocationData(key=sample_key, records=[device_record], groups=[])],
    )


def test_shipment_gps_tracker_creates_trajectory(
    test_db_session: Session,
    base_truck_gps: tuple[TruckGpsAssignment, ...],
    base_shipments: tuple[Shipment, ...],
) -> None:
    mock_resp: GpsGetBatchDeviceLocationResponse = make_batch_location_response()

    with patch("src.services.shipment_gps_tracker.get_gps_client") as mock_client_factory:
        mock_client = MagicMock()
        mock_client.get_batch_gps_device_location.return_value = mock_resp
        mock_client_factory.return_value = mock_client

        shipment_gps_tracker(test_db_session)

    traj = (
        test_db_session.query(ShipmentGpsTrajectory)
        .filter(ShipmentGpsTrajectory.shipment_id == base_shipments[4].id)
        .first()
    )

    assert traj is not None
    assert traj.coords.latitude is not None
    assert traj.coords.longitude is not None
