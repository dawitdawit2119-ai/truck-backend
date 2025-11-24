import time
from datetime import datetime
from typing import Any
from typing import Generator

import pytest
from httpx import MockTransport
from httpx import Response

from src.clients.gps import TOKEN_VALIDITY_SECONDS
from src.clients.gps import GpsClient
from src.core.dt import now_utc
from src.schemas.gps import GpsDeviceData
from src.schemas.gps import GpsDeviceKey
from src.schemas.gps import GpsDeviceLocationData
from src.schemas.gps import GpsDeviceRecord
from src.schemas.gps import GpsGetAllDevicesResponse
from src.schemas.gps import GpsGetBatchDeviceLocationResponse
from src.schemas.gps import GpsGetSingleDeviceInfoResponse
from src.schemas.gps import GpsGetSingleDeviceLocationResponse
from src.schemas.gps import GpsLoginData
from src.schemas.gps import GpsLoginResponse
from src.schemas.gps import GpsSingleDeviceInfoData

# ==========================
# FIXTURES
# ==========================


@pytest.fixture(autouse=True)
def reset_singleton() -> Generator[None, Any, None]:
    """Reset gps._client singleton between tests."""
    import src.clients.gps as gps_module

    gps_module._client = None
    yield
    gps_module._client = None


@pytest.fixture
def gps_client() -> GpsClient:
    """GpsClient with MockTransport."""
    transport = MockTransport(lambda request: Response(200, json={}))
    return GpsClient(transport=transport)


@pytest.fixture
def gps_client_with_token(gps_client: GpsClient) -> GpsClient:
    """GpsClient with an active mock token."""
    gps_client.mds_token = "abc"
    gps_client.account_id = "00000000-0000-0000-0000-000000000000"
    gps_client.mds_token_expiry = time.time() + 3600
    gps_client._ensure_token = lambda: True  # type: ignore
    return gps_client


# ==========================
# HELPERS
# ==========================


def make_login_response(token: str = "abc123") -> GpsLoginResponse:
    return GpsLoginResponse(
        success="true",
        msg="",
        id="1",
        mds=token,
        login_type="admin",
        grade=1,
        error_code=200,
        user_name="test_user",
    )


def make_refresh_response() -> bool:
    return True


def make_single_device_response() -> GpsGetSingleDeviceInfoResponse:
    info = GpsSingleDeviceInfoData(
        user_name="JT8084081093",
        sys_time="2025/11/10 22:14:39",
        datetime="2025/11/11 01:05:02",
        heart_time="2025/11/11 09:07:54",
        sudu=0,
        status="",
        create_time="2026/10/21",
        remark="",
        use_time="2025/09/18",
        factory_date="2025/09/15",
        tel="",
        sex="",
        sim_id="11124081093",
        phone="",
        user_id="d4797f6e-9d22-4415-b1c7-5f460a0681ff",
        grade=0,
        sale_type=0,
        service_flag="",
        product_type="JT808",
        icon_type="22",
        out_time="2026/10/21",
        jingdu=38.769402,
        weidu=8.99817,
        su="8935711220008878699F",
        owner="",
        jingwei="38.769402;8.99817",
        alarm=0,
        device_remark="",
        alarm_fuel="",
        fuel_per_hkm="",
        fuel_size="",
        max_fuel_v="",
        min_fuel_v="",
        mac_version="11SO_211010A // J11S2E8_250915A",
        fuel_total_height="",
        car_color="",
        video_config=None,
        high_temp_alarm=None,
        low_temp_alarm=None,
        vendor_code="",
        owner_id="",
        p_colour=0,
        terminal_type="",
        device_code="",
    )

    return GpsGetSingleDeviceInfoResponse(
        success="true",
        error_code="200",
        error_describe="",
        data=[info],
    )


def make_devices_response() -> GpsGetAllDevicesResponse:
    sample_datetime = now_utc()
    multiple_devices = [
        GpsDeviceData(
            objectid="1332a4ab-42e3-44cd-99a2-f8dab47a8ade",
            platenumber="tailing_test_11R",
            full_name="tailing_test_11R",
            macid="11321071152",
            blockdate=sample_datetime,
            offline="1",
            speed="0",
            updtime=1762818578000,
            defence_status="0",
            gpstime=1762818792000,
            sim="",
            server_time=1762823686331,
            mac_name="808部标",
            gsm=100,
            gps_count=24,
        ),
        GpsDeviceData(
            objectid="d4797f6e-9d22-4415-b1c7-5f460a0681ff",
            platenumber="JT8084081093",
            full_name="JT8084081093",
            macid="11124081093",
            blockdate=sample_datetime,
            offline="1",
            speed="0",
            updtime=1762794302207,
            defence_status="0",
            gpstime=1762784079000,
            sim="",
            server_time=1762823686331,
            mac_name="JT808",
            gsm=100,
            gps_count=0,
        ),
    ]

    return GpsGetAllDevicesResponse(success="true", error_code="200", error_describe="", rows=multiple_devices)


