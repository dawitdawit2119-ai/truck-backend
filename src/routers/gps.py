from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Union
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy import and_
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.clients.gps import client as GpsClient
from src.constants import ShippingStatus
from src.core.app_logging import logger
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.dt import to_date
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_transporter
from src.middlewares.auth_user import auth_user
from src.model.gps_device import GpsDevice
from src.model.shipment import Shipment
from src.model.shipment_gps_trajectory import ShipmentGpsTrajectory
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.truck import Truck
from src.model.truck_gps import TruckGpsAssignment
from src.routers.responses import CustomORJSONResponse
from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng
from src.schemas.common import PageParams
from src.schemas.common import SortParams
from src.schemas.gps import GpsDeviceData
from src.schemas.gps import GpsDeviceLocationData
from src.schemas.gps import GpsDeviceLocationResponse
from src.schemas.gps import GpsDeviceRecord
from src.schemas.gps import GpsGetBatchDeviceLocationResponse
from src.schemas.gps import GpsSingleDeviceInfoData
from src.schemas.gps import to_location_response
from src.schemas.gps_device import GpsDeviceRegister
from src.schemas.gps_device import GpsDeviceResponse as GpsDeviceSchema
from src.schemas.location import ShipmentPath
from src.schemas.shipment_gps_trajectory import ShipmentGpsTrajectory as ShipmentGpsTrajectorySchema
from src.schemas.truck_gps import TruckGpsAssignmentPayload
from src.schemas.truck_gps import TruckGpsUnAssignmentPayload

router = APIRouter(prefix="/gps", tags=["gps"])

log = logger


@router.post("/devices/register", response_model=GpsDeviceSchema)
def register_gps_device(payload: GpsDeviceRegister, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    gps_client = GpsClient()

    existing = sess.query(GpsDevice).filter(GpsDevice.imei_number == payload.device_imei_number).one_or_none()

    if existing:
        raise CustomHTTPException(
            status_code=status.HTTP_409_CONFLICT,
            msg="GPS device is already registered",
            data=None,
        )

    resp = gps_client.get_all_gps_devices()
    if resp.success != "true" or str(resp.errorCode) != "200":
        raise CustomHTTPException(
            status_code=status.HTTP_409_CONFLICT,
            msg="Failed to fetch GPS devices from provider",
            data=None,
        )

    devices = (
        resp.rows
        if isinstance(resp.rows, list) and len(resp.rows) > 0 and isinstance(resp.rows[0], GpsDeviceData)
        else None
    )

    if not devices:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="Invalid GPS data structure returned",
            data=None,
        )

    target_devices = [d for d in devices if d.macid == payload.device_imei_number]
    target_device = target_devices[0] if len(target_devices) == 1 else None

    if not target_device:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found in provider list",
            data=None,
        )

    resp_info = gps_client.get_single_gps_device_info(target_device.objectid)

    if resp_info.success != "true" or resp_info.errorCode != "200":
        raise CustomHTTPException(
            status_code=status.HTTP_409_CONFLICT,
            msg="Failed to fetch detailed GPS device info",
            data=None,
        )

    if not (
        isinstance(resp_info.data, list)
        and len(resp_info.data) > 0
        and isinstance(resp_info.data[0], GpsSingleDeviceInfoData)
    ):
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="Invalid GPS single device info response",
            data=None,
        )

    device_info = resp_info.data[0]

    gps_device = GpsDevice(
        external_device_id=device_info.user_id,
        imei_number=device_info.sim_id,
        iccid=device_info.su,
        device_name=device_info.user_name,
        device_model=device_info.product_type,
        device_version=device_info.macVersion,
        factory_date=to_date(device_info.factory_date),
        activate_date=to_date(device_info.use_time),
        expire_date=to_date(device_info.out_time),
        is_active=True,
        last_synced_at=now_utc(),
        deleted_at=None,
        updated_at=now_utc(),
    )

    sess.add(gps_device)
    sess.flush()

    return CustomORJSONResponse(
        GpsDeviceSchema.model_validate(gps_device),
        msg="GPS device registered successfully",
        code=status.HTTP_201_CREATED,
    )


@router.get("/devices", response_model=List[GpsDeviceSchema])
def get_all_gps_device(
    page_params: PageParams = Depends(), sort_params: SortParams = Depends(), sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    query = sess.query(GpsDevice)

    query = query.order_by(
        GpsDevice.updated_at.asc() if sort_params.sort_order == "asc" else GpsDevice.updated_at.desc()
    )
    raw = page_params.to_raw_params()
    gps_devices = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [GpsDeviceSchema.model_validate(gd) for gd in gps_devices],
        page_params=page_params,
        msg="gps devices retrieved",
        code=status.HTTP_200_OK,
    )


