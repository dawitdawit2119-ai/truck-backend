from __future__ import annotations

from typing import Dict
from typing import Type

from .base import Job
from .check_shipment_offer import CheckShipmentOfferJob
from .dispatch_shipment import DispatchShipmentJob

# Registry mapping job names to job classes
JOB_REGISTRY: Dict[str, Type[Job]] = {
    "dispatch_shipment": DispatchShipmentJob,
    "check_shipment_offer": CheckShipmentOfferJob,
}

__all__ = [
    "Job",
    "JOB_REGISTRY",
    "DispatchShipmentJob",
    "CheckShipmentOfferJob",
]
