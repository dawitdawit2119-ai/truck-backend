from __future__ import annotations

from typing import Optional

import boto3

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class SQSClient:
    def __init__(self, region_name: Optional[str] = None) -> None:
        if region_name is None:
            region_name = "af-south-1" if CONFIG.ENV is Env.PROD else "us-east-1"

        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
                region_name="us-east-1",
            )
        else:
            boto_session = boto3.Session(region_name=region_name)

        self.client = boto_session.client("sqs", region_name=region_name)
        logger.info(f"Creating SQS Client in {CONFIG.ENV.value} environment")

    def send_message(self, queue_url: str, message_body: str, delay_seconds: int = 0) -> None:
        self.client.send_message(
            QueueUrl=queue_url,
            MessageBody=message_body,
            DelaySeconds=delay_seconds,
        )


_client: Optional[SQSClient] = None


def client() -> SQSClient:
    global _client
    if _client is None:
        _client = SQSClient()
    return _client
