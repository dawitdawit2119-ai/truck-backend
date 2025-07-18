from __future__ import annotations

from typing import Union

from fastapi import APIRouter
from fastapi import Depends
from fastapi import status
from sqlalchemy.orm import Session

from src.constants import UserType
from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_user
from src.model.business_developer import BusinessDeveloper
from src.model.device import Device
from src.model.driver import Driver
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.routers.responses import CustomORJSONResponse
from src.schemas.device import Device as DeviceSchema
from src.schemas.device import DeviceCreate

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("", response_model=DeviceSchema)
def add_or_update_device(
    device: DeviceCreate,
    sess: Session = Depends(get_session),
    auth_user_obj: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user),
) -> CustomORJSONResponse:
    if isinstance(auth_user_obj, Shipper):
        user_id = str(auth_user_obj.id)
        user_type = UserType.Shipper
    elif isinstance(auth_user_obj, Driver):
        user_id = str(auth_user_obj.id)
        user_type = UserType.Driver
    elif isinstance(auth_user_obj, Transporter):
        user_id = str(auth_user_obj.id)
        user_type = UserType.Transporter
    elif isinstance(auth_user_obj, BusinessDeveloper):
        user_id = str(auth_user_obj.id)
        user_type = UserType.BD
    else:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Incorrect user type")

    existing = (
        sess.query(Device)
        .filter(
            Device.user_id == user_id,
            Device.user_type == user_type,
            Device.platform == device.platform,
        )
        .one_or_none()
    )

    if existing:
        existing.fcm_token = device.fcm_token
        msg = "Device updated"
    else:
        new_device = Device(
            user_id=user_id,
            user_type=user_type,
            platform=device.platform,
            fcm_token=device.fcm_token,
            created_by=1,
            updated_by=1,
        )
        sess.add(new_device)
        existing = new_device
        msg = "Device added"

    sess.flush()
    return CustomORJSONResponse(DeviceSchema.model_validate(existing), msg=msg, code=status.HTTP_200_OK)
