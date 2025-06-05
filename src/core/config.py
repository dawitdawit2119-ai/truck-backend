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
    S3_BUCKET: str


def get_secret_cached(secret_id: str) -> MutableMapping[str, str]:
    """
    Uses SecretCache under the hood. Caches for 60 minutes by default.
    """
    secret_str = _sm_cache.get_secret_string(secret_id)
    secrets: MutableMapping[str, str] = json.loads(secret_str)
    return secrets


def parse_dotenv(os_environ: MutableMapping[str, str] = os.environ) -> Config:
    config: dict[str, str | None] = {}
    if os_environ.get("ENV"):
        env: Env = Env(os_environ.get("ENV"))
        if env in [Env.LOCAL_TEST, Env.LOCAL_DEV]:
            config.update(dotenv_values(f"dotenv/{env.value}.env"))
            return Config.model_validate(config)

    config.update(get_secret_cached("backend"))
    return Config.model_validate(config)


_sm_client = boto3.client("secretsmanager", region_name="us-east-1")
_sm_cache = SecretCache(
    config=SecretCacheConfig(),
    client=_sm_client,
)

CONFIG = parse_dotenv()
