from __future__ import annotations

import uuid
from typing import Any
from typing import List
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.clients.gps import client as GpsClient
from src.constants import ShippingStatus
from src.core.app_logging import logger
from src.model.gps_device import GpsDevice
from src.model.shipment import Shipment
from src.model.shipment_gps_trajectory import ShipmentGpsTrajectory
from src.model.truck import Truck
from src.model.truck_gps import TruckGpsAssignment
from src.schemas.common import CommonBaseModel
from src.schemas.common import LatLng
from src.schemas.gps import GpsDeviceLocationData
from src.schemas.gps import GpsDeviceRecord
from src.schemas.gps import GpsGetBatchDeviceLocationResponse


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
    return results


def shipment_gps_tracker(sess: Session) -> None:
    """
    Fetch GPS locations for all in-progress shipments in a single batch call,
    parse device states, and save trajectories in bulk.

    """
    gps_client = GpsClient()
    inprogress_shipments = _fetch_inprogress_shipments(sess)

    if not inprogress_shipments:
        logger.info("No in-progress shipments found for GPS tracking.")
        return

    # prepare batch MAC IDs
    macids = [info.gps_macid.strip() for info in inprogress_shipments if info.gps_macid]
    if not macids:
        return

    macid_str = ",".join(macids)
    resp = gps_client.get_batch_gps_device_location(macid_str)

    if not isinstance(resp, GpsGetBatchDeviceLocationResponse):
        logger.error("Invalid GPS API response type.")
        return

    if resp.success != "true" or resp.errorCode != "200" or not resp.data:
        logger.warning(
            {
                "msg": "Failed to fetch batch GPS data",
                "error_code": resp.errorCode,
                "error_desc": resp.errorDescribe,
            }
        )
        return

    record_map: dict[str, GpsDeviceRecord] = {}
    for data_block in resp.data:
        if not isinstance(data_block, GpsDeviceLocationData):
            continue
        for r in data_block.records:
            if isinstance(r, GpsDeviceRecord):
                # sim_id is macid
                record_map[str(r.sim_id).strip()] = r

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

    logger.info(
        {
            "msg": "Shipment GPS tracking job completed",
            "total_shipments": len(inprogress_shipments),
            "result[0]": results[0],
        }
    )
