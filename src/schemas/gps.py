from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import Optional
from typing import Sequence

from pydantic import Field

from src.schemas.common import CommonBaseModel


class GpsCommonModel(CommonBaseModel):
    model_config = CommonBaseModel.model_config.copy()
    model_config["extra"] = "allow"


# LOGIN DATA
class GpsLoginData(GpsCommonModel):
    id: str
    success: str
    mds: str
    LoginType: str
    grade: int
    msg: str
    errorCode: int
    userName: str
    PoiAddress: Optional[str] = None
    SetPositionType: Optional[str] = None


# DEVICE LIST ITEM DATA
class GpsDeviceData(GpsCommonModel):
    objectid: str  # device id
    platenumber: str
    fullName: str
    macid: str  # device unique imei number
    blockdate: str
    offline: Optional[str]
    speed: str

    updtime: Optional[int] = None
    defenceStatus: Optional[str] = None
    gpstime: Optional[int] = None
    sim: Optional[str] = None
    server_time: Optional[int] = None
    macName: Optional[str] = None
    gsm: Optional[int] = None
    gpsCount: Optional[int] = None


# SINGLE DEVICE INFO DATA
class GpsSingleDeviceInfoData(GpsCommonModel):
    user_name: str  # 设备名称 (Device name) =====
    sys_time: str  # 最近定位时间 (Last positioning time)  ==========
    datetime: str  # 最近位置更新时间 (Last location update time)  ==
    heart_time: str  # 最近信号时间 (Last signal/heartbeat time)  ====
    sudu: float  # 超速设置值 (Overspeed setting value)
    status: Optional[str] = ""  # 无 (None)
    create_time: str  # 平台到期时间 (Platform expiration date)  =======
    remark: Optional[str] = ""  # 备注 (Remarks)
    use_time: str  # 激活时间 (Activation time)  =====
    factory_date: str  # 出厂时间 (Factory production date)  =====
    tel: Optional[str] = ""  # 电话 (Telephone)
    sex: str  # 车牌号 (License plate number)
    sim_id: str  # 设备号 (Mac ID)  =======
    phone: str  # sim卡 (SIM card)
    user_id: str  # ( Device ID )   ======
    grade: Optional[int] = 0  # 无 (None)
    sale_type: Optional[int] = 0  # 无 (None)
    service_flag: Optional[str] = ""  # 无 (None)
    product_type: str  # 型号 (Model type)
    iconType: str  # 图标序号 (Icon index number)
    out_time: str  # 用户到期时间 (User expiration date)  ===

    jingdu: float  # 经度 (Longitude)
    weidu: float  # 纬度 (Latitude)

    su: Optional[Any] = None  # iccid (ICCID number)  ======
    owner: Optional[str] = ""  # 联系人 (Contact person)
    jingwei: str  # 经纬度 (Longitude and latitude)
    alarm: int  # 离线报警开关，0关 (Offline alarm switch, 0 = off)
    deviceRemark: Optional[str] = ""  # 服务商描述 (Service provider description)
    alarmFuel: Optional[str] = ""  # 无 (None)
    fuelPerHKM: Optional[str] = ""  # 无 (None)
    fuelSize: Optional[str] = ""  # 无 (None)
    maxFuelV: Optional[str] = ""  # 无 (None)
    minFuelV: Optional[str] = ""  # 无 (None)
    macVersion: Optional[str] = ""  # 设备软件版本号 (Device software version number)  ======
    FuelTotalHeight: Optional[str] = ""  # 无 (None)
    carColor: Optional[str] = ""  # 无 (None)
    VideoConfig: Optional[Any] = None  # 视频地址 (Video configuration / stream URL)
    HighTempAlarm: Optional[float]  # 高温报警值 (High temperature alarm threshold)
    LowTempAlarm: Optional[float]  # 低温报警值 (Low temperature alarm threshold)
    VendorCode: Optional[str] = ""  # 厂商编码 (Manufacturer code)  ================
    OwnerId: Optional[str] = ""  # 业主ID (Owner ID)
    PColour: int  # 车牌颜色 (License plate color)
    TerminalType: Optional[str] = ""  # 终端类型 (Terminal type)
    DeviceCode: Optional[str] = ""  # 设备编码 (Device code)


# DEVICE LOCATION DATA


