from __future__ import annotations

# import uuid
# from typing import Any
# from typing import Dict
# from typing import List
# from typing import Optional
from typing import Union
from uuid import UUID

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Query
from fastapi import status
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.clients.gps import client as GpsClient

# from src.constants import ShippingStatus
# from src.core.app_logging import logger as log
from src.core.db import get_session
from src.core.dt import now_utc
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

# from src.schemas.common import CommonBaseModel
# from src.schemas.common import LatLng
# from src.schemas.common import PageParams
# from src.schemas.common import SortParams
from src.schemas.gps import GpsDeviceData

# from src.schemas.gps import GpsDeviceLocationData
# from src.schemas.gps import GpsDeviceLocationResponse
# from src.schemas.gps import GpsDeviceRecord
# from src.schemas.gps import GpsGetBatchDeviceLocationResponse
# from src.schemas.gps import GpsSingleDeviceInfoData
# from src.schemas.gps import to_location_response
# from src.schemas.gps_device import GpsDeviceResponse as GpsDeviceSchema
from src.schemas.location import ShipmentPath

# from src.schemas.shipment_gps_trajectory import ShipmentGpsTrajectory as ShipmentGpsTrajectorySchema
from src.schemas.truck_gps import TruckGpsAssignmentPayload
from src.schemas.truck_gps import TruckGpsUnAssignmentPayload

router = APIRouter(prefix="/gps", tags=["gps"])


@router.post("/devices/register-all")
def register_all_gps_devices(sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    gps_client = GpsClient()
    resp = gps_client.get_all_gps_devices()

    if resp.success != "true" or str(resp.error_code) != "200":
        raise CustomHTTPException(
            status_code=409,
            msg="Failed to fetch GPS devices",
            data=None,
        )

    devices: list[GpsDeviceData] = resp.rows or []

    existing_imeis = {row[0] for row in sess.query(GpsDevice.imei_number).all()}

    # filter out devices that already exist
    new_devices = [d for d in devices if isinstance(d, GpsDeviceData) and d.macid not in existing_imeis]

    if not new_devices:
        return CustomORJSONResponse(
            msg="No new GPS devices to register",
            code=200,
        )

    gps_objects: list[GpsDevice] = []

    for d in new_devices:
        gps_objects.append(
            GpsDevice(
                external_device_id=d.objectid,
                imei_number=d.macid,
                iccid=d.sim,
                device_name=d.full_name,
                device_model=d.mac_name,
                expire_date=d.blockdate,
                last_synced_at=now_utc(),
                updated_at=now_utc(),
                created_by=1,
                updated_by=1,
            )
        )

    sess.bulk_save_objects(gps_objects)
    sess.commit()

    return CustomORJSONResponse(
        msg=f"{len(gps_objects)} new GPS devices registered successfully",
        code=201,
    )


# ADD TECHSUPPORT AUTH

# @router.get("/devices", response_model=List[GpsDeviceSchema])
# def get_all_gps_device(
#     page_params: PageParams = Depends(), sort_params: SortParams = Depends(), sess: Session = Depends(get_session)
# ) -> CustomORJSONResponse:
#     query = sess.query(GpsDevice)

#     query = query.order_by(
#         GpsDevice.updated_at.asc() if sort_params.sort_order == "asc" else GpsDevice.updated_at.desc()
#     )
#     raw = page_params.to_raw_params()
#     gps_devices = query.offset(raw.offset).limit(raw.limit).all()

#     return CustomORJSONResponse(
#         [GpsDeviceSchema.model_validate(gd) for gd in gps_devices],
#         page_params=page_params,
#         msg="gps devices retrieved",
#         code=status.HTTP_200_OK,
#     )


# ADD TECHSUPPORT AUTH

# @router.get("/devices/{gps_device_id}", response_model=GpsDeviceSchema)
# def get_gps_info(gps_device_id: int, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
#     gps_device = sess.query(GpsDevice).filter(GpsDevice.id == gps_device_id).one_or_none()
#     if not gps_device:
#         raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Gps device not found")
#     return CustomORJSONResponse(model=GpsDeviceSchema.model_validate(gps_device), code=status.HTTP_200_OK, msg="")


# ADD TECHSUPPORT AUTH

# @router.get("/devices/{gps_device_id}/latest-location", response_model=GpsDeviceLocationResponse)
# def get_gps_device_latest_location(
#     gps_device_id: int,
#     sess: Session = Depends(get_session),
# ) -> CustomORJSONResponse:
#     """
#     Fetch latest GPS device location from provider (external GPS platform).
#     """

#     gps_device = (
#         sess.query(GpsDevice).filter(GpsDevice.id == gps_device_id, GpsDevice.is_deleted.is_(False)).one_or_none()
#     )

#     if not gps_device:
#         raise CustomHTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             msg="GPS device not found",
#             data=None,
#         )

#     gps_client = GpsClient()

#     loc_resp = gps_client.get_single_gps_device_location(gps_device.external_device_id)

#     if loc_resp.success != "true" or loc_resp.error_code != "200":
#         raise CustomHTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             msg=f"Couldn't retrieve GPS device location: {loc_resp.error_describe or 'Unknown error'}",
#             data=None,
#         )

#     record = loc_resp.get_first_record()
#     if not record:
#         raise CustomHTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             msg="No location records found for this device",
#             data=None,
#         )

#     response_model = to_location_response(record)

#     return CustomORJSONResponse(
#         model=response_model,
#         code=status.HTTP_200_OK,
#         msg="Fetched latest GPS device location successfully",
#     )


@router.post("/trucks/assign-gps")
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

    gps_device = (
        sess.query(GpsDevice)
        .filter(GpsDevice.id == payload.gps_device_id, GpsDevice.is_active.is_(True), GpsDevice.is_deleted.is_(False))
        .first()
    )

    if not gps_device:
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            msg="GPS device not found or not available for assignment",
        )

    # check if the pgs is assigned to another truck
    active_assignment = (
        sess.query(TruckGpsAssignment)
        .filter(TruckGpsAssignment.gps_device_id == gps_device.id, TruckGpsAssignment.is_active.is_(True))
        .first()
    )

    if active_assignment:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="this GPS device is already assigned to another truck",
        )

    truck_gps_assign = TruckGpsAssignment(
        truck_id=truck.id,
        gps_device_id=gps_device.id,
        created_by=auth_user.id,
        updated_by=auth_user.id,
    )

    sess.add(truck_gps_assign)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_201_CREATED, msg="successfully assigned GPS device to truck")


