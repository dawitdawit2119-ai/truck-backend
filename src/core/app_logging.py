from __future__ import annotations

import os

from aws_lambda_powertools import Logger

ENV = os.environ.get("ENV", "dev")
logger: Logger = Logger(service=f"backend-{ENV}")
