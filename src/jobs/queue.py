import json
from typing import Any
from typing import Dict
from uuid import uuid4

from src.clients import sqs
from src.core.app_logging import logger
from src.core.config import CONFIG


def enqueue_job(job_type: str, payload: Dict[str, Any], *, delay_seconds: int = 0) -> None:
    message_id = str(uuid4())
    logger.info("Enqueuing job", extra={"message_id": message_id, "job_type": job_type, "payload": payload})
    body = json.dumps({"job_type": job_type, "payload": payload})
    sqs.client().send_message(CONFIG.JOB_QUEUE_URL, body, message_id, delay_seconds=delay_seconds)
    logger.info("Job enqueued", extra={"message_id": message_id})
