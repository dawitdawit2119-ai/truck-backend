from __future__ import annotations

from typing import Any
from typing import Dict

from src.clients import fcm
from src.constants import UserType
from src.core.app_logging import logger
from src.core.db import session_scope
from src.jobs.base import Job
from src.model.device import Device


class NotifyTransporterNewShipment(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        user_id = payload.get("user_id")
        user_type = payload.get("user_type")
        title = payload.get("title")
        body = payload.get("body")
        data = payload.get("data", {})
        if not user_id or not user_type or not title or not body:
            logger.error("Push notification job missing required fields")
            return

        with session_scope() as sess:
            tokens = [
                t
                for (t,) in sess.query(Device.fcm_token)
                .filter(Device.user_id == str(user_id), Device.user_type == UserType(user_type))
                .all()
            ]

        if not tokens:
            logger.info("No device tokens found", extra=dict(user_id=user_id, user_type=user_type))
            return

        for token in tokens:
            try:
                fcm.client().send(token, title, body, data)
            except Exception:
                logger.exception("FCM send failed", extra=dict(token=token, user_id=user_id))
