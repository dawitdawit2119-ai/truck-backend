import json
import os
from datetime import datetime
from typing import Any
from typing import Dict
from urllib.parse import urlparse
from uuid import uuid4

from src.clients import scheduler
from src.clients import sqs
from src.core.app_logging import logger
from src.core.config import CONFIG


def enqueue_job(job_type: str, payload: Dict[str, Any], *, delay_seconds: int = 0) -> None:
    message_id = str(uuid4())
    logger.info("Enqueuing job", extra={"message_id": message_id, "job_type": job_type, "payload": payload})
    body = json.dumps({"job_type": job_type, "payload": payload})
    sqs.client().send_message(CONFIG.JOB_QUEUE_URL, body, message_id, delay_seconds=delay_seconds)
    logger.info("Job enqueued", extra={"message_id": message_id})


def _queue_arn_from_url(url: str) -> str:
    parsed = urlparse(url)
    parts = parsed.path.lstrip("/").split("/")
    account_id, queue_name = parts[0], parts[1]
    region = parsed.netloc.split(".")[1]
    return f"arn:aws:sqs:{region}:{account_id}:{queue_name}"


def schedule_job_at(job_type: str, payload: Dict[str, Any], run_at: datetime) -> None:
    schedule_name = str(uuid4())
    logger.info("Scheduling job", extra={"schedule_name": schedule_name, "job_type": job_type, "payload": payload})
    body = json.dumps({"job_type": job_type, "payload": payload})
    queue_arn = _queue_arn_from_url(CONFIG.JOB_QUEUE_URL)
    role_arn = os.environ.get("SCHEDULER_ROLE_ARN", "")
    scheduler.client().create_schedule(
        name=schedule_name,
        schedule_expression=f"at({run_at.strftime('%Y-%m-%dT%H:%M:%SZ')})",
        body=body,
        queue_arn=queue_arn,
        role_arn=role_arn,
    )
    logger.info("Job scheduled", extra={"schedule_name": schedule_name})
