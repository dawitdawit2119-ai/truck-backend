from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi import Depends
from fastapi import Request
from fastapi import status

from src.clients.telebirr import TelebirrClient
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env
from src.middlewares.auth_user import auth_shipper
from src.model.shipper import Shipper
from src.routers.responses import CustomORJSONResponse
from src.schemas.telebirr import TelebirrOrderCreate
from src.services.telebirr_sign import verify_signature_for_request

router = APIRouter(prefix="/telebirr", tags=["telebirr"])


@router.post("/createOrder")
def create_order(
    order_create: TelebirrOrderCreate,
    auth_user: Shipper = Depends(auth_shipper),
) -> str:
    client = TelebirrClient()
    raw_request = client.create_order(title=order_create.title, amount=order_create.amount)

    return raw_request


callback_router = APIRouter(prefix="/external/telebirr", tags=["telebirr"])


@callback_router.post("/callback")
async def telebirr_callback(request: Request, payload: dict[str, Any]) -> CustomORJSONResponse:
    # public_key = CONFIG.TELEBIRR_PUBLIC_KEY
    # if not public_key:
    #     # In non-local envs, require signature verification to be configured
    #     if CONFIG.ENV not in [Env.LOCAL_DEV, Env.LOCAL_TEST]:
    #         logger.warning("Telebirr public key not configured; rejecting callback")
    #         return CustomORJSONResponse(code=status.HTTP_403_FORBIDDEN, msg="forbidden")
    #     else:
    #         logger.warning("Telebirr public key not set (dev/test); skipping verification")
    #         return CustomORJSONResponse(code=status.HTTP_200_OK, msg="ok")

    # ok = verify_signature_for_request(payload, public_key)
    # if not ok:
    #     logger.warning("Telebirr callback signature verification failed")
    #     return CustomORJSONResponse(code=status.HTTP_403_FORBIDDEN, msg="forbidden")

    # logger.info("Telebirr callback verified successfully")
    logger.info("telebirr callback received", extra={**payload})
    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="success")
