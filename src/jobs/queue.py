import json
import os
from typing import Any
from typing import Dict

from src.clients import sqs
from src.core.app_logging import logger

_client = None


def _client_instance() -> sqs.SQSClient:
    global _client
    if _client is None:
        _client = sqs.client()
    return _client


def enqueue_job(job_type: str, payload: Dict[str, Any], *, delay_seconds: int = 0) -> None:
    """Send a job message to the SQS queue."""
    queue_url = os.environ.get("JOB_QUEUE_URL")
    if not queue_url:
        logger.error("JOB_QUEUE_URL not configured")
        return

    body = json.dumps({"job_type": job_type, "payload": payload})
    client = _client_instance()
    client.send_message(queue_url, body, delay_seconds=delay_seconds)
