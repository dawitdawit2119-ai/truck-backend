from __future__ import annotations

from typing import Any
from typing import Dict
from uuid import UUID

from src.clients import s3
from src.core.app_logging import logger
from src.core.db import session_scope
from src.jobs.base import Job
from src.model.shipment import Shipment
from src.services.bol_service import extract_bol_fields_safe


class VerifyBolDocs(Job):
    async def run(self, payload: Dict[str, Any]) -> None:
        shipment_id_str = payload.get("shipment_id")
        bol_key = payload.get("bol_key")

        if not shipment_id_str or not bol_key:
            logger.error(
                "VerifyBOLDocs job missing required payload",
                extra={"payload": payload},
            )
            return

        try:
            shipment_id = UUID(shipment_id_str)
        except ValueError:
            logger.error(
                "VerifyBOLDocs job received invalid shipment_id",
                extra={"shipment_id": shipment_id_str},
            )
            return

        s3_client = s3.client()
        with session_scope() as sess:
            shipment = sess.query(Shipment).filter(Shipment.id == shipment_id).one_or_none()
            if shipment is None:
                logger.error(
                    "Shipment not found for BOL verification",
                    extra={"shipment_id": shipment_id_str},
                )
                return

            try:
                bol_bytes, bol_mime = s3_client.get_object_with_metadata(bol_key)
            except Exception:
                logger.exception(
                    "Unable to fetch BOL from S3",
                    extra={"shipment_id": shipment_id_str, "bol_key": bol_key},
                )
                return

            # Extract BOL fields using the dedicated service
            fields, ok, error_msg = extract_bol_fields_safe(bol_bytes, bol_mime)
            if not ok:
                logger.warning(
                    "BOL extraction failed",
                    extra={
                        "shipment_id": shipment_id_str,
                        "bol_key": bol_key,
                        "error": error_msg,
                    },
                )
                return

            # Log the extracted fields for now
            logger.info(
                "BOL fields extracted successfully",
                extra={
                    "shipment_id": shipment_id_str,
                    "bol_key": bol_key,
                    "fields": fields,
                },
            )
