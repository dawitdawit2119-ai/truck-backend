from __future__ import annotations

from enum import Enum
from enum import IntEnum


class TruckStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class TruckType(IntEnum):
    Flatbed = 1
    Trailer = 2