@router.post("/trucks/unassign-gps")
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

    active_assignment = truck.active_assignment
    active_gps = truck.active_gps

    if not active_assignment or not active_gps:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Truck has no active GPS device assigned",
        )

    if active_gps.id != payload.gps_device_id:
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="The active GPS device on this truck does not match the provided device ID",
        )

    active_assignment.is_active = False
    active_assignment.unassigned_at = now_utc()
    active_assignment.unassigned_reason = payload.unassigned_reason
    active_assignment.updated_by = auth_user.id
    active_assignment.updated_at = now_utc()

    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Successfully unassigned GPS device from truck")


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


# @router.get("/provider/health")
# def get_gps_health() -> CustomORJSONResponse:
#     """
#     Check GPS provider connectivity and authentication health.
#     Returns a short status summary.
#     """
#     try:
#         gps_client = GpsClient()
#         resp = gps_client._login()
#         if resp.success != "true" or resp.error_code != 200:
#             return CustomORJSONResponse(
#                 msg=f"GPS provider authentication not successful, {resp.userName} ",
#                 code=int(resp.error_code),
#             )
#         data = resp.userName

#         if not data:
#             return CustomORJSONResponse(
#                 msg=f"GPS provider authentication failed, Invalid {resp.userName} ",
#                 code=int(resp.error_code),
#             )
#         return CustomORJSONResponse(
#             msg=f"GPS provider authentication successful, provider_user: {resp.userName} ",
#             code=status.HTTP_200_OK,
#         )
#     except Exception as e:
#         return CustomORJSONResponse(
#             msg=f"GPS provider connection failed: {str(e)}",
#             code=status.HTTP_503_SERVICE_UNAVAILABLE,
#         )


# For Testing track_active shipment (remove later)
# class ShipmentGpsInfo(CommonBaseModel):
#     shipment_id: uuid.UUID
#     gps_imei_number: str
#     truck_id: int
#     gps_device_id: int


# def _fetch_inprogress_shipments(sess: Session) -> List[ShipmentGpsInfo]:
#     """
#     Fetch all in-progress shipments with active GPS devices attached.
#     """

#     shipments = (
#         sess.query(Shipment)
#         .join(Shipment.truck)
#         .options(
#             joinedload(Shipment.truck)
#             .joinedload(Truck.gps_assignments)
#             .joinedload(TruckGpsAssignment.gps_device)
#         )
#         .filter(Shipment.shipping_status == ShippingStatus.InProgress)
#         .all()
#     )

#     print(f"\nTotal in-progress shipments fetched: {len(shipments)}")

#     results: List[ShipmentGpsInfo] = []

#     for s in shipments:
#         truck = s.truck
#         if not truck:
#             log.warning({
#                 "msg": "Skipping shipment — truck missing",
#                 "shipment_id": str(s.id),
#             })
#             continue