class GpsDeviceKey(GpsCommonModel):
    """
    key里面的数据属于解释性的 - The data in key is explanatory
    该key为下面records组的详细备注 - This key provides detailed notes for the records array below
    """

    sys_time: int  # 0 - 设备定位时间 - Device positioning time
    user_name: int  # 1 - 设备名称 - Device name
    jingdu: int  # 2 - 经度（gps定位） - Longitude (GPS positioning)
    weidu: int  # 3 - 纬度（gps定位） - Latitude (GPS positioning)
    ljingdu: int  # 4 - 基站经度（基站或wifi定位 使用此处经纬度） - Base station longitude (use this for base station or WiFi positioning)
    lweidu: int  # 5 - 基站纬度（基站或wifi定位 使用此处经纬度） - Base station latitude (use this for base station or WiFi positioning)
    datetime: int  # 6 - 数据更新时间（服务器接收时间） - Data update time (server receive time)
    heart_time: int  # 7 - 设备心跳时间（信号时间） - Device heartbeat time (signal time)
    su: int  # 8 - 速度 - Speed
    status: int  # 9 - 状态组【如下表status】 - Status group [see status table below]
    hangxiang: int  # 10 - 方向 - Direction
    sim_id: int  # 11 - 设备编号 - Device number
    user_id: int  # 12 - 设备id - Device ID
    sale_type: int  # 13 - 销售类型-无用途 - Sales type - no practical use
    iconType: int  # 14 - 图标 - Icon
    server_time: int  # 15 - 系统时间（当前时间） - System time (current time)
    product_type: int  # 16 - 设备类型 - Device type
    expire_date: int  # 17 - 到期时间 - Expiration time
    group_id: int  # 18 - 监控组ID - Monitoring group ID
    statenumber: int  # 19 - 信息组【如下表status】 - Information group [see statenumber table below]
    electric: int  # 20 - 电量 - Battery level
    describe: int  # 21 - 设备描述信息（通常存放一些设备上传的运行参数） - Device description
    # (usually stores operational parameters uploaded by device)
    sim: int  # 22 - sim卡 - SIM card
    precision: int  # 23 - 精度误差（Lbs/WiFi）当值为10表示gps定位，无精度【无效】 - Precision error (LBS/WiFi),
    # value 10 means GPS positioning, no precision [invalid]
    isFollow: int  # 24 - 是否是关注设备 - Whether it's a followed device
    plateNumber: int  # 25 - 车牌号 - License plate number
    auth: int  # 26 - 权限 - Permission
    authList: int  # 27 - 权限列表 - Permission list
    deptname: int  # 28 - 单位名称 - Department name (added 2022-11-11)
    IsShowLocation: int  # 29
    tempExt: int  # 30
    cardExpire: int  # 31


class GpsDeviceRecord(GpsCommonModel):
    sys_time: int  # 0 - 设备定位时间（utc时间戳） - Device positioning time (UTC timestamp)
    user_name: str  # 1 - 设备名称 - Device name
    jingdu: float  # 2 - 经度（gps定位） - Longitude (GPS positioning)   =========
    weidu: float  # 3 - 纬度（gps定位） - Latitude (GPS positioning)    =========
    ljingdu: float  # 4 - 基站经度 - Base station longitude
    lweidu: float  # 5 - 基站纬度 - Base station latitude
    datetime: int  # 6 - 数据更新时间 - Data update time                 =========
    heart_time: int  # 7 - 设备心跳时间 - Device heartbeat time
    su: str  # 8 - 速度 - Speed    ========
    status: str  # 9 - 状态组 - Status group  =========
    hangxiang: float  # 10 - 方向 - Direction   =========
    sim_id: str  # 11 - 设备编号 - Device number  ====== macid |
    user_id: str  # 12 - 设备id - Device ID    ======== device_id
    sale_type: int  # 13 - 销售类型-无用途 - Sales type - no practical use
    iconType: str  # 14 - 图标 - Icon
    server_time: int  # 15 - 系统时间 - System time
    product_type: str  # 16 - 设备类型 - Device type
    expire_date: int  # 17 - 到期时间 - Expiration time
    group_id: str  # 18 - 监控组ID - Monitoring group ID
    statenumber: str  # 19 - 信息组 - Information group  =========   device values old
    electric: float  # 20 - 电量 - Battery level
    describe: str  # 21 - 设备描述信息 - Device description
    sim: str  # 22 - sim卡 - SIM card
    precision: int  # 23 - 精度误差 - Precision error
    isFollow: Optional[str] = None  # 24 - 是否关注【无用途】 - Whether followed [no practical use]
    plateNumber: str
    auth: int  # 26 - 权限 - Permission
    authList: str  # 27 - 权限列表 - Permission list
    deptname: str  # 28 - 单位名称 - Department name (added 2022-11-11)
    IsShowLocation: int  # 29
    tempExt: str  # 30
    cardExpire: int  # 31

    @property
    def is_expired(self) -> bool:
        """检查设备是否到期 - Check if device is expired"""
        current_time = int(datetime.now().timestamp() * 1000)
        return current_time > self.expire_date

    @property
    def positioning_type(self) -> str:
        """获取定位类型 - Get positioning type"""
        if self.precision == 10:
            return "GPS"
        elif self.precision == 16:
            return "基站定位"  # Base Station
        else:
            return "WiFi定位"  # WiFi

    @property
    def formatted_location(self) -> dict[str, float]:
        """获取格式化位置信息 - Get formatted location info"""
        # 根据逻辑：先判断定位方式 - According to logic: first determine positioning type
        if self.precision == 10:  # GPS定位
            return {"longitude": self.jingdu, "latitude": self.weidu}
        else:  # 基站/WiFi定位
            return {"longitude": self.ljingdu, "latitude": self.lweidu}


