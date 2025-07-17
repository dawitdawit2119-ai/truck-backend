from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.core.db import get_session
from src.model.device import Device
from src.routers.responses import CustomORJSONResponse
from src.schemas.device import Device as DeviceSchema
from src.schemas.device import DeviceCreate

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("", response_model=DeviceSchema)
def add_or_update_device(device: DeviceCreate, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    existing = (
        sess.query(Device)
        .filter(
            Device.user_id == str(device.user_id),
            Device.user_type == device.user_type,
            Device.platform == device.platform,
        )
        .one_or_none()
    )

    if existing:
        existing.fcm_token = device.fcm_token
        msg = "Device updated"
    else:
        new_device = Device(
            user_id=str(device.user_id),
            user_type=device.user_type,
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
