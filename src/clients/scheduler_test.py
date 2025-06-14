from __future__ import annotations

from src.clients.scheduler import SchedulerClient
from src.core.config import CONFIG
from src.core.config import Env


def test_scheduler_client_region_default() -> None:
    client = SchedulerClient()
    expected_region = "af-south-1" if CONFIG.ENV is Env.PROD else "us-east-1"
    assert client.client.meta.region_name == expected_region
