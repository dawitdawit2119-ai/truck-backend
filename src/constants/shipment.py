from enum import Enum
from enum import IntEnum


class TruckType(IntEnum):
    Flatbed = 1
    Trailer = 2


class LoadPriority(IntEnum):
    Low = 1
    Normal = 2
    High = 3


class ShippingStatus(IntEnum):
    """IntEnum representing shipping statuses.
    1 - Upcoming
    2 - In Progress
    3 - Past
    4 - Canceled
    5 - Needs Attention
    """

    Upcoming = 1
    InProgress = 2
    Past = 3
    Canceled = 4
    NeedsAttention = 5


class AssignmentStatus(Enum):
    Pending = "pending"
    Offered = "offered"
    Accepted = "accepted"
    Declined = "declined"
