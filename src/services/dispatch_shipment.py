from __future__ import annotations

from datetime import timedelta

from pydantic import EmailStr
from sqlalchemy import nullsfirst
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.constants import DriverStatus
from src.constants import ShippingStatus
from src.constants import TruckStatus
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.dt import now_utc
from src.core.email_utils import send_email
from src.jobs.queue import enqueue_job
from src.model.dispatcher_queue import DispatcherQueue
from src.model.driver import Driver
from src.model.shipment import Shipment
from src.model.shipment_offer import ShipmentOffer
from src.model.shipment_offer import ShipmentOfferStatus
from src.model.truck import Truck

DELAY_MINUTES = 15


def escalate_notification(shipment: Shipment) -> None:
    try:
        send_email(
            CONFIG.MAIL_FROM,
            "Shipment Escalation",
            f"No transporter available for shipment {shipment.reference_number}.",
        )
        logger.info("Escalation email sent", extra=dict(reference_number=shipment.reference_number))
    except Exception:
        logger.exception("Failed to send escalation email")


def send_dispatch_notification(shipment: Shipment, email_to: EmailStr, transporter_id: int) -> None:
    try:
        send_email(
            email_to,
            "New Shipment Available",
            f"Shipment {shipment.reference_number} requires your action.",
        )
        logger.info("Shipment dispatch notification email sent", extra=dict(reference_number=shipment.reference_number))
    except Exception:
        logger.exception("Failed to send shipment dispatch notification to transporter %s", transporter_id)


def dispatch_shipment(sess: Session, shipment: Shipment) -> None:
    """Assign a transporter based on driver and truck availability."""
    window_start = shipment.pickup_date - timedelta(days=7)
    window_end = shipment.pickup_date + timedelta(days=7)

    busy = (
        sess.query(Shipment.assigned_driver_id, Shipment.assigned_truck_id)
        .filter(
            Shipment.pickup_date.between(window_start, window_end),
            Shipment.shipping_status.in_([ShippingStatus.Upcoming, ShippingStatus.InProgress]),
            Shipment.assigned_driver_id.isnot(None),
            Shipment.assigned_truck_id.isnot(None),
        )
        .all()
    )

    busy_drivers = {b.assigned_driver_id for b in busy if b.assigned_driver_id is not None}
    busy_trucks = {b.assigned_truck_id for b in busy if b.assigned_truck_id is not None}

    driver_tids = {
        t_id
        for t_id, in (
            sess.query(Driver.transporter_id)
            .filter(
                Driver.status == DriverStatus.ACTIVE,
                Driver.is_verified.is_(True),
                Driver.id.not_in(busy_drivers),
            )
            .distinct()
        )
    }

    truck_tids = {
        t_id
        for t_id, in (
            sess.query(Truck.transporter_id)
            .filter(
                Truck.status == TruckStatus.ACTIVE,
                Truck.id.not_in(busy_trucks),
            )
            .distinct()
        )
    }

    candidate_ids = driver_tids.intersection(truck_tids)
    rejected_tids = {
        r.transporter_id
        for r in sess.query(ShipmentOffer.transporter_id).filter(
            ShipmentOffer.shipment_id == shipment.id,
            ShipmentOffer.response_status == ShipmentOfferStatus.REJECTED,
        )
    }

    candidate_ids -= rejected_tids

    if not candidate_ids:
        logger.info(f"No transporter available for shipment {shipment.id}")
        escalate_notification(shipment)
        return

    selected = (
        sess.query(DispatcherQueue)
        .options(joinedload(DispatcherQueue.transporter))
        .filter(DispatcherQueue.transporter_id.in_(candidate_ids))
        .order_by(
            nullsfirst(DispatcherQueue.last_dispatched_at.asc()),
            DispatcherQueue.transporter_id.asc(),
        )
        .first()
    )

    if not selected:
        logger.info(f"No transporter available on dispatcher queue for shipment: {shipment.id}")
        escalate_notification(shipment)
        return

    shipment.assigned_transporter_id = selected.transporter_id
    selected.last_dispatched_at = now_utc()

    offer = (
        sess.query(ShipmentOffer)
        .filter(
            ShipmentOffer.shipment_id == shipment.id,
            ShipmentOffer.transporter_id == selected.transporter_id,
        )
        .one_or_none()
    )
    if not offer:
        sess.add(
            ShipmentOffer(
                shipment_id=shipment.id,
                transporter_id=selected.transporter_id,
                offered_at=now_utc(),
                created_by=1,
                updated_by=1,
            )
        )
    else:
        offer.offered_at = now_utc()
        offer.response_status = None
        offer.response_at = None

    sess.flush()

    send_dispatch_notification(shipment, selected.transporter.company_email, selected.transporter_id)
    enqueue_job(
        "check_shipment_offer",
        {"shipment_id": str(shipment.id), "transporter_id": str(selected.transporter_id)},
        delay_seconds=DELAY_MINUTES * 60,
    )
