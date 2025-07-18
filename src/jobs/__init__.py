from __future__ import annotations

from typing import Dict
from typing import Type

from src.jobs.base import Job
from src.jobs.check_shipment_offer import CheckShipmentOffer
from src.jobs.dispatch_shipment import DispatchShipment
from src.jobs.notify_transporter_shipment import NotifyTransporterNewShipment

# Registry mapping job names to job classes
JOB_REGISTRY: Dict[str, Type[Job]] = {
    "dispatch_shipment": DispatchShipment,
    "check_shipment_offer": CheckShipmentOffer,
    "notify_transporter_new_shipment": NotifyTransporterNewShipment,
}

__all__ = ["CheckShipmentOffer", "DispatchShipment", "Job", "JOB_REGISTRY", "NotifyTransporterNewShipment"]
