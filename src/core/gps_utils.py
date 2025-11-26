from datetime import datetime
from typing import Any
from typing import List
from typing import Optional

from src.core.app_logging import logger as log
from src.schemas.gps import GpsTrajectoryBoolState
from src.schemas.gps import GpsTrajectoryRecord
from src.schemas.gps import GpsTrajectoryValueState


def trajectory_parser(raw_data: str | None) -> List[GpsTrajectoryRecord]:
    """
    Parse a raw GPS trajectory string into structured trajectory records.

    GPS_DOC = https://apidoc.18gps.net:4443/web/#/645048599/133098251
    ---
    🔹 Overview / 功能简介:
    This function takes a long concatenated GPS string (separated by “;”)
    and converts each segment into a `GpsTrajectoryRecord` object.
    它会解析以 “;” 分隔的 GPS 原始数据，并转换为结构化的 `GpsTrajectoryRecord` 对象。

    Each record includes:
    - GPS coordinates (longitude, latitude)
    - timestamp (in milliseconds since epoch)
    - vehicle speed and direction
    - boolean device states (e.g. ACC, protection, oil, door, etc.)
    - numeric value states (e.g. mileage, voltage, temperature, etc.)

    每条记录包含：
    - GPS 坐标（经度、纬度）
    - 定位时间（毫秒时间戳）
    - 速度与方向
    - 设备布尔状态（如ACC、设防、油、门、充电等）
    - 数值状态（如里程、电压、温度、油量等）

    ---
    🔹 Input Format / 输入格式:
    Example:
        "113.0820431,33.8673257,1513126704000,10.9,37,
         bool#1|0|1||0|1|1$value#253781.84|0|||||||0|0||||||GPS|,0;
         113.0821168,33.8673128,1513126720000,0.2,0,
         bool#1|0|1||0|1|1$value#253781.84|0|||||||0|0||||||GPS|,0;"

    Format:
        经度,纬度,定位时间,速度,方向,bool#布尔状态$value#数值状态

    ---
    🔹 Bool Section (bool#) / 布尔状态说明:
        1. acc_state (ACC状态)
        2. protect_state (设防状态)
        3. oil_state (油路状态)
        4. charge_state (充电状态)
        5. door_state (车门状态)
        6. locate_state (定位状态)
        7. elec_state (主电状态)

    Example: bool#1|0|1||0|1|1

    ---
    🔹 Value Section (value#) / 数值状态说明:
        1. mil (里程)
        2. oil (油量)
        3. weight (重量)
        4. tempc (温度1)
        5. betteryV (备用电池电量)
        6. powerV (主电源电压)
        7. gpscount (GPS颗数)
        8. gsmlevel (GSM信号强度)
        9. clockwise_state (正反转状态)
        10. vehicle_state (车载状态)
        11. lockcnt (锁数)
        12. vice_oil (副油箱油量)
        13. temp2 (温度2)
        14. temp3 (温度3)
        15. height (高度)
        16. signal_type (信号类型) → 0: GPS, 16: LBS
        17. step_number (步数)

    Example: value#253781.84|0|||||||0|0||||||GPS|,0

    ---
    🔹 Parameters / 参数:
        raw_data (str | None):
            The raw GPS data string, semicolon (“;”) separated.
            原始 GPS 字符串，以分号 “;” 分隔。

    🔹 Returns / 返回值:
        List[GpsTrajectoryRecord]:
            A list of parsed GPS records.
            返回解析后的 `GpsTrajectoryRecord` 对象列表。

    ---
    🔹 Notes / 注意事项:
        - Invalid or malformed segments will be skipped with a warning.
          无效或错误的段落将被跳过并打印警告。
        - Timestamp is automatically converted from milliseconds to datetime.
          时间戳会自动从毫秒转换为日期时间格式。
        - Missing values are converted to None safely.
          缺失值自动安全处理为 None。
    """
    records: list[GpsTrajectoryRecord] = []

    if not raw_data:
        return records

    segments = [seg for seg in raw_data.split(";") if seg.strip()]

    def safe_float(v: Any, field: str = "") -> Optional[float]:
        """Safely parse a float, returning None for invalid or empty values."""
        if v is None or str(v).strip() == "":
            return None
        try:
            return float(v)
        except ValueError:
            log.warning(f"[safe_float] Invalid float value for {field or '?'}: {v!r}")
            return None
        except Exception as e:
            log.warning(f"[safe_float] Unexpected error for {field or '?'}: {v!r} ({e})")
            return None

    for seg in segments:
        try:
            # Split into parts before bool#/value#
            pre_bool, bool_part = seg.split("bool#")
            bool_values, value_part = bool_part.split("$value#")

            pre_fields = [x.strip() for x in pre_bool.split(",") if x.strip()]
            longitude = float(pre_fields[0])
            latitude = float(pre_fields[1])
            timestamp = int(pre_fields[2])
            speed = float(pre_fields[3])
            direction = int(pre_fields[4])

            # Parse bool# section
            bool_list = [int(x) if x.isdigit() else None for x in bool_values.split("|")]
            bool_state = GpsTrajectoryBoolState(
                acc_state=bool_list[0] if len(bool_list) > 0 else None,
                protect_state=bool_list[1] if len(bool_list) > 1 else None,
                oil_state=bool_list[2] if len(bool_list) > 2 else None,
                charge_state=bool_list[3] if len(bool_list) > 3 else None,
                door_state=bool_list[4] if len(bool_list) > 4 else None,
                locate_state=bool_list[5] if len(bool_list) > 5 else None,
                elec_state=bool_list[6] if len(bool_list) > 6 else None,
            )

            # Parse value# section
            value_str = value_part.split(",")[0]
            value_list = [x.strip() for x in value_str.split("|")]

            value_state = GpsTrajectoryValueState(
                mil=safe_float(value_list[0], "mil") if len(value_list) > 0 else None,
                oil=safe_float(value_list[1], "oil") if len(value_list) > 1 else None,
                weight=safe_float(value_list[2], "weight") if len(value_list) > 2 else None,
                tempc=safe_float(value_list[3], "tempc") if len(value_list) > 3 else None,
                betteryV=safe_float(value_list[4], "betteryV") if len(value_list) > 4 else None,
                powerV=safe_float(value_list[5], "powerV") if len(value_list) > 5 else None,
                gpscount=int(value_list[6]) if len(value_list) > 6 and value_list[6].isdigit() else None,
                gsmlevel=int(value_list[7]) if len(value_list) > 7 and value_list[7].isdigit() else None,
                clockwise_state=int(value_list[8]) if len(value_list) > 8 and value_list[8].isdigit() else None,
                vehicle_state=int(value_list[9]) if len(value_list) > 9 and value_list[9].isdigit() else None,
                lockcnt=int(value_list[10]) if len(value_list) > 10 and value_list[10].isdigit() else None,
                vice_oil=safe_float(value_list[11], "vice_oil") if len(value_list) > 11 else None,
                temp2=safe_float(value_list[12], "temp2") if len(value_list) > 12 else None,
                temp3=safe_float(value_list[13], "temp3") if len(value_list) > 13 else None,
                height=safe_float(value_list[14], "height") if len(value_list) > 14 else None,
                signal_type=value_list[15] if len(value_list) > 15 else None,
                step_number=int(value_list[16]) if len(value_list) > 16 and value_list[16].isdigit() else None,
            )

            record = GpsTrajectoryRecord(
                longitude=longitude,
                latitude=latitude,
                timestamp=datetime.fromtimestamp(timestamp / 1000),
                speed=speed,
                direction=direction,
                bool_state=bool_state,
                value_state=value_state,
                raw=seg,
            )
            records.append(record)

        except Exception as e:
            logger.exception(f" Skipping invalid segment: {seg[:80]}...  ({e})")

    return records
