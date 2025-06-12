from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from src.core.app_logging import logger
from src.jobs import JOB_REGISTRY, Job


async def _process_record(record: Dict[str, Any]) -> None:
    body = record.get("body")
    if body is None:
        logger.warning("Record missing body: %s", record)
        return
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        logger.error("Unable to decode record body: %s", body)
        return

    job_type = payload.get("job_type")
    data = payload.get("payload", {})
    job_cls = JOB_REGISTRY.get(job_type)
    if not job_cls:
        logger.error("Unknown job type: %s", job_type)
        return

    job: Job = job_cls()
    await job.run(data)


async def _async_handler(event: Dict[str, Any], context: Any) -> None:
    records = event.get("Records", [])
    for record in records:
        await _process_record(record)


def handler(event: Dict[str, Any], context: Any) -> None:
    """AWS Lambda entry point."""
    asyncio.run(_async_handler(event, context))