@router.get("/devices/{gps_device_id}", response_model=GpsDeviceSchema)
def get_gps_info(gps_device_id: str, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    gps_device = sess.query(GpsDevice).filter(GpsDevice.id == gps_device_id).one_or_none()
    if not gps_device:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Gps device not found")
    return CustomORJSONResponse(model=GpsDeviceSchema.model_validate(gps_device), code=status.HTTP_200_OK, msg="")


@router.put("/devices/{gps_device_id}/sync")
def sync_gps_device(gps_device_id: int, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    gps_client = GpsClient()

    gps_device = (
        sess.query(GpsDevice).filter(GpsDevice.id == gps_device_id, GpsDevice.is_deleted.is_(False)).one_or_none()
    )

    if not gps_device:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found",
            data=None,
        )

    latest_info = gps_client.get_single_gps_device_info(gps_device.external_device_id)

    if latest_info.success != "true" or latest_info.errorCode != "200":
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Couldn't retrieve GPS device info from provider",
            data=None,
        )

    if not (isinstance(latest_info.data, list) and len(latest_info.data) > 0):
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Invalid GPS device info data structure",
            data=None,
        )

    data = latest_info.data[0]
    if not isinstance(data, GpsSingleDeviceInfoData):
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Invalid GPS device info data type",
            data=None,
        )

    gps_device.device_name = data.user_name
    gps_device.device_model = data.product_type
    gps_device.device_version = data.macVersion
    gps_device.factory_date = datetime.strptime(data.factory_date.strip(), "%Y/%m/%d").date()
    gps_device.activate_date = datetime.strptime(data.use_time or data.create_time, "%Y/%m/%d").date()
    gps_device.expire_date = datetime.strptime(data.out_time, "%Y/%m/%d").date()
    gps_device.last_synced_at = now_utc()
    gps_device.updated_at = now_utc()

    sess.commit()

    return CustomORJSONResponse(
        GpsDeviceSchema.model_validate(gps_device),
        msg="GPS device info synced successfully",
        code=status.HTTP_200_OK,
    )


@router.get("/devices/{gps_device_id}/latest-location", response_model=GpsDeviceLocationResponse)
def get_gps_device_latest_location(
    gps_device_id: int,
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:
    """
    Fetch latest GPS device location from provider (external GPS platform).
    """

    gps_device = (
        sess.query(GpsDevice).filter(GpsDevice.id == gps_device_id, GpsDevice.is_deleted.is_(False)).one_or_none()
    )

    if not gps_device:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found",
            data=None,
        )

    gps_client = GpsClient()

    loc_resp = gps_client.get_single_gps_device_location(gps_device.external_device_id)

    if loc_resp.success != "true" or loc_resp.errorCode != "200":
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg=f"Couldn't retrieve GPS device location: {loc_resp.errorDescribe or 'Unknown error'}",
            data=None,
        )

    record = loc_resp.get_first_record()
    if not record:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="No location records found for this device",
            data=None,
        )

    response_model = to_location_response(record)

    return CustomORJSONResponse(
        model=response_model,
        code=status.HTTP_200_OK,
        msg="Fetched latest GPS device location successfully",
    )


@router.post("/trucks/{truck_id}/assign")
def assign_gps_to_truck(
    payload: TruckGpsAssignmentPayload,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:

    truck = (
        sess.query(Truck)
        .filter(Truck.id == payload.truck_id)
        .options(joinedload(Truck.gps_assignments).joinedload(TruckGpsAssignment.gps_device))
        .one_or_none()
    )

    if truck is None:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="Truck not found",
        )

    if truck.transporter_id != auth_user.id:
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            msg="you are not authorized to assign GPS to this truck",
        )

    if truck.active_gps:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Truck already has an active GPS device",
        )

    gps_device = sess.query(GpsDevice).filter(GpsDevice.id == payload.gps_device_id).one_or_none()

    if gps_device is None:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found",
        )

    active_assignment = (
        sess.query(TruckGpsAssignment)
        .filter(
            TruckGpsAssignment.gps_device_id == gps_device.id,
            TruckGpsAssignment.is_active.is_(True),
        )
        .one_or_none()
    )

    if active_assignment:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="this GPS device is already assigned to another truck",
        )

    truck_gps_assign = TruckGpsAssignment(
        truck_id=truck.id,
        gps_device_id=gps_device.id,
        is_active=True,
        assigned_at=now_utc(),
        created_by=auth_user.id,
        updated_by=auth_user.id,
    )

    sess.add(truck_gps_assign)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_201_CREATED, msg="successfully assigned GPS device to truck")


