from __future__ import annotations

from src.clients.sqs import SQSClient
from src.core.config import CONFIG
from src.core.config import Env


def test_sqs_client_region_default() -> None:
    client = SQSClient()
    expected_region = "af-south-1" if CONFIG.ENV is Env.PROD else "us-east-1"
    assert client.client.meta.region_name == expected_region
