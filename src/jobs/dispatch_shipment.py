from __future__ import annotations

from typing import Any
from typing import Dict
from uuid import UUID

from sqlalchemy.orm import Session

from src.core.app_logging import logger
from src.core.db import get_session_registry
from src.model.shipment import Shipment
from src.services.dispatch_shipment import dispatch_shipment

from src.jobs.base import Job


class DispatchShipment(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        if not shipment_id_str:
            logger.error("dispatch shipment job missing shipment_id")
            return
        shipment_id = UUID(str(shipment_id_str))
        session_registry = get_session_registry()
        sess: Session = session_registry()
        try:
            shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one()
            logger.info("Dispatching Shipment %s", shipment.reference_number)
            dispatch_shipment(sess, shipment)
            sess.commit()
        except Exception:
            logger.info("Dispatch Shipment Job Exception", extra=dict(reference_number=shipment.reference_number))
            sess.rollback()
            raise
        finally:
            sess.close()