class GpsDeviceLocationData(GpsCommonModel):
    key: GpsDeviceKey
    records: list[GpsDeviceRecord]
    groups: list[Any] = []

    @classmethod
    def from_raw(
        cls, key_data: dict[str, Any], records_raw: list[list[Any]], groups: Optional[list[Any]] = None
    ) -> GpsDeviceLocationData:
        """
        Convert raw list-of-lists records to typed records using key mapping.
        Now returns list[list[GpsDeviceRecord]] to match the structure.
        """
        key = GpsDeviceKey(**key_data)
        key_dict = key.model_dump()
        typed_records: list[GpsDeviceRecord] = []

        for record_values in records_raw:
            if not isinstance(record_values, list):
                continue  # skip invalid

            record_data = {field_name: record_values[idx] for field_name, idx in key_dict.items()}

            typed_records.append(GpsDeviceRecord(**record_data))

        return cls(key=key, records=typed_records, groups=groups or [])


# TRAJECTORY DATA


class GpsTrajectoryBoolState(GpsCommonModel):
    acc_state: Optional[int] = None
    protect_state: Optional[int] = None
    oil_state: Optional[int] = None
    charge_state: Optional[int] = None
    door_state: Optional[int] = None
    locate_state: Optional[int] = None
    elec_state: Optional[int] = None


class GpsTrajectoryValueState(GpsCommonModel):
    mil: Optional[float] = None
    oil: Optional[float] = None
    weight: Optional[float] = None
    tempc: Optional[float] = None
    betteryV: Optional[float] = None
    powerV: Optional[float] = None
    gpscount: Optional[int] = None
    gsmlevel: Optional[int] = None
    clockwise_state: Optional[int] = None
    vehicle_state: Optional[int] = None
    lockcnt: Optional[int] = None
    vice_oil: Optional[float] = None
    temp2: Optional[float] = None
    temp3: Optional[float] = None
    height: Optional[float] = None
    signal_type: Optional[str] = None
    step_number: Optional[int] = None


class GpsTrajectoryRecord(GpsCommonModel):
    longitude: float
    latitude: float
    timestamp: datetime
    speed: float
    direction: int
    bool_state: GpsTrajectoryBoolState
    value_state: GpsTrajectoryValueState
    raw: str = Field(..., description="Original raw GPS string line")

    # @field_validator("timestamp", mode="before")
    # def parse_epoch_millis(cls, v: str) -> Optional[datetime]:
    #     if v is None:
    #         return None
    #     try:
    #         # Convert from milliseconds to datetime
    #         return datetime.fromtimestamp(int(v) / 1000)
    #     except (ValueError, TypeError):
    #         return None


class GpsSingleDeviceTrajectoryData(GpsCommonModel):
    Point: str


# ==================================
# Authentication Endpoints Response
# ===================================


class GpsLoginResponse(GpsLoginData):
    pass
    # success: str
    # errorCode: str
    # errorDescribe: Optional[str] = None
    # data: Optional[GpsLoginData]


class GpsRefreshMdsResponse(GpsCommonModel):
    success: str
    errorCode: str
    errorDescribe: Optional[str] = None


# =========================
# Device Endpoints Response
# =========================


class GpsGetAllDevicesResponse(GpsCommonModel):
    success: str
    errorCode: str
    errorDescribe: Optional[str] = None
    rows: Optional[list[GpsDeviceData]] = None


class GpsGetSingleDeviceInfoResponse(GpsCommonModel):
    success: str
    errorCode: str
    errorDescribe: Optional[str] = None
    data: list[Optional[GpsSingleDeviceInfoData]]


