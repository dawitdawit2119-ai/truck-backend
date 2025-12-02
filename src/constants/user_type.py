from __future__ import annotations

from enum import Enum


class UserType(Enum):
    System = "system"
    Shipper = "shipper"
    Transporter = "transporter"
    Driver = "driver"
    Agent = "agent"
    BD = "business developer"
    CS = "customer support"
