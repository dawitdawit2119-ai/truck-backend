from __future__ import annotations

from typing import Any
from typing import Dict
from uuid import UUID

from src.core.app_logging import logger
from src.core.db import session_scope
from src.jobs.base import Job
from src.model.shipment import Shipment
from src.services.dispatch_shipment import dispatch_shipment


class DispatchShipment(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        if not shipment_id_str:
            logger.error("dispatch shipment job missing shipment_id")
            return
        shipment_id = UUID(str(shipment_id_str))
        with session_scope() as sess:
            try:
                shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one()
                logger.info("Dispatching Shipment %s", shipment.reference_number)
                dispatch_shipment(sess, shipment)
            except Exception:
                logger.exception("Dispatch Shipment Job Exception", extra=dict(shipment_id=shipment_id))
                raise
