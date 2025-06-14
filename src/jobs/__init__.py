from __future__ import annotations

from typing import Dict
from typing import Type

from src.jobs.base import Job
from src.jobs.check_shipment_offer import CheckShipmentOffer
from src.jobs.dispatch_shipment import DispatchShipment

# Registry mapping job names to job classes
JOB_REGISTRY: Dict[str, Type[Job]] = {
    "dispatch_shipment": DispatchShipment,
    "check_shipment_offer": CheckShipmentOffer,
}

__all__ = [
    "Job",
    "JOB_REGISTRY",
    "DispatchShipment",
    "CheckShipmentOffer",
]
