from enum import IntEnum


class TruckType(IntEnum):
    Flatbed = 1
    Trailer = 2


class LoadPriority(IntEnum):
    Low = 1
    Normal = 2
    High = 3


class ShippingStatus(IntEnum):
    Upcoming = 1
    InProgress = 2
    Past = 3
    Canceled = 4
    NeedsAttention = 5