def make_single_location_response() -> GpsGetSingleDeviceLocationResponse:

    key_data = {
        "sys_time": 0,
        "user_name": 1,
        "jingdu": 2,
        "weidu": 3,
        "ljingdu": 4,
        "lweidu": 5,
        "datetime": 6,
        "heart_time": 7,
        "su": 8,
        "status": 9,
        "hangxiang": 10,
        "sim_id": 11,
        "user_id": 12,
        "sale_type": 13,
        "iconType": 14,
        "server_time": 15,
        "product_type": 16,
        "expire_date": 17,
        "group_id": 18,
        "statenumber": 19,
        "electric": 20,
        "describe": 21,
        "sim": 22,
        "precision": 23,
        "isFollow": 24,
        "plateNumber": 25,
        "auth": 26,
        "authList": 27,
        "deptname": 28,
        "IsShowLocation": 29,
        "tempExt": 30,
        "cardExpire": 31,
    }

    record_values = [
        1762784079000,
        "JT8084081093",
        38.769402,
        8.99817,
        38.769402,
        8.99817,
        1762794302207,
        1762824378368,
        "0",
        "001000100",
        312,
        "11124081093",
        "d4797f6e9d224415b1c75f460a0681ff",
        0,
        "22",
        1762824384031,
        "JT808",
        1792587419796,
        "0",
        "1453.968,0,0,,100,13.11,0,100,0,1,0,0,0,0,0.000,23,0,,Parking,0",
        100,
        "SameDayMil:0,ICCID:8935711220008878699F",
        "",
        10,
        "0",
        "",
        "0",
        "",
        "wetruck",
        1,
        '{"AlarmClassify":"1","AlarmPTime":"1762775210406","WarnTime":"1762775210000","AccUpTime":"1757907820382"}',
        0,
    ]

    records = [record_values]

    gps_data = GpsDeviceLocationData.from_raw(
        key_data=key_data, records_raw=[records], groups=[]  # list[list[list[Any]]] — one device
    )

    return GpsGetSingleDeviceLocationResponse(
        success="true",
        error_code="200",
        error_describe="ok",
        data=[gps_data],
    )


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

    device_record_1 = GpsDeviceRecord(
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

    device_record_2 = GpsDeviceRecord(
        sys_time=sample_time,
        user_name="tailing_test_11R",
        jingdu=114.1222414,
        weidu=22.60960699,
        ljingdu=114.1222414,
        lweidu=22.60960699,
        datetime=sample_time,
        heart_time=sample_time,
        su="0",
        status="001001100",
        hangxiang=241,
        sim_id="11321071152",
        user_id="1332a4ab42e344cd99a2f8dab47a8ade",
        sale_type=0,
        icon_type="01",
        server_time=sample_time,
        product_type="808éƒ¨æ ‡",
        expire_date=2264025600000,
        group_id="0",
        statenumber="1248.929,0,0,,100,24.84,24,100,0,1,0,0,0,0,51.000,0,0,,Parking,5.9485",
        electric=100,
        describe="SameDayMil:5.9485,ICCID:898604E5172420027999",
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

    records = [device_record_1, device_record_2]

    location_data = GpsDeviceLocationData(key=sample_key, records=records, groups=[])

    return GpsGetBatchDeviceLocationResponse(
        success="true", error_code="200", error_describe="ok", data=[location_data]
    )


# ==========================
# TESTS
# ==========================


@pytest.mark.gps
def test_login_sets_token_and_expiry(gps_client: GpsClient) -> None:
    gps_client._get = lambda *a, **kw: make_login_response().model_dump()  # type: ignore
    resp = gps_client._login()

    assert isinstance(resp, GpsLoginResponse)
    assert resp.success == "true"
    assert gps_client.mds_token == "abc123"
    assert gps_client.account_id == "1"
    assert gps_client.mds_token_expiry > time.time()
    assert 0 < gps_client.mds_token_expiry - time.time() <= TOKEN_VALIDITY_SECONDS


@pytest.mark.gps
def test_login_fails_with_invalid_response(gps_client: GpsClient) -> None:
    gps_client._get = lambda *a, **kw: None  # type: ignore
    resp = gps_client._login()

    assert resp.success == "false"
    assert gps_client.mds_token is None


@pytest.mark.gps
def test_refresh_token_success(gps_client: GpsClient) -> None:
    gps_client.mds_token = "abc123"
    gps_client.account_id = "00000000-0000-0000-0000-000000000000"
    gps_client.mds_token_expiry = time.time() + 2
    gps_client._get = lambda *a, **kw: make_refresh_response()  # type: ignore

    resp = gps_client._refresh_token()

    assert isinstance(resp, bool)
    assert resp is True
    assert gps_client.mds_token_expiry > time.time()


@pytest.mark.gps
def test_ensure_token_reuses_valid_one(gps_client: GpsClient) -> None:
    gps_client.mds_token = "xyz"
    gps_client.mds_token_expiry = time.time() + 60
    called = []

    gps_client._login = lambda: called.append(True) or make_login_response()  # type: ignore

    assert gps_client._ensure_token() is True
    assert called == []


@pytest.mark.gps
def test_ensure_token_refreshes_if_expired(gps_client: GpsClient) -> None:
    gps_client.mds_token_expiry = time.time() - 1

    def fake_login() -> GpsLoginResponse:
        resp = make_login_response()
        if isinstance(resp, GpsLoginData):
            gps_client.mds_token = resp.mds
            gps_client.mds_token_expiry = time.time() + 4 * 60
        return resp

    gps_client._login = fake_login  # type: ignore

    assert gps_client._ensure_token() is True
    assert gps_client.mds_token == "abc123"


@pytest.mark.gps
def test_get_all_gps_devices_success(gps_client_with_token: GpsClient) -> None:
    gps_client_with_token._get = lambda *a, **kw: make_devices_response().model_dump()  # type: ignore

    resp = gps_client_with_token.get_all_gps_devices()

    assert isinstance(resp, GpsGetAllDevicesResponse)
    assert resp.success == "true"
    assert isinstance(resp.rows, list)
    assert resp.rows[0].macid == "11321071152"
    assert resp.rows[1].macid == "11124081093"


@pytest.mark.gps
def test_get_all_gps_devices_failure(gps_client_with_token: GpsClient) -> None:
    gps_client_with_token._get = lambda *a, **kw: None  # type: ignore

    resp = gps_client_with_token.get_all_gps_devices()
    assert resp is None or getattr(resp, "success", "false") == "false"
