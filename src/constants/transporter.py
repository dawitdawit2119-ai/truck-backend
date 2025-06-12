from __future__ import annotations

from enum import IntEnum


class TransporterStatus(IntEnum):
    """IntEnum representing transporter statuses.
    1 - Registered
    2 - Active
    3 - Inactive
    """

    Registered = 1
    Active = 2
    Inactive = 3
