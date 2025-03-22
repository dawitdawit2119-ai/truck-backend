import os
from enum import Enum
from typing import MutableMapping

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
    SHIPPER_S3_BUCKET: str


def parse_dotenv(os_environ: MutableMapping[str, str] = os.environ) -> Config:
    env: Env = Env(os_environ.get("ENV"))
    config: dict[str, str | None] = {}
    config.update(dotenv_values(f"dotenv/{env.value}.env"))
    config.update(os_environ)
    return Config.model_validate(config)


CONFIG = parse_dotenv()
