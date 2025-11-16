from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from typing import Dict
from uuid import UUID

from src.constants import LoadPriority
from src.constants import TruckType
from src.core.app_logging import logger
from src.core.db import session_scope
from src.core.email_utils import send_email
from src.jobs.base import Job
from src.model.shipment import Shipment
from src.model.shipper import Shipper
from src.services.pdf_generator import PDFGenerator

# Resolve static folder at project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent  # src/jobs -> project root
STATIC_DIR = PROJECT_ROOT / "static"


class GenerateReceipt(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")

        if not shipment_id_str:
            logger.error("GenerateReceipt job missing shipment_id")
            return

        shipment_id = UUID(str(shipment_id_str))

        with session_scope() as sess:
            try:
                shipment: Shipment | None = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
                if not shipment:
                    logger.warning("Shipment not found: %s", shipment_id)
                    return

                # Check if shipment is finalized/paid
                if not shipment.is_paid:
                    logger.warning(
                        "Shipment %s is not payed yet. Skipping receipt generation.", shipment.reference_number
                    )
                    return

                shipper: Shipper | None = sess.query(Shipper).filter(Shipper.id == shipment.shipper_id).one_or_none()
                if not shipper:
                    logger.warning("Shipper not found for shipment %s", shipment.reference_number)
                    return

                containers = getattr(shipment.shipment_details, "containers", [])
                total_amount = getattr(shipment.shipment_details, "total_amount", 0)
                payment_method = getattr(shipment.shipment_details, "payment_method", "N/A")

                # Convert integers to enum names safely
                truck_type_name = TruckType(shipment.truck_type).name if shipment.truck_type is not None else ""
                load_priority_name = (
                    LoadPriority(shipment.load_priority).name if shipment.load_priority is not None else ""
                )

                data = {
                    "receipt_number": f"REC-{shipment.reference_number}",
                    "receipt_date": datetime.utcnow().strftime("%Y-%m-%d"),
                    "payment_ref": f"PB-{shipment.reference_number}",
                    "shipment_ref": shipment.reference_number,
                    "shipper": {
                        "full_name": f"{shipper.first_name or ''} {shipper.last_name or ''}".strip(),
                        "company_name": shipper.company_name or "",
                        "address": shipper.company_address or "",
                        "email": shipper.email,
                        "phone": shipper.phone_number or "",
                    },
                    "shipment": {
                        "pickup_facility": getattr(shipment.pickup_facility, "address", ""),
                        "delivery_facility": getattr(shipment.delivery_facility, "address", ""),
                        "truck_type": truck_type_name,
                        "load_priority": load_priority_name,
                        "pickup_date": shipment.pickup_date.strftime("%Y-%m-%d"),
                        "delivery_date": shipment.delivery_date.strftime("%Y-%m-%d"),
                        "containers": [
                            {"type": c.get("type", ""), "weight": c.get("weight", 0), "price": c.get("price", 0)}
                            for c in containers
                        ],
                    },
                    "amount_paid": total_amount,
                    "payment_method": payment_method,
                    "payment_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                    "logo_path": str(STATIC_DIR / "logo.png"),
                    "stamp_path": str(STATIC_DIR / "stamp.png"),
                }

                pdf_service = PDFGenerator(doc_type="receipt")
                pdf_bytes = pdf_service.generate_pdf(data)

                send_email(
                    to_email=shipper.email,
                    subject=f"Receipt {data['receipt_number']} from WeTruck",
                    message=(
                        "Dear Customer,<br><br>"
                        "Please find your payment receipt attached.<br><br>"
                        "Thank you for choosing WeTruck Logistics."
                    ),
                    attachment_bytes=pdf_bytes,
                    attachment_name=f"receipt_{data['receipt_number']}.pdf",
                )

                logger.info("Receipt sent successfully for shipment %s", shipment.reference_number)

            except Exception:
                logger.exception("GenerateReceipt Job Exception", extra=dict(shipment_id=shipment_id))
                raise
