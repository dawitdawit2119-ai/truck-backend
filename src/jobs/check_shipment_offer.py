from __future__ import annotations

from datetime import timedelta
from typing import Any
from typing import Dict
from uuid import UUID

from sqlalchemy.orm import Session

from src.core.app_logging import logger
from src.core.db import get_session_registry
from src.core.dt import now_utc
from src.model.shipment import Shipment
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.services.dispatch_shipment import dispatch_shipment

from .base import Job


class CheckShipmentOfferJob(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        if not shipment_id_str:
            logger.error("check shipment offer job missing shipment_id")
            return
        shipment_id = UUID(str(shipment_id_str))
        sess: Session = get_session_registry()()
        try:
            shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
            if not shipment or not shipment.assigned_transporter_id:
                return
            offer = (
                sess.query(ShipmentOffer)
                .filter(
                    ShipmentOffer.shipment_id == shipment.id,
                    ShipmentOffer.transporter_id == shipment.assigned_transporter_id,
                )
                .order_by(ShipmentOffer.offered_at.desc())
                .first()
            )
            if not offer or offer.response_status is not None:
                return
            if now_utc() - offer.offered_at < timedelta(minutes=15):
                return
            offer.response_status = ShipmentOfferStatus.REJECTED
            offer.response_at = now_utc()
            shipment.assigned_transporter_id = None
            sess.flush()
            dispatch_shipment(sess, shipment)
            sess.commit()
        finally:
            sess.close()
