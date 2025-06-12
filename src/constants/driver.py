from __future__ import annotations

from enum import Enum


class DriverStatus(Enum):
    REGISTERED = "registered"
    INVITED = "invited"
    ACTIVE = "active"
    INACTIVE = "inactive"
