from __future__ import annotations

from typing import Dict
from typing import Type

from src.jobs.base import Job
from src.jobs.check_shipment_offer import CheckShipmentOffer
from src.jobs.dispatch_shipment import DispatchShipment
from src.jobs.generate_invoice import GenerateInvoice
from src.jobs.generate_receipt import GenerateReceipt
from src.jobs.notify_transporter_shipment import NotifyTransporterNewShipment
from src.jobs.shipment_gps_tracker import ShipmentGpsTracker
from src.jobs.verify_bol_docs import VerifyBolDocs

# Registry mapping job names to job classes
JOB_REGISTRY: Dict[str, Type[Job]] = {
    "dispatch_shipment": DispatchShipment,
    "check_shipment_offer": CheckShipmentOffer,
    "notify_transporter_new_shipment": NotifyTransporterNewShipment,
    "shipment_gps_tracker": ShipmentGpsTracker,
    "generate_invoice": GenerateInvoice,
    "generate_receipt": GenerateReceipt,
    "verify_bol_docs": VerifyBolDocs,
}

__all__ = [
    "CheckShipmentOffer",
    "DispatchShipment",
    "Job",
    "JOB_REGISTRY",
    "NotifyTransporterNewShipment",
    "ShipmentGpsTracker",
    "GenerateInvoice",
    "GenerateReceipt",
    "VerifyBolDocs",
]
