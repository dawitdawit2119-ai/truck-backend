from enum import Enum


class UserType(Enum):
    System = "system"
    Shipper = "shipper"
    Transporter = "transporter"
    Driver = "driver"
    Agent = "Agent"
