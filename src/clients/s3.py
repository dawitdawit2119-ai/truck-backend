from __future__ import annotations

from typing import Any

import boto3
from fastapi import UploadFile

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class S3Client:
    def __init__(self) -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
            )
        else:
            boto_session = boto3.Session()
        self.client = boto_session.client("s3", region_name=CONFIG.AWS_REGION)
        logger.info(f"Creating S3 Client in {CONFIG.ENV.value} environment")

    def upload_file(self, file: UploadFile, key_prefix: str, ext: str) -> None:
        # Do not trust original filename; use server-side validated extension
        file_key = f"{key_prefix}.{ext}"
        extra_args = {
            "ACL": "private",
        }
        if file.content_type:
            extra_args["ContentType"] = file.content_type
        self.client.upload_fileobj(file.file, CONFIG.S3_BUCKET, file_key, ExtraArgs=extra_args)

    def find_object_keys(self, key_prefix: str) -> Any:
        return self.client.list_objects_v2(Bucket=CONFIG.S3_BUCKET, Prefix=key_prefix)

    def get_presigned_url_read(self, key: str, expiration_seconds: int = 3600) -> Any:
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": CONFIG.S3_BUCKET, "Key": key}, ExpiresIn=expiration_seconds
        )

    def get_object_with_metadata(self, key: str) -> tuple[bytes, str | None]:
        response = self.client.get_object(Bucket=CONFIG.S3_BUCKET, Key=key)
        body = response.get("Body")
        if body is None:
            raise RuntimeError(f"S3 object body missing for key {key}")
        content_type = response.get("ContentType")
        return body.read(), content_type


_client = None


def client() -> S3Client:
    global _client
    if _client is None:
        _client = S3Client()
    return _client
