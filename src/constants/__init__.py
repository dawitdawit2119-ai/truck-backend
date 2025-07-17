from __future__ import annotations

from src.constants.auth import VerificationCodeType
from src.constants.driver import DriverStatus
from src.constants.shipment import AssignmentStatus
from src.constants.shipment import LoadPriority
from src.constants.shipment import ShippingStatus
from src.constants.shipment_activity import ShipmentActivityType
from src.constants.transporter import TransporterStatus
from src.constants.truck import TruckStatus
from src.constants.truck import TruckType
from src.constants.user_type import UserType
from src.constants.device import DevicePlatform

__all__ = [
    "AssignmentStatus",
    "DriverStatus",
    "LoadPriority",
    "ShipmentActivityType",
    "ShippingStatus",
    "TransporterStatus",
    "TruckStatus",
    "TruckType",
    "UserType",
    "DevicePlatform",
    "VerificationCodeType",
]
