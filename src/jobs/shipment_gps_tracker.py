from __future__ import annotations

from typing import Any
from typing import Dict

from src.core.app_logging import logger
from src.core.db import session_scope
from src.jobs.base import Job
from src.services.shipment_gps_tracker import shipment_gps_tracker


class ShipmentGpsTracker(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        logger.info(f"Starting Shipment GPS Tracker job -> {payload} ")
        with session_scope() as sess:
            try:
                shipment_gps_tracker(sess)
                logger.info("Shipment GPS Tracker job completed successfully")
                return
            except Exception as e:
                logger.exception("Shipment GPS Tracker Job Exception", extra={"error": str(e)})
                raise
