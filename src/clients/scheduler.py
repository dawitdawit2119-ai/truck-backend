from __future__ import annotations

from typing import Optional

import boto3

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class SchedulerClient:
    def __init__(self) -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
            )
        else:
            boto_session = boto3.Session()
        self.client = boto_session.client("scheduler", region_name=CONFIG.AWS_REGION)
        logger.info(f"Creating Scheduler Client in {CONFIG.ENV.value} environment")

    def create_schedule(
        self,
        *,
        schedule_name: str,
        schedule_expression: str,
        body: str,
        queue_arn: str,
        role_arn: str,
    ) -> None:
        logger.info(
            "Creating schedule", extra={"schedule_name": schedule_name, "schedule_expression": schedule_expression}
        )
        try:
            self.client.create_schedule(
                Name=schedule_name,
                ScheduleExpression=schedule_expression,
                ScheduleExpressionTimezone="UTC",
                FlexibleTimeWindow={"Mode": "OFF"},
                Target={
                    "Arn": queue_arn,
                    "RoleArn": role_arn,
                    "Input": body,
                    "RetryPolicy": {"MaximumRetryAttempts": 0},
                },
            )
        except Exception:
            logger.exception(
                "Failed to create schedule",
                extra={"schedule_name": schedule_name, "schedule_expression": schedule_expression},
            )
            raise


_client: Optional[SchedulerClient] = None


def client() -> SchedulerClient:
    global _client
    if _client is None:
        _client = SchedulerClient()
    return _client
