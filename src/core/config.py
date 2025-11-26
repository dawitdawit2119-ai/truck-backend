from __future__ import annotations

import json
import os
from enum import Enum
from typing import MutableMapping

import boto3
from aws_secretsmanager_caching import SecretCache  # type: ignore
from aws_secretsmanager_caching import SecretCacheConfig
from pydantic import BaseModel
from pydantic import EmailStr

from dotenv import dotenv_values


class Env(Enum):
    LOCAL_TEST = "local_test"
    PROD = "prod"
    DEV = "dev"
    LOCAL_DEV = "local_dev"


class Config(BaseModel):
    DB_NAME: str
    DB_PASS: str
    DB_HOST: str
    DB_USER: str
    DB_PORT: int
    ENV: Env
    THREAD_COUNT: int
    PEPPER: str
    TOKEN_SECRET: str
    INSECURE_COOKIE_INSECURE: bool
    SWAGGER_USERNAME: str
    SWAGGER_PASSWORD: str
    COOKIE_DOMAIN: str
    MAIL_USERNAME: str
    MAIL_PASSWORD: str
    MAIL_FROM: EmailStr
    MAIL_PORT: int
    MAIL_SERVER: str
    GOOGLE_MAPS_API_KEY: str
    GOOGLE_DOCUMENT_AI_PROJECT_ID: str
    GOOGLE_DOCUMENT_AI_LOCATION: str
    GOOGLE_DOCUMENT_AI_OCR_PROCESSOR_ID: str
    GOOGLE_DOCUMENT_AI_ID_VERIFICATION_PROCESSOR_ID: str
    GOOGLE_DOCUMENT_AI_BOL_PROCESSOR_ID: str
    GOOGLE_DOCUMENT_AI_CREDENTIALS_JSON: str
    GOOGLE_DOCUMENT_AI_IMPERSONATION_SERVICE_ACCOUNT: str | None = None
    S3_BUCKET: str
    JOB_QUEUE_URL: str
    AWS_REGION: str
    SCHEDULER_ROLE_ARN: str
    FCM_CONFIG: str
    FCM_SERVICE_ACCOUNT: str
    FCM_PROJECT_ID: str
    TELEBIRR_INTEGRATION_URL: str
    REFRESH_TOKEN_TABLE: str
    AUTH_BLOCKLIST_TABLE: str
    GOOGLE_CLIENT_ID: str
    ALLOWED_DOMAIN: str
    GPS_USERNAME: str
    GPS_PASSWORD: str


_sm_client = boto3.client("secretsmanager")
_sm_cache = SecretCache(
    config=SecretCacheConfig(),
    client=_sm_client,
)


def get_secret_cached(secret_id: str) -> MutableMapping[str, str]:
    """
    Uses SecretCache under the hood. Caches for 60 minutes by default.
    """
    secret_str = _sm_cache.get_secret_string(secret_id)
    secrets: MutableMapping[str, str] = json.loads(secret_str)
    return secrets


def parse_dotenv(os_environ: MutableMapping[str, str] = os.environ) -> Config:
    env: Env = Env(os_environ.get("ENV"))
    config: dict[str, str | None] = {}
    config.update(os_environ)
    if env in [Env.LOCAL_TEST, Env.LOCAL_DEV]:
        config.update(dotenv_values(f"dotenv/{env.value}.env"))
    else:
        config.update(get_secret_cached("backend"))
    return Config.model_validate(config)


CONFIG = parse_dotenv()
