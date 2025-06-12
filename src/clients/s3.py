from __future__ import annotations

from typing import Any

import boto3
from fastapi import UploadFile

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class S3Client:
    def __init__(self, region_name: str = "us-east-1") -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
                region_name="us-east-1",
            )
        else:
            boto_session = boto3.Session(
                region_name=region_name,
            )
        self.client = boto_session.client("s3", region_name=region_name)
        logger.info(f"Creating S3 Client in {CONFIG.ENV.value} environment")

    def upload_file(self, file: UploadFile, key_prefix: str) -> None:
        file_ext = file.filename.split(".")[-1]  # type: ignore[union-attr]
        file_key = f"{key_prefix}.{file_ext}"
        self.client.upload_fileobj(file.file, CONFIG.S3_BUCKET, file_key, ExtraArgs={"ACL": "private"})

    def find_object_keys(self, key_prefix: str) -> Any:
        return self.client.list_objects_v2(Bucket=CONFIG.S3_BUCKET, Prefix=key_prefix)

    def get_presigned_url_read(self, key: str, expiration_seconds: int = 3600) -> Any:
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": CONFIG.S3_BUCKET, "Key": key}, ExpiresIn=expiration_seconds
        )


_client = None


def client() -> S3Client:
    global _client
    if _client is None:
        _client = S3Client()
    return _client
