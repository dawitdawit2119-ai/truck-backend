from __future__ import annotations

import uuid

# from typing import Any
from typing import List
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.clients.gps import client as get_gps_client
from src.constants import ShippingStatus
from src.core.app_logging import logger as log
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
    gps_imei_number: str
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
        if not truck:
            log.warning(
                {
                    "msg": "Skipping shipment — truck missing",
                    "shipment_id": str(s.id),
                }
            )
            continue

        assignment = truck.active_assignment
        if not assignment or not assignment.gps_device:
            log.warning(
                {
                    "msg": "Skipping shipment — active GPS device missing",
                    "shipment_id": str(s.id),
                    "truck_id": truck.id,
                }
            )
            continue

        gps_device = assignment.gps_device
        results.append(
            ShipmentGpsInfo(
                shipment_id=s.id,
                gps_imei_number=gps_device.imei_number,
                truck_id=truck.id,
                gps_device_id=gps_device.id,
            )
        )
    return results


def shipment_gps_tracker(sess: Session) -> None:
    """
    Fetch GPS locations for all in-progress shipments in a single batch call,
    parse device states, and save trajectories in bulk.

    """
    gps_client = get_gps_client()
    inprogress_shipments = _fetch_inprogress_shipments(sess)

    if not inprogress_shipments:
        log.info("No in-progress shipments found for GPS tracking.")
        return

    # prepare batch MAC IDs
    macids = [info.gps_imei_number.strip() for info in inprogress_shipments if info.gps_imei_number]
    if not macids:
        return

    macid_str = ",".join(macids)
    resp = gps_client.get_batch_gps_device_location(macid_str)

    if not isinstance(resp, GpsGetBatchDeviceLocationResponse):
        log.error("Invalid GPS API response type.")
        return

    if resp.success != "true" or resp.error_code != "200" or not resp.data:
        log.warning(
            {
                "msg": "Failed to fetch batch GPS data",
                "error_code": resp.error_code,
                "error_desc": resp.error_describe,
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

    for info in inprogress_shipments:
        imei_key = str(info.gps_imei_number).strip()
        record: Optional[GpsDeviceRecord] = record_map.get(imei_key)

        if not isinstance(record, GpsDeviceRecord):
            log.warning(f"[TRACKER] No GPS data for IMEI: {imei_key}")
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

        except Exception as e:
            log.exception(f"[TRACKER] Failed to process record for {imei_key}: {e}")

    if trajectories:
        sess.bulk_save_objects(trajectories)
        sess.flush()
