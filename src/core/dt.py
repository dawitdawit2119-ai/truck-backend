from __future__ import annotations

from datetime import date
from datetime import datetime
from datetime import timezone


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_utc_date() -> date:
    return now_utc().date()
