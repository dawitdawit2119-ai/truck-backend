from __future__ import annotations

from typing import Optional

import boto3

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class SQSClient:
    def __init__(self) -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
            )
        else:
            boto_session = boto3.Session()

        self.client = boto_session.client("sqs", region_name=CONFIG.AWS_REGION)
        logger.info(f"Creating SQS Client in {CONFIG.ENV.value} environment")

    def send_message(self, queue_url: str, message_body: str, message_id: str, delay_seconds: int = 0) -> None:
        self.client.send_message(
            QueueUrl=queue_url,
            MessageBody=message_body,
            MessageDeduplicationId=message_id,
            MessageGroupId=message_id,
            DelaySeconds=delay_seconds,
        )


_client: Optional[SQSClient] = None


def client() -> SQSClient:
    global _client
    if _client is None:
        _client = SQSClient()
    return _client
