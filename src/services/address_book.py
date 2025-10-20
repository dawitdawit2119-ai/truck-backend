from __future__ import annotations

from sqlalchemy.orm import Session

from src.model.address_book_entry import AddressBookEntry
from src.model.shipment import Shipment


def _add_address(sess: Session, shipment: Shipment, facility_attr: str) -> None:
    facility = getattr(shipment, facility_attr)
    if facility is None:
        return
    existing = (
        sess.query(AddressBookEntry)
        .filter(
            AddressBookEntry.shipper_id == shipment.shipper_id,
            AddressBookEntry.address == facility.address,
            AddressBookEntry.region == facility.region,
            AddressBookEntry.country == facility.country,
            AddressBookEntry.is_deleted.isnot(True),
        )
        .one_or_none()
    )
    if existing:
        return

    sess.add(
        AddressBookEntry(
            shipper_id=shipment.shipper_id,
            name=facility.name or facility.address,
            contact_name=facility.contact_name or "",
            contact_phone_number=facility.contact_phone_number or "",
            contact_email=facility.contact_email or "",
            notes=facility.notes,
            country=facility.country,
            region=facility.region,
            address=facility.address,
            is_deleted=False,
            created_by=1,
            updated_by=1,
        )
    )


def add_facilities_to_address_book(sess: Session, shipment: Shipment) -> None:
    _add_address(sess, shipment, "pickup_facility")
    _add_address(sess, shipment, "delivery_facility")
