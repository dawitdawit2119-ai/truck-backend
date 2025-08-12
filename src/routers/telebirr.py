from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi import Request
from fastapi import status

from src.clients.telebirr import TelebirrClient

# from src.core.app_logging import logger
from src.routers.responses import CustomORJSONResponse
from src.schemas.telebirr import TelebirrOrderCreate
from src.schemas.telebirr import TelebirrOrderResp

router = APIRouter(prefix="/telebirr", tags=["telebirr"])


@router.post("/createOrder")
def create_order(order_create: TelebirrOrderCreate) -> CustomORJSONResponse:
    """Create a Telebirr order and return the raw request string."""
    client = TelebirrClient()
    raw_request = client.create_order(title=order_create.title, amount=order_create.amount)

    return CustomORJSONResponse(TelebirrOrderResp(raw_request=raw_request))


callback_router = APIRouter(prefix="/external/telebirr", tags=["telebirr"])


@callback_router.post("/callback")
async def telebirr_callback(request: Request, payload: dict[str, Any]) -> CustomORJSONResponse:
    """Endpoint called by Telebirr after payment completion."""
    # Currently we just acknowledge the callback.
    print("payload", payload)
    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="success")