@router.post("/trucks/{truck_id}/unassign")
def unassign_gps_from_truck(
    payload: TruckGpsUnAssignmentPayload,
    sess: Session = Depends(get_session),
    auth_user: Transporter = Depends(auth_transporter),
) -> CustomORJSONResponse:
    truck = (
        sess.query(Truck)
        .filter(Truck.id == payload.truck_id)
        .options(joinedload(Truck.gps_assignments).joinedload(TruckGpsAssignment.gps_device))
        .one_or_none()
    )
    if not truck:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="Truck not found",
        )

    if truck.transporter_id != auth_user.id:
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            msg="You are not authorized to unassign GPS from this truck",
        )

    if not truck.active_gps:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Truck has no active GPS device assigned",
        )

    gps_device = sess.query(GpsDevice).filter(GpsDevice.id == payload.gps_device_id).one_or_none()

    if not gps_device:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found",
        )

    truck_gps = (
        sess.query(TruckGpsAssignment)
        .filter(
            TruckGpsAssignment.truck_id == truck.id,
            TruckGpsAssignment.gps_device_id == gps_device.id,
            TruckGpsAssignment.is_active.is_(True),
        )
        .one_or_none()
    )

    if not truck_gps:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="No active assignment found between this truck and GPS device",
        )

    truck_gps.is_active = False
    truck_gps.unassigned_at = now_utc()
    truck_gps.unassigned_reason = payload.unassigned_reason
    truck_gps.updated_by = auth_user.id
    truck_gps.updated_at = now_utc()

    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Successfully unassigned GPS device from truck")


@router.get("/shipments/{shipment_id}/trajectory")
def get_trajectory_of_shipment(
    shipment_id: str,
    page_params: PageParams = Depends(),
    sort_params: SortParams = Depends(),
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:

    shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()

    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="shipment not found")

    authorized = False
    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id
    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized")

    query = sess.query(ShipmentGpsTrajectory).filter(ShipmentGpsTrajectory.shipment_id == shipment_id)

    query = query.order_by(
        ShipmentGpsTrajectory.gps_time.asc()
        if sort_params.sort_order == "asc"
        else ShipmentGpsTrajectory.gps_time.desc()
    )

    raw = page_params.to_raw_params()

    trajectories = query.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [ShipmentGpsTrajectorySchema.model_validate(trajectory) for trajectory in trajectories],
        page_params=page_params,
        msg="Shipment Gps Trajectory retrieved",
        code=status.HTTP_200_OK,
    )


@router.get("/shipments/{shipment_id}/path", response_model=ShipmentPath)
def get_shipment_path(
    shipment_id: UUID,
    tolerance: float = Query(0.0001, description="Simplification tolerance"),
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Transporter] = Depends(auth_user),
) -> CustomORJSONResponse:

    shipment = sess.query(Shipment).filter_by(id=shipment_id).one_or_none()
    if not shipment:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Shipment not found")

    authorized = False
    if isinstance(auth_user_obj, Shipper):
        authorized = shipment.shipper_id == auth_user_obj.id
    elif isinstance(auth_user_obj, Transporter):
        authorized = shipment.assigned_transporter_id == auth_user_obj.id
    if not authorized:
        raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Not authorized")

    ordered_coords = aggregate_order_by(ShipmentGpsTrajectory._coords_raw, ShipmentGpsTrajectory.gps_time)
    line_expr = func.ST_MakeLine(ordered_coords)
    simplified = func.ST_Simplify(line_expr, tolerance)
    encoded = func.ST_AsEncodedPolyline(simplified)
    point_count = func.ST_NPoints(line_expr)
    length_m = func.ST_Length(func.Geography(line_expr))

    result = (
        sess.query(encoded.label("polyline"), point_count.label("points"), length_m.label("length"))
        .filter(ShipmentGpsTrajectory.shipment_id == shipment_id)
        .one_or_none()
    )

    if not result or result.polyline is None:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="No locations found")

    path = ShipmentPath(
        encoded_polyline=result.polyline,
        point_count=int(result.points or 0),
        length_meters=float(result.length or 0.0),
    )
    return CustomORJSONResponse(path, code=status.HTTP_200_OK, msg="Shipment path retrieved")


