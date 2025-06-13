from __future__ import annotations

from typing import Any
from typing import Dict
from uuid import UUID

from sqlalchemy.orm import Session

from src.core.app_logging import logger
from src.core.db import get_session_registry
from src.model.shipment import Shipment
from src.routers.shipment import dispatch_shipment

from .base import Job


class DispatchShipmentJob(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        if not shipment_id_str:
            logger.error("dispatch shipment job missing shipment_id")
            return
        shipment_id = UUID(str(shipment_id_str))
        session_registry = get_session_registry()
        sess: Session = session_registry()
        try:
            shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
            if not shipment:
                logger.error("Shipment not found: %s", shipment_id)
                return
            dispatch_shipment(sess, shipment)
            sess.commit()
        finally:
            sess.close()
