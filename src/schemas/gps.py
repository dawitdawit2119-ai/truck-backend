from __future__ import annotations

from datetime import datetime
from datetime import timezone
from typing import Any
from typing import Optional
from typing import Sequence
from typing import Union

from pydantic import Field
from pydantic import field_validator

from src.schemas.common import CommonBaseModel
from src.schemas.shipment_gps_trajectory import ShipmentGpsTrajectoryCreate


class GpsCommonModel(CommonBaseModel):
    model_config = CommonBaseModel.model_config.copy()
    model_config["extra"] = "allow"


# LOGIN DATA
class GpsLoginData(GpsCommonModel):
    id: str
    success: str
    mds: str
    login_type: str = Field(alias="LoginType")
    grade: int
    msg: str
    error_code: int = Field(alias="errorCode")
    user_name: str = Field(alias="userName")
    poi_address: Optional[str] = Field(default=None, alias="PoiAddress")
    set_position_type: Optional[str] = Field(default=None, alias="SetPositionType")


# DEVICE LIST ITEM DATA


class GpsDeviceData(GpsCommonModel):
    objectid: str  # device id
    platenumber: str
    full_name: str = Field(alias="fullName")
    macid: str  # device unique imei number
    blockdate: datetime
    offline: Optional[str]
    speed: str

    updtime: Optional[int] = None
    defence_status: Optional[str] = Field(default=None, alias="defenceStatus")
    gpstime: Optional[int] = None
    sim: Optional[str] = None
    server_time: Optional[int] = None
    mac_name: Optional[str] = Field(default=None, alias="macName")
    gsm: Optional[int] = None
    gps_count: Optional[int] = Field(default=None, alias="gpsCount")

    @field_validator("blockdate", mode="before")
    def parse_blockdate(cls, v: str | datetime | None) -> datetime | None:
        if not v:
            return None

        if isinstance(v, datetime):
            # ensure UTC
            return v if v.tzinfo else v.replace(tzinfo=timezone.utc)

        formats = [
            "%Y/%m/%d",
            "%Y/%m/%d %H:%M:%S",
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(v, fmt)
                return dt.replace(tzinfo=timezone.utc)
            except ValueError:
                pass

        return None


# SINGLE DEVICE INFO DATA


class GpsSingleDeviceInfoData(GpsCommonModel):
    user_name: str  # 设备名称 (Device name) ==
    sys_time: str  # 最近定位时间 (Last positioning time)  ==
    datetime: str  # 最近位置更新时间 (Last location update time)  ==
    heart_time: str  # 最近信号时间 (Last signal/heartbeat time)  ==
    sudu: float  # 超速设置值 (Overspeed setting value)
    status: Optional[str] = ""  # 无 (None)
    create_time: str  # 平台到期时间 (Platform expiration date)  ==
    remark: Optional[str] = ""  # 备注 (Remarks)
    use_time: str  # 激活时间 (Activation time)  ==
    factory_date: str  # 出厂时间 (Factory production date)  ==
    tel: Optional[str] = ""  # 电话 (Telephone)
    sex: str  # 车牌号 (License plate number)
    sim_id: str  # 设备号 (Mac ID )  ==
    phone: str  # sim卡 (SIM card)
    user_id: str  # ( Device ID )   ==
    grade: Optional[int] = 0  # 无 (None)
    sale_type: Optional[int] = 0  # 无 (None)
    service_flag: Optional[str] = ""  # 无 (None)
    product_type: str  # 型号 (Model type)
    icon_type: str = Field(alias="iconType")  # 图标序号 (Icon index number)
    out_time: str  # 用户到期时间 (User expiration date)  ==

    jingdu: float  # 经度 (Longitude)
    weidu: float  # 纬度 (Latitude)

    su: Optional[Any] = None  # iccid (ICCID number)  ==
    owner: Optional[str] = ""  # 联系人 (Contact person)
    jingwei: str  # 经纬度 (Longitude and latitude)
    alarm: int  # 离线报警开关，0关 (Offline alarm switch, 0 = off)
    device_remark: Optional[str] = Field(default="", alias="deviceRemark")  # 服务商描述 (Service provider description)
    alarm_fuel: Optional[str] = Field(default="", alias="alarmFuel")  # 无 (None)
    fuel_per_hkm: Optional[str] = Field(default="", alias="fuelPerHKM")  # 无 (None)
    fuel_size: Optional[str] = Field(default="", alias="fuelSize")  # 无 (None)
    max_fuel_v: Optional[str] = Field(default="", alias="maxFuelV")  # 无 (None)
    min_fuel_v: Optional[str] = Field(default="", alias="minFuelV")  # 无 (None)
    mac_version: Optional[str] = Field(
        default="", alias="macVersion"
    )  # 设备软件版本号 (Device software version number)  ==
    fuel_total_height: Optional[str] = Field(default="", alias="FuelTotalHeight")  # 无 (None)
    car_color: Optional[str] = Field(default="", alias="carColor")  # 无 (None)
    video_config: Optional[Any] = Field(
        default=None, alias="VideoConfig"
    )  # 视频地址 (Video configuration / stream URL)
    high_temp_alarm: Optional[float] = Field(alias="HighTempAlarm")  # 高温报警值 (High temperature alarm threshold)
    low_temp_alarm: Optional[float] = Field(alias="LowTempAlarm")  # 低温报警值 (Low temperature alarm threshold)
    vendor_code: Optional[str] = Field(default="", alias="VendorCode")  # 厂商编码 (Manufacturer code)
    owner_id: Optional[str] = Field(default="", alias="OwnerId")  # 业主ID (Owner ID)
    p_colour: int = Field(alias="PColour")  # 车牌颜色 (License plate color)
    terminal_type: Optional[str] = Field(default="", alias="TerminalType")  # 终端类型 (Terminal type)
    device_code: Optional[str] = Field(default="", alias="DeviceCode")  # 设备编码 (Device code)


# DEVICE LOCATION DATA
class GpsDeviceKey(GpsCommonModel):
    """
    key里面的数据属于解释性的 - The data in key is explanatory
    该key为下面records组的详细备注 - This key provides detailed notes for the records array below
    """

    sys_time: int  # 0 - 设备定位时间 - Device positioning time (Gps Time) ==
    user_name: int  # 1 - 设备名称 - Device name
    jingdu: int  # 2 - 经度（gps定位） - Longitude (GPS positioning) ==
    weidu: int  # 3 - 纬度（gps定位） - Latitude (GPS positioning)  ==
    ljingdu: int  # 4 - 基站经度（基站或wifi定位 使用此处经纬度） -
    # Base station longitude (use this for base station or WiFi positioning) ==
    lweidu: int  # 5 - 基站纬度（基站或wifi定位 使用此处经纬度）
    # - Base station latitude (use this for base station or WiFi positioning) ==
    datetime: int  # 6 - 数据更新时间（服务器接收时间） - Data update time (server receive time) ==
    heart_time: int  # 7 - 设备心跳时间（信号时间） - Device heartbeat time (signal time) ==
    su: int  # 8 - 速度 - Speed ==
    status: int  # 9 - 状态组【如下表status】 - Status group [see status table below]
    hangxiang: int  # 10 - 方向 - Direction ==
    sim_id: int  # 11 - 设备编号 - Device number ==
    user_id: int  # 12 - 设备id - Device ID ==
    sale_type: int  # 13 - 销售类型-无用途 - Sales type - no practical use
    icon_type: int = Field(alias="iconType")  # 14 - 图标 - Icon
    server_time: int  # 15 - 系统时间（当前时间） - System time (current time) ==
    product_type: int  # 16 - 设备类型 - Device type
    expire_date: int  # 17 - 到期时间 - Expiration time  ==
    group_id: int  # 18 - 监控组ID - Monitoring group ID ==
    statenumber: int  # 19 - 信息组【如下表status】 - Information group [see statenumber table below]
    electric: int  # 20 - 电量 - Battery level
    describe: int  # 21 - 设备描述信息（通常存放一些设备上传的运行参数） - Device description
    # (usually stores operational parameters uploaded by device)
    sim: int  # 22 - sim卡 - SIM card
    precision: int  # 23 - 精度误差（Lbs/WiFi）当值为10表示gps定位，无精度【无效】 - Precision error
    # value 10 means GPS positioning, no precision [invalid]
    is_follow: int = Field(alias="isFollow")  # 24 - 是否是关注设备 - Whether it's a followed device
    plate_number: int = Field(alias="plateNumber")  # 25 - 车牌号 - License plate number
    auth: int  # 26 - 权限 - Permission
    auth_list: int = Field(alias="authList")  # 27 - 权限列表 - Permission list
    deptname: int  # 28 - 单位名称 - Department name (added 2022-11-11)
    is_show_location: int = Field(alias="IsShowLocation")  # 29
    temp_ext: int = Field(alias="tempExt")  # 30
    card_expire: int = Field(alias="cardExpire")  # 31


class GpsDeviceRecord(GpsCommonModel):
    sys_time: int  # 0 - 设备定位时间（utc时间戳） - Device positioning time (UTC timestamp) |  (GPS Time)
    user_name: str  # 1 - 设备名称 - Device name
    jingdu: float  # 2 - 经度（gps定位） - Longitude (GPS positioning)   ==
    weidu: float  # 3 - 纬度（gps定位） - Latitude (GPS positioning)    ==
    ljingdu: float  # 4 - 基站经度 - Base station longitude
    lweidu: float  # 5 - 基站纬度 - Base station latitude
    datetime: int  # 6 - 数据更新时间 - Data update time                 ==
    heart_time: int  # 7 - 设备心跳时间 - Device heartbeat time
    su: str | float  # 8 - 速度 - Speed    ===
    status: str  # 9 - 状态组 - Status group  == device status
    hangxiang: float | int  # 10 - 方向 - Direction   ==
    sim_id: str  # 11 - 设备编号 - Device number  == macid | imei_number
    user_id: str  # 12 - 设备id - Device ID    == external_device_uuid (in gps_devices db)
    sale_type: int  # 13 - 销售类型-无用途 - Sales type - no practical use
    icon_type: str = Field(alias="iconType")  # 14 - 图标 - Icon
    server_time: int  # 15 - 系统时间 - System time ==
    product_type: str  # 16 - 设备类型 - Device type
    expire_date: int  # 17 - 到期时间 - Expiration time
    group_id: str  # 18 - 监控组ID - Monitoring group ID
    statenumber: str  # 19 - 信息组 - Information group  == device values
    electric: float | int  # 20 - 电量 - Battery level ==
    describe: str  # 21 - 设备描述信息 - Device description ==
    sim: str  # 22 - sim卡 - SIM card
    precision: int  # 23 - 精度误差（Lbs/WiFi） Precision Error ==
    is_follow: Optional[str] = Field(default=None, alias="isFollow")  # 24 - 是否关注【无用途】
    plate_number: str = Field(alias="plateNumber")
    auth: int  # 26 - 权限 - Permission
    auth_list: str = Field(alias="authList")  # 27 - 权限列表 - Permission list
    deptname: str  # 28 - 单位名称 - Department name (added 2022-11-11)
    is_show_location: int = Field(alias="IsShowLocation")  # 29
    temp_ext: str = Field(alias="tempExt")  # 30
    card_expire: int = Field(alias="cardExpire")  # 31

    @field_validator("su", "electric", "hangxiang", "auth", mode="before")
    @classmethod
    def convert_numeric_fields(cls: type["GpsDeviceRecord"], v: Any) -> Union[float, int]:
        """Convert string numbers to appropriate types"""
        if isinstance(v, str) and v.strip():
            try:
                if "." in v:
                    return float(v)
                else:
                    return int(v)
            except (ValueError, TypeError):
                return 0
        return 0

    @field_validator("jingdu", "weidu", "ljingdu", "lweidu", mode="before")
    @classmethod
    def convert_coordinates(cls: type["GpsDeviceRecord"], v: Any) -> float:
        """Convert coordinate values"""
        if isinstance(v, (str, int, float)):
            try:
                return float(v)
            except (ValueError, TypeError):
                return 0.0
        return 0.0

    @property
    def is_online(self) -> bool:
        """Check if device is online (25 minute threshold)"""
        offline_time_ms = self.server_time - self.heart_time
        offline_time_minutes = offline_time_ms / (1000 * 60)
        return offline_time_minutes <= 25

    @property
    def is_moving(self) -> bool:
        """Check if device is moving"""
        try:
            speed = float(self.su) if isinstance(self.su, str) else self.su
            return speed > 0
        except (ValueError, TypeError):
            return False

    @property
    def is_expired(self) -> bool:
        """检查设备是否到期 - Check if device is expired"""
        current_time = int(datetime.now().timestamp() * 1000)
        return current_time > self.expire_date

    @property
    def positioning_type(self) -> str:
        """获取定位类型 - Get positioning type"""
        if self.precision == 10:  # GPS定位
            return "gps"
        elif self.precision == 16:
            return "base_station"  # 基站定位 |  Base Station
        else:
            return "wifi"  # WiFi定位 |  WiFi

    @property
    def formatted_location(self) -> dict[str, float]:
        """获取格式化位置信息 - Get formatted location info"""
        # 根据逻辑：先判断定位方式 - According to logic: first determine positioning type
        if self.precision == 10:  # GPS定位
            return {"longitude": self.jingdu, "latitude": self.weidu}
        else:  # 基站/WiFi定位
            return {"longitude": self.ljingdu, "latitude": self.lweidu}

    def _parse_status_field(self) -> dict[str, Any]:
        """
        Parse the status field into structured data.

        Status field format: Eight consecutive characters (some systems may have 9th character)
        Character positions and meanings:
        0: ACC状态 (ACC State) - 1=ON, 0=OFF
        1: 设备自身设防状态 (Device Self Protection State) - 1=Armed, 0=Disarmed
        2: 油电状态 (Oil/Electric State) - 1=ON, 0=OFF
        3: 充电状态 (Charging State) - 1=Charging, 0=Not Charging
        4: 门状态 (Door State) - 1=Open, 0=Closed
        5: 定位状态 (Positioning State) - 1=Positioning, 0=Not Positioning (Meaningless)
        6: 主电状态 (Main Power State) - 1=Main Power ON, 0=Main Power OFF
        7: 平台设防状态 (Platform Protection State) - 1=Armed, 0=Disarmed (Meaningless)
        8: 平台隐身状态 (Platform Stealth State) - 1=Stealth Mode, 0=Normal (if present)
        """
        try:
            status_str = str(self.status).strip()

            if len(status_str) < 8:
                return {}

            parsed_data = {
                "acc_state": status_str[0] == "1",
                "self_protection_state": status_str[1] == "1",
                "oil_electric_state": status_str[2] == "1",
                "charging_state": status_str[3] == "1",
                "door_state": status_str[4] == "1",
                "positioning_state": status_str[5] == "1",
                "main_power_state": status_str[6] == "1",
                "platform_protection_state": status_str[7] == "1",
            }

            if len(status_str) >= 9:
                parsed_data["platform_stealth_state"] = status_str[8] == "1"

            return {**parsed_data}

        except Exception:
            return {}

    def _parse_statenumber_field(self) -> dict[str, Any]:
        """
        Parse the statenumber field into structured data.

        Statenumber field format: Comma-separated values (16-18 values)
        Position meanings:
        0: 里程 (Mileage) - in kilometers
        1: 油量 (Fuel Level) - percentage or liters
        2: 重量 (Weight) - in kg
        3: 温度1 (Temperature 1) - in °C
        4: 备用电池电量 (Backup Battery Level) - if >100: (value-100) in V, if <=100: percentage
        5: 主电源电压 (Main Power Voltage) - in V
        6: GPS颗数 (GPS Satellite Count)
        7: GSM信号强度 (GSM Signal Strength) - 0-31 (higher is better)
        8: 正反转 (Clockwise State) - rotation direction
        9: 车载状态 (Vehicle State)
        10: 龙锁数 (Lock Count) - number of locks
        11: 温度2 (Temperature 2) - in °C
        12: 温度3 (Temperature 3) - in °C
        13: 温度4 (Temperature 4) - in °C
        14: 高度 (Altitude) - in meters
        15: 定位信号类型 (Signal Type) - 0=GPS/BeiDou, 1=WiFi, 16=Base Station
        16: 步数 (Step Number) - pedometer steps
        17: 车架号 (Chassis Number)
        """
        try:
            statenumber_str = str(self.statenumber).strip()
            values = statenumber_str.split(",")

            parsed_data: dict[str, float | int | str] = {}

            if len(values) > 0 and values[0]:
                parsed_data["mileage_km"] = float(values[0])

            if len(values) > 1 and values[1]:
                parsed_data["fuel_level"] = float(values[1])

            if len(values) > 2 and values[2]:
                parsed_data["weight_kg"] = float(values[2])

            if len(values) > 3 and values[3]:
                parsed_data["temperature_1_c"] = float(values[3])

            if len(values) > 4 and values[4]:
                backup_battery = float(values[4])
                if backup_battery > 100:
                    parsed_data["backup_battery_voltage_v"] = backup_battery - 100
                    parsed_data["backup_battery_percentage"] = 0.0
                else:
                    parsed_data["backup_battery_percentage"] = backup_battery
                    parsed_data["backup_battery_voltage_v"] = 0.0

            if len(values) > 5 and values[5]:
                parsed_data["main_voltage_v"] = float(values[5])

            if len(values) > 6 and values[6]:
                parsed_data["gps_satellite_count"] = int(values[6])

            if len(values) > 7 and values[7]:
                parsed_data["gsm_signal_strength"] = int(values[7])

            if len(values) > 8 and values[8]:
                parsed_data["clockwise_state"] = int(values[8])

            if len(values) > 9 and values[9]:
                parsed_data["vehicle_state"] = int(values[9])

            if len(values) > 10 and values[10]:
                parsed_data["lock_count"] = int(values[10])

            if len(values) > 11 and values[11]:
                parsed_data["temperature_2_c"] = float(values[11])

            if len(values) > 12 and values[12]:
                parsed_data["temperature_3_c"] = float(values[12])

            if len(values) > 13 and values[13]:
                parsed_data["temperature_4_c"] = float(values[13])

            if len(values) > 14 and values[14]:
                parsed_data["altitude_m"] = float(values[14])

            if len(values) > 15 and values[15]:
                signal_type = int(values[15])
                signal_type_map = {0: "gps_beiDou", 1: "wifi", 16: "base_station"}
                parsed_data["signal_type"] = signal_type_map.get(signal_type, "unknown")
                parsed_data["signal_type_code"] = signal_type

            if len(values) > 16 and values[16]:
                parsed_data["step_count"] = int(values[16])

            if len(values) > 17 and values[17]:
                parsed_data["chassis_number"] = values[17]

            return {**parsed_data}

        except Exception:
            return {}

    def _parse_describe_field(self) -> dict[str, Any]:
        """Parse the describe field"""
        try:
            # "SameDayMil:0,ICCID:8935711220008878699F"
            describe_str = str(self.describe).strip()
            parsed_data = {}

            if describe_str:
                for item in describe_str.split(","):
                    if ":" in item:
                        key, value = item.split(":", 1)
                        parsed_data[key.strip()] = value.strip()

            return {**parsed_data}
        except Exception:
            return {}

    def to_trajectory_create(self, context: dict[str, Any]) -> ShipmentGpsTrajectoryCreate:
        """Convert to database create schema"""
        location = self.formatted_location

        return ShipmentGpsTrajectoryCreate(
            shipment_id=context["shipment_id"],
            truck_id=context["truck_id"],
            gps_device_id=context["gps_device_id"],
            imei_number=self.sim_id,
            latitude=location["latitude"],
            longitude=location["longitude"],
            speed=float(self.su) if isinstance(self.su, str) else self.su,
            direction=float(self.hangxiang),
            gps_time=datetime.fromtimestamp(self.sys_time / 1000),
            data_update_time=datetime.fromtimestamp(self.datetime / 1000),
            device_heartbeat_time=datetime.fromtimestamp(self.heart_time / 1000),
            device_server_time=datetime.fromtimestamp(self.server_time / 1000),
            positioning_type=self.positioning_type,
            precision_value=self.precision,
            battery_level=float(self.electric) if isinstance(self.electric, str) else self.electric,
            is_online=self.is_online,
            is_moving=self.is_moving,
            is_expired=self.is_expired,
            device_status=self._parse_status_field(),
            device_values=self._parse_statenumber_field(),
            device_description=self._parse_describe_field(),
            device_status_raw=self.status,
            device_value_raw=self.statenumber,
            device_description_raw=self.describe,
        )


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
                continue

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
    point: str = Field(alias="Point")


# ==================================
# Authentication Endpoints Response
# ===================================


class GpsLoginResponse(GpsLoginData):
    pass


class GpsRefreshMdsResponse(GpsCommonModel):
    success: str
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")


# =========================
# Device Endpoints Response
# =========================


class GpsGetAllDevicesResponse(GpsCommonModel):
    success: str
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")
    rows: Optional[list[GpsDeviceData]] = None


class GpsGetSingleDeviceInfoResponse(GpsCommonModel):
    success: str
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")
    data: list[Optional[GpsSingleDeviceInfoData]]


# ============================
# Location Endpoints Response
# ============================


class GpsGetSingleDeviceLocationResponse(GpsCommonModel):
    success: str
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")
    data: Sequence[Optional[GpsDeviceLocationData]] = []

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> GpsGetSingleDeviceLocationResponse:
        try:
            if not raw:
                return cls(success="false", error_code="500", error_describe="Empty response", data=[])

            data_list: list[GpsDeviceLocationData] = []
            for item in raw.get("data", []):
                if not item:
                    continue

                try:
                    data = GpsDeviceLocationData.from_raw(
                        key_data=item.get("key", {}), records_raw=item.get("records", []), groups=item.get("groups", [])
                    )
                    data_list.append(data)

                except Exception as e:
                    print(f"Error parsing device data: {e}")
                    continue

            return cls(
                success=raw.get("success", "false"),
                error_code=raw.get("errorCode", "500"),
                error_describe=raw.get("errorDescribe"),
                data=data_list,
            )
        except Exception as e:
            return cls(success="false", error_code="500", error_describe=f"Parse error: {str(e)}", data=[])

    @property
    def has_records(self) -> bool:
        """Check if has device data"""
        return bool(self.data and any(d.records for d in self.data if d))

    def get_first_record(self) -> Optional[GpsDeviceRecord]:
        """Get first device record"""
        if not self.has_records:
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
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")
    data: list[GpsDeviceLocationData] = []

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> "GpsGetBatchDeviceLocationResponse":
        try:
            if not raw:
                return cls(
                    success="false",
                    error_code="500",
                    error_describe="Empty response",
                    data=[],
                )

            data_list = []
            for item in raw.get("data", []):
                if not item:
                    continue

                try:
                    data = GpsDeviceLocationData.from_raw(
                        key_data=item.get("key", {}),
                        records_raw=item.get("records", []),
                        groups=item.get("groups", []),
                    )
                    data_list.append(data)
                except Exception as e:
                    print(f"Error parsing device data: {e}")
                    continue

            return cls(
                success=raw.get("success", "false"),
                error_code=raw.get("errorCode", "500"),
                error_describe=raw.get("errorDescribe"),
                data=data_list,
            )
        except Exception as e:
            return cls(
                success="false",
                error_code="500",
                error_describe=f"Parse error: {str(e)}",
                data=[],
            )

    @property
    def has_records(self) -> bool:
        """Check if has records data"""
        return bool(self.data and any(data.records for data in self.data if data))

    def get_all_records(self) -> list[GpsDeviceRecord]:
        """Get all device records from all records arrays"""
        all_records: list[GpsDeviceRecord] = []
        if not self.has_records:
            return all_records

        if isinstance(self.data, list) and len(self.data) > 0 and isinstance(self.data[0], GpsDeviceLocationData):
            data = self.data[0]
            if data.records and isinstance(data.records, list):
                for record in data.records:
                    if record and isinstance(record, GpsDeviceRecord):
                        all_records.append(record)
        return all_records

    def get_record_by_index(self, index: int = 0) -> Optional[GpsDeviceRecord]:
        """Get specific device records by index"""
        if (
            isinstance(self.data, list)
            and len(self.data) > 0
            and isinstance(self.data[0], GpsDeviceLocationData)
            and index >= 0
        ):
            data = self.data[0]
            if data and data.records and index < len(data.records) and isinstance(data.records[index], GpsDeviceRecord):
                return data.records[index]

        return None

    def get_record_by_imei(self, imei: str) -> Optional[GpsDeviceRecord]:
        """Get record by IMEI number"""
        if (
            isinstance(self.data, list)
            and len(self.data) > 0
            and isinstance(self.data[0], GpsDeviceLocationData)
            and imei != ""
        ):
            data = self.data[0]
            for record in data.records:
                if record.sim_id == imei:
                    return record
        return None


# ============================
# Trajectory Endpoints Response
# ============================


class GpsGetSingleDeviceTrajectoryResponse(GpsCommonModel):
    success: str
    error_code: str = Field(alias="errorCode")
    error_describe: Optional[str] = Field(default=None, alias="errorDescribe")
    data: Optional[list[GpsSingleDeviceTrajectoryData]] = None


# ===============================
#  GpsRecord Response For Client
# ===============================


class GpsDeviceLocationResponse(CommonBaseModel):
    """API response model for latest GPS device location."""

    device_name: str = Field(..., description="Device name or user name")
    longitude: float = Field(..., description="Device longitude")
    latitude: float = Field(..., description="Device latitude")
    speed: float = Field(..., description="Current speed in km/h")
    direction: float = Field(..., description="Direction in degrees (0-360)")
    battery_level: Optional[float] = Field(None, description="Battery level in percentage or voltage")
    is_online: bool = Field(..., description="Device online status (True if heartbeat < 25 minutes)")
    is_moving: bool = Field(..., description="Whether the device is currently moving")
    is_expired: bool = Field(..., description="Whether the device subscription has expired")
    positioning_type: str = Field(..., description="Positioning type: gps | base_station | wifi")
    signal_type: Optional[str] = Field(None, description="Signal type derived from statenumber field")
    signal_strength: Optional[int] = Field(None, description="GSM signal strength (0-31)")
    altitude_m: Optional[float] = Field(None, description="Altitude in meters")
    gps_satellite_count: Optional[int] = Field(None, description="Number of GPS satellites")
    voltage_v: Optional[float] = Field(None, description="Main power voltage in volts")
    gps_time: datetime = Field(..., description="UTC timestamp of GPS record (converted from sys_time)")
    status: dict[str, Any] = Field(..., description="Parsed status information (ACC, charging, door, etc.)")
    extra_info: dict[str, Any] = Field(..., description="Extra metadata parsed from describe field")
    raw_data: dict[str, Any] = Field(..., description="Original raw record data (for debugging)")


def to_location_response(record: GpsDeviceRecord) -> GpsDeviceLocationResponse:
    """Convert GpsDeviceRecord to API-friendly response model."""
    statenumber_data = record._parse_statenumber_field()

    return GpsDeviceLocationResponse(
        device_name=record.user_name,
        longitude=record.formatted_location["longitude"],
        latitude=record.formatted_location["latitude"],
        speed=float(record.su) if record.su else 0,
        direction=float(record.hangxiang) if record.hangxiang else 0,
        battery_level=record.electric,
        is_online=record.is_online,
        is_moving=record.is_moving,
        is_expired=record.is_expired,
        positioning_type=record.positioning_type,
        signal_type=statenumber_data.get("signal_type"),
        signal_strength=statenumber_data.get("gsm_signal_strength"),
        altitude_m=statenumber_data.get("altitude_m"),
        gps_satellite_count=statenumber_data.get("gps_satellite_count"),
        voltage_v=statenumber_data.get("main_voltage_v"),
        gps_time=datetime.fromtimestamp(record.sys_time / 1000),
        status=record._parse_status_field(),
        extra_info=record._parse_describe_field(),
        raw_data=record.model_dump(),
    )