# ============================
# Location Endpoints Response
# ============================


class GpsGetSingleDeviceLocationResponse(GpsCommonModel):
    success: str
    errorCode: str
    errorDescribe: Optional[str] = None
    data: Sequence[Optional[GpsDeviceLocationData]] = []

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> GpsGetSingleDeviceLocationResponse:
        try:
            if not raw:
                return cls(success="false", errorCode="500", errorDescribe="Empty response", data=[])

            data_list: list[GpsDeviceLocationData] = []
            for item in raw.get("data", []):
                if not item:
                    continue

                try:
                    device_data = GpsDeviceLocationData.from_raw(
                        key_data=item.get("key", {}), records_raw=item.get("records", []), groups=item.get("groups", [])
                    )
                    data_list.append(device_data)
                except Exception as e:
                    print(f"Error parsing device data: {e}")
                    continue

            return cls(
                success=raw.get("success", "false"),
                errorCode=raw.get("errorCode", "500"),
                errorDescribe=raw.get("errorDescribe"),
                data=data_list,
            )
        except Exception as e:
            return cls(success="false", errorCode="500", errorDescribe=f"Parse error: {str(e)}", data=[])

    @property
    def has_devices(self) -> bool:
        """Check if has device data"""
        return bool(self.data and any(device.records for device in self.data if device))

    def get_first_device(self) -> Optional[GpsDeviceRecord]:
        """Get first device record"""
        if not self.has_devices:
            return None

        if isinstance(self.data, list) and len(self.data) > 0 and isinstance(self.data[0], GpsDeviceLocationData):
            first_data = self.data[0]
            if (
                first_data.records
                and isinstance(first_data.records, list)
                and len(first_data.records) > 0
                and isinstance(first_data.records[0], GpsDeviceRecord)
            ):
                return first_data.records[0]
        return None


class GpsGetBatchDeviceLocationResponse(GpsCommonModel):
    """
    Handles Option A structure: Multiple records arrays within one device object
    Structure: data: [{key: {}, records: [[device1], [device2], [device3]]}]
    """

    success: str
    errorCode: str
    errorDescribe: Optional[str] = None
    data: list[GpsDeviceLocationData] = []

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> GpsGetBatchDeviceLocationResponse:
        try:
            if not raw:
                return cls(success="false", errorCode="500", errorDescribe="Empty response", data=[])

            data_list = []
            for item in raw.get("data", []):
                if not item:
                    continue

                try:
                    device_data = GpsDeviceLocationData.from_raw(
                        key_data=item.get("key", {}), records_raw=item.get("records", []), groups=item.get("groups", [])
                    )
                    data_list.append(device_data)
                except Exception as e:
                    print(f"Error parsing device data: {e}")
                    continue

            return cls(
                success=raw.get("success", "false"),
                errorCode=raw.get("errorCode", "500"),
                errorDescribe=raw.get("errorDescribe"),
                data=data_list,
            )
        except Exception as e:
            return cls(success="false", errorCode="500", errorDescribe=f"Parse error: {str(e)}", data=[])

    @property
    def has_devices(self) -> bool:
        """Check if has device data"""
        return bool(self.data and any(device.records for device in self.data if device))

    def get_all_records(self) -> list[GpsDeviceRecord]:
        """Get all device records from all records arrays"""
        all_records: list[GpsDeviceRecord] = []
        if not self.has_devices:
            return all_records

        if isinstance(self.data, list) and len(self.data) > 0 and isinstance(self.data[0], GpsDeviceLocationData):
            all_devices_data = self.data[0]
            if all_devices_data.records and isinstance(all_devices_data.records, list):
                for record in all_devices_data.records:
                    if record and isinstance(record, GpsDeviceRecord):
                        all_records.append(record)
        return all_records

    def get_device_by_index(self, index: int = 0) -> Optional[GpsDeviceRecord]:
        """Get specific device records by index"""

        if (
            isinstance(self.data, list)
            and len(self.data) > 0
            and isinstance(self.data[0], GpsDeviceLocationData)
            and index >= 0
        ):

            device_data = self.data[0]
            if (
                device_data
                and device_data.records
                and index < len(device_data.records)
                and isinstance(device_data.records[index], GpsDeviceRecord)
            ):
                return device_data.records[index]

        return None


# ============================
# Trajectory Endpoints Response
# ============================


class GpsGetSingleDeviceTrajectoryResponse(GpsCommonModel):
    success: str
    errorCode: str
    errorDescribe: Optional[str] = None
    data: Optional[list[GpsSingleDeviceTrajectoryData]] = None
