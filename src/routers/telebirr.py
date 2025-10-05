from __future__ import annotations

import httpx
from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import status
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.db import get_session
from src.jobs.queue import enqueue_job
from src.middlewares.auth_user import auth_shipper
from src.model.shipper import Shipper
from src.model.telebirr_payment import TelebirrPayment
from src.routers.responses import CustomORJSONResponse
from src.schemas.telebirr import TelebirrCallbackData
from src.schemas.telebirr import TelebirrOrderCreate
from src.schemas.telebirr import TelebirrOrderPayload

router = APIRouter(prefix="/telebirr", tags=["telebirr"])


@router.post("/createOrder")
def create_order(
    order_create: TelebirrOrderCreate,
    auth_user: Shipper = Depends(auth_shipper),
) -> CustomORJSONResponse:
    payload = {
        "title": order_create.title,
        "amount": order_create.amount,
        "shipment_id": str(order_create.shipment_id),
    }
    try:
        response = httpx.post(
            CONFIG.TELEBIRR_INTEGRATION_URL,
            json=payload,
            timeout=httpx.Timeout(15.0),
        )
        response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("Telebirr integration api request failed", extra={"payload": payload})
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Telebirr integration request failed",
        )

    try:
        payload_json = response.json()
    except ValueError:
        logger.exception("Telebirr integration returned non-JSON body")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Telebirr integration response malformed",
        )

    payment_url = payload_json.get("paymentUrl") if isinstance(payload_json, dict) else None
    if not payment_url:
        logger.error(
            "Telebirr integration response missing paymentUrl",
            extra={"response": payload_json},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Telebirr integration response missing paymentUrl",
        )

    return CustomORJSONResponse(TelebirrOrderPayload(payment_url=payment_url))


callback_router = APIRouter(prefix="/external/telebirr", tags=["telebirr"])


@callback_router.post("/callback")
def telebirr_callback(callback_data: TelebirrCallbackData, sess: Session = Depends(get_session)) -> dict[str, str]:
    logger.info("telebirr callback received", extra={**callback_data.model_dump()})

    payment = (
        sess.query(TelebirrPayment)
        .options(joinedload(TelebirrPayment.shipment))
        .filter(TelebirrPayment.merch_order_id == callback_data.merch_order_id)
        .one_or_none()
    )

    if not payment:
        logger.warning("Telebirr payment not found", extra={"merch_order_id": callback_data.merch_order_id})
        return {"code": "200", "msg": "payment not found"}

    if (
        payment.app_id != callback_data.appid
        or payment.merch_code != callback_data.merch_code
        or payment.total_amount != callback_data.total_amount
        or payment.trans_currency != callback_data.trans_currency
    ):  # check if payment.app_id = callback_data.appid
        logger.warning("Telebirr payment not completed", extra={"merch_order_id": payment.merch_order_id})
        return {"code": "200", "msg": "payment detail inconsistent"}
    payment.trade_status = callback_data.trade_status
    payment.payment_order_id = callback_data.payment_order_id
    payment.trans_id = callback_data.trans_id
    payment.trade_end_time = callback_data.trans_end_time
    payment.notify_time = callback_data.notify_time

    if payment.trade_status.upper() != "COMPLETED":
        logger.warning("Telebirr payment not completed", extra={"merch_order_id": payment.merch_order_id})
        return {"code": "200", "msg": "trade status not completed"}

    payment.shipment.is_paid = True
    sess.flush()

    job_payload = {"shipment_id": str(payment.shipment_id)}
    try:
        enqueue_job("dispatch_shipment", job_payload)
        logger.info(
            "dispatch_shipment job enqueued from telebirr callback",
            extra={"merch_order_id": payment.merch_order_id, "shipment_id": str(payment.shipment_id)},
        )
    except Exception:
        logger.exception(
            "failed to enqueue dispatch_shipment job from telebirr callback",
            extra={"merch_order_id": payment.merch_order_id, "shipment_id": str(payment.shipment_id)},
        )

    return {"code": "200", "msg": "success"}
