from __future__ import annotations

from typing import Any
from typing import Dict

from src.core.app_logging import logger

from .base import Job


class ExampleJob(Job):
    """A trivial example job used for testing the framework."""

    async def run(self, payload: Dict[str, Any]) -> None:
        logger.info("Running ExampleJob", extra={"payload": payload})