@router.get("/shipments/active/locations")
def get_active_shipments_latest_location(
    page_params: PageParams = Depends(), sort_params: SortParams = Depends(), sess: Session = Depends(get_session)
) -> CustomORJSONResponse:

    in_progress_shipments = _fetch_inprogress_shipments(sess)
    shipment_ids = [s.shipment_id for s in in_progress_shipments]

    if not shipment_ids:
        return CustomORJSONResponse(msg="No active shipments", code=200)

    # Subquery to get max gps_time per shipment
    subq = (
        sess.query(
            ShipmentGpsTrajectory.shipment_id,
            func.max(ShipmentGpsTrajectory.gps_time).label("latest_time"),
        )
        .filter(ShipmentGpsTrajectory.shipment_id.in_(shipment_ids))
        .group_by(ShipmentGpsTrajectory.shipment_id)
        .subquery()
    )

    # Join back to get full trajectory record for that gps_time
    latest_records = sess.query(ShipmentGpsTrajectory).join(
        subq,
        and_(
            ShipmentGpsTrajectory.shipment_id == subq.c.get("shipment_id"),
            ShipmentGpsTrajectory.gps_time == subq.c.get("latest_time"),
        ),
    )

    latest_records.order_by(
        ShipmentGpsTrajectory.gps_time.asc()
        if sort_params.sort_order == "asc"
        else ShipmentGpsTrajectory.gps_time.desc()
    )

    raw = page_params.to_raw_params()
    all_records = latest_records.offset(raw.offset).limit(raw.limit).all()

    return CustomORJSONResponse(
        [ShipmentGpsTrajectorySchema.model_validate(record) for record in all_records],
        page_params=page_params,
        msg="Successfully reterived active shipment lastest locations",
        code=200,
    )


