from datetime import date
from datetime import datetime
from typing import Optional

from src.constants import TruckStatus
from src.constants import TruckType
from src.schemas.common import CommonBaseModel
from src.schemas.shipment import TransporterShipment


class TruckBase(CommonBaseModel):
    truck_type: TruckType
    vin: str
    plate_number: str
    registration_date: date
    gov_id: Optional[str] = None

    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    color: Optional[str] = None
    capacity_quintal: int

    transporter_id: int


class TruckCreate(TruckBase):
    pass


class Truck(TruckBase):
    id: int
    status: TruckStatus
    libre_key: Optional[str]
    shipments: list[TransporterShipment] = []
    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


class TruckNoShipments(TruckBase):
    id: int
    status: TruckStatus
    libre_key: Optional[str]
    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime
