from __future__ import annotations

from typing import Any
from typing import Dict
from uuid import UUID

from sqlalchemy.orm import Session

from src.core.app_logging import logger
from src.core.db import get_session_registry
from src.core.dt import now_utc
from src.jobs.base import Job
from src.model.shipment import Shipment
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.services.dispatch_shipment import dispatch_shipment


class CheckShipmentOffer(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        transporter_id_str = payload.get("transporter_id")
        if not shipment_id_str or not transporter_id_str:
            logger.error("check shipment offer job missing shipment_id or transporter_id")
            return
        shipment_id = UUID(str(shipment_id_str))
        transporter_id = int(transporter_id_str)
        sess: Session = get_session_registry()()
        try:
            shipment = (
                sess.query(Shipment)
                .filter(Shipment.id == shipment_id, Shipment.assigned_transporter_id == transporter_id)
                .one_or_none()
            )
            if not shipment:
                return
            offer = (
                sess.query(ShipmentOffer)
                .filter(
                    ShipmentOffer.shipment_id == shipment.id,
                    ShipmentOffer.transporter_id == transporter_id,
                )
                .one_or_none()
            )
            if not offer or offer.response_status is not None:
                return
            offer.response_status = ShipmentOfferStatus.REJECTED
            offer.response_at = now_utc()
            sess.flush()
            dispatch_shipment(sess, shipment)
            sess.commit()
        except Exception:
            logger.info(
                "Check Shipment Offer Job Exception", extra=dict(shipment_id=shipment_id, transporter_id=transporter_id)
            )
            sess.rollback()
            raise
        finally:
            sess.close()