@router.get("/provider/health")
def get_gps_health() -> CustomORJSONResponse:
    """
    Check GPS provider connectivity and authentication health.
    Returns a short status summary.
    """
    try:
        gps_client = GpsClient()
        resp = gps_client._login()
        if resp.success != "true" or resp.errorCode != 200:
            return CustomORJSONResponse(
                msg=f"GPS provider authentication not successful, {resp.userName} ",
                code=int(resp.errorCode),
            )
        data = resp.userName

        if not data:
            return CustomORJSONResponse(
                msg=f"GPS provider authentication failed, Invalid {resp.userName} ",
                code=int(resp.errorCode),
            )
        return CustomORJSONResponse(
            msg=f"GPS provider authentication successful, provider_user: {resp.userName} ",
            code=status.HTTP_200_OK,
        )
    except Exception as e:
        return CustomORJSONResponse(
            msg=f"GPS provider connection failed: {str(e)}",
            code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


# [ONLY FOR TESTING LOCALLY] Remove later
@router.get("/test_v2")
def get_gps_test_v2() -> dict[str, Any]:
    gps_client = GpsClient()
    res = gps_client.get_gps_health()
    res2 = gps_client.get_all_gps_devices()
    res3 = gps_client.get_single_gps_device_info("d4797f6e-9d22-4415-b1c7-5f460a0681ff")
    res4 = gps_client.get_single_gps_device_location("d4797f6e-9d22-4415-b1c7-5f460a0681ff")
    record = res4.get_first_record()
    res5 = gps_client.get_batch_gps_device_location("11124081093,11321071152")
    records = res5.get_all_records()

    index_0 = res5.get_record_by_index(0)
    index_1 = res5.get_record_by_index(1)
    index_2 = res5.get_record_by_index(2)
    imei_1 = res5.get_record_by_imei("11124081093")

    return {
        "login": res,
        "all_devices": res2,
        "single_device_info": res3,
        "single_device_location": res4,
        "first_device_location": record,
        "batch_location": res5,
        "records": records,
        "index_0": index_0,
        "index_1": index_1,
        "index_2": index_2,
        "by_imei": imei_1,
    }


# For Testing track_active shipment (remove later)
class ShipmentGpsInfo(CommonBaseModel):
    shipment_id: uuid.UUID
    gps_macid: str
    truck_id: int
    gps_device_id: int


def _fetch_inprogress_shipments(sess: Session) -> List[ShipmentGpsInfo]:
    """
    Fetch all in-progress shipments with active GPS devices attached.
    """

    shipments = (
        sess.query(Shipment)
        .options(joinedload(Shipment.truck).joinedload(Truck.gps_assignments).joinedload(TruckGpsAssignment.gps_device))
        .filter(Shipment.shipping_status == ShippingStatus.InProgress)
        .all()
    )

    logger.debug(f"Total in-progress shipments fetched: {len(shipments)}")

    results: List[ShipmentGpsInfo] = []

    for s in shipments:
        truck = s.truck
        gps_device = getattr(truck, "active_gps", None) if truck else None
        if not (truck and gps_device and isinstance(gps_device, GpsDevice) and s.assigned_truck_id):
            logger.debug(
                {
                    "msg": "Skipping shipment — missing truck or GPS device",
                    "shipment_id": str(s.id),
                    "truck": bool(truck),
                    "gps_device": bool(gps_device),
                }
            )
            continue

        results.append(
            ShipmentGpsInfo(
                shipment_id=s.id,
                gps_macid=gps_device.imei_number,
                truck_id=s.assigned_truck_id,
                gps_device_id=gps_device.id,
            )
        )
        logger.debug(f"Prepared GPS info for {len(results)} valid shipments.")
    return results


# [ONLY FOR TESTING LOCALLY] Remove later
@router.get("/track-active-shipment")
def track_active_shipment(sess: Session = Depends(get_session)) -> Dict[str, Any]:
    """
    Fetch latest GPS locations for all in-progress shipments,
    save trajectories, and return summary results.
    """
    gps_client = GpsClient()
    inprogress_shipments = _fetch_inprogress_shipments(sess)

    if not inprogress_shipments:
        logger.info("No in-progress shipments found for GPS tracking.")
        return {"msg": "No in-progress shipments", "data": []}

    # collect all valid macids / imeis
    macids = [info.gps_macid.strip() for info in inprogress_shipments if info.gps_macid]
    if not macids:
        return {"msg": "No valid GPS MAC IDs", "data": []}

    macid_str = ",".join(macids)
    logger.debug(f"[TRACKER] Fetching GPS data for macids: {macid_str}")

    # fetch GPS data from 18Gps in batch (macids)
    resp = gps_client.get_batch_gps_device_location(macid_str)

    if not isinstance(resp, GpsGetBatchDeviceLocationResponse):
        logger.error("Invalid GPS API response type.")
        return {"msg": "Invalid GPS API response", "data": []}

    if resp.success != "true" or resp.errorCode != "200":
        logger.warning(f"[TRACKER] GPS API failed: {resp.errorDescribe or 'Unknown error'}")
        return {
            "msg": "Failed to fetch GPS data",
            "error": resp.errorDescribe or "Unknown error",
            "data": [],
        }

    record_map: dict[str, GpsDeviceRecord] = {}
    for data_block in resp.data:
        if not isinstance(data_block, GpsDeviceLocationData):
            continue
        for r in data_block.records:
            if isinstance(r, GpsDeviceRecord):
                # sim_id is macid
                record_map[str(r.sim_id).strip()] = r

    logger.debug(f"[TRACKER] Parsed {len(record_map)} GPS device records.")

    trajectories: list[ShipmentGpsTrajectory] = []
    results: list[dict[str, Any]] = []

    for info in inprogress_shipments:
        imei_key = str(info.gps_macid).strip()
        record: Optional[GpsDeviceRecord] = record_map.get(imei_key)

        if not isinstance(record, GpsDeviceRecord):
            logger.warning(f"[TRACKER] No GPS data for IMEI: {imei_key}")
            results.append(
                {
                    "shipment_id": str(info.shipment_id),
                    "truck_id": info.truck_id,
                    "macid": imei_key,
                    "error": "No GPS data available",
                }
            )
            continue

        try:

            trajectory_create = record.to_trajectory_create(
                {
                    "shipment_id": info.shipment_id,
                    "truck_id": info.truck_id,
                    "gps_device_id": info.gps_device_id,
                }
            )

            traj = ShipmentGpsTrajectory(**trajectory_create.model_dump())
            traj.coords = LatLng(latitude=trajectory_create.latitude, longitude=trajectory_create.longitude)
            trajectories.append(traj)

            results.append(
                {
                    "shipment_id": str(info.shipment_id),
                    "truck_id": info.truck_id,
                    "macid": imei_key,
                    "location": {
                        "lat": traj.latitude,
                        "lon": traj.longitude,
                        "speed": traj.speed,
                        "dir": traj.direction,
                        "gpstime": traj.gps_time.isoformat(),
                        "server_time": traj.device_server_time.isoformat() if traj.device_server_time else None,
                    },
                }
            )
        except Exception as e:
            logger.exception(f"[TRACKER] Failed to process record for {imei_key}: {e}")
            results.append(
                {
                    "shipment_id": str(info.shipment_id),
                    "macid": imei_key,
                    "error": "Failed to parse GPS data",
                }
            )

    if trajectories:
        sess.bulk_save_objects(trajectories)
        sess.flush()
        logger.info(f"[TRACKER] Saved {len(trajectories)} GPS trajectories.")

    return {"msg": "ok", "data": results}