#         assignment = truck.active_assignment
#         if not assignment or not assignment.gps_device:
#             log.warning({
#                 "msg": "Skipping shipment — active GPS device missing",
#                 "shipment_id": str(s.id),
#                 "truck_id": truck.id,
#             })
#             continue

#         gps_device = assignment.gps_device

#         results.append(
#             ShipmentGpsInfo(
#                 shipment_id=s.id,
#                 gps_imei_number=gps_device.imei_number,
#                 truck_id=truck.id,
#                 gps_device_id=gps_device.id,
#             )
#         )

#     print(f"\n\nPrepared GPS info for {len(results)} valid shipments.")
#     return results


# # [ONLY FOR TESTING LOCALLY] Remove later
# @router.get("/track-active-shipment")
# def track_active_shipment(sess: Session = Depends(get_session)) -> Dict[str, Any]:
#     """
#     Fetch latest GPS locations for all in-progress shipments,
#     save trajectories, and return summary results.
#     """
#     gps_client = GpsClient()
#     inprogress_shipments = _fetch_inprogress_shipments(sess)

#     if not inprogress_shipments:
#         return {"msg": "No in-progress shipments", "data": []}

#     # collect all valid macids / imeis
#     macids = [info.gps_imei_number.strip() for info in inprogress_shipments if info.gps_imei_number]
#     if not macids:
#         return {"msg": "No valid GPS MAC IDs", "data": []}

#     macid_str = ",".join(macids)
#     log.debug(f"[TRACKER] Fetching GPS data for macids: {macid_str}")

#     # fetch GPS data from 18Gps in batch (macids)
#     resp = gps_client.get_batch_gps_device_location(macid_str)

#     if not isinstance(resp, GpsGetBatchDeviceLocationResponse):
#         log.error("Invalid GPS API response type.")
#         return {"msg": "Invalid GPS API response", "data": []}

#     if resp.success != "true" or resp.error_code != "200":
#         log.warning(f"[TRACKER] GPS API failed: {resp.error_describe or 'Unknown error'}")
#         return {
#             "msg": "Failed to fetch GPS data",
#             "error": resp.error_describe or "Unknown error",
#             "data": [],
#         }

#     record_map: dict[str, GpsDeviceRecord] = {}
#     for data_block in resp.data:
#         if not isinstance(data_block, GpsDeviceLocationData):
#             continue
#         for r in data_block.records:
#             if isinstance(r, GpsDeviceRecord):
#                 # sim_id is macid
#                 record_map[str(r.sim_id).strip()] = r

#     trajectories: list[ShipmentGpsTrajectory] = []
#     results: list[dict[str, Any]] = []

#     for info in inprogress_shipments:
#         imei_key = str(info.gps_imei_number).strip()
#         record: Optional[GpsDeviceRecord] = record_map.get(imei_key)

#         if not isinstance(record, GpsDeviceRecord):
#             log.warning(f"[TRACKER] No GPS data for IMEI: {imei_key}")
#             results.append(
#                 {
#                     "shipment_id": str(info.shipment_id),
#                     "truck_id": info.truck_id,
#                     "macid": imei_key,
#                     "error": "No GPS data available",
#                 }
#             )
#             continue

#         try:

#             trajectory_create = record.to_trajectory_create(
#                 {
#                     "shipment_id": info.shipment_id,
#                     "truck_id": info.truck_id,
#                     "gps_device_id": info.gps_device_id,
#                 }
#             )

#             traj = ShipmentGpsTrajectory(**trajectory_create.model_dump())
#             traj.coords = LatLng(latitude=trajectory_create.latitude, longitude=trajectory_create.longitude)
#             trajectories.append(traj)

#             results.append(
#                 {
#                     "shipment_id": str(info.shipment_id),
#                     "truck_id": info.truck_id,
#                     "macid": imei_key,
#                     "location": {
#                         "lat": traj.latitude,
#                         "lon": traj.longitude,
#                         "speed": traj.speed,
#                         "dir": traj.direction,
#                         "gpstime": traj.gps_time.isoformat(),
#                         "server_time": traj.device_server_time.isoformat() if traj.device_server_time else None,
#                     },
#                 }
#             )
#         except Exception as e:
#             log.exception(f"[TRACKER] Failed to process record for {imei_key}: {e}")
#             results.append(
#                 {
#                     "shipment_id": str(info.shipment_id),
#                     "macid": imei_key,
#                     "error": "Failed to parse GPS data",
#                 }
#             )

#     if trajectories:
#         sess.bulk_save_objects(trajectories)
#         sess.flush()
#         log.info(f"[TRACKER] Saved {len(trajectories)} GPS trajectories.")

#     return {"msg": "ok", "data": results}
