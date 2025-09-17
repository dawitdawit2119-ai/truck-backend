from __future__ import annotations

from typing import Any
from typing import Optional

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeSerializer

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env

HASH_KEY = "user_type_user_id"
RANGE_KEY = "user_device"


class DynamoDBClient:
    def __init__(self) -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            boto_session = boto3.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
            )
        else:
            boto_session = boto3.Session()
        self.client = boto_session.client("dynamodb", region_name=CONFIG.AWS_REGION)
        self.table_name = CONFIG.REFRESH_TOKEN_TABLE
        self._serializer = TypeSerializer()
        logger.info(f"Creating DynamoDB Client in {CONFIG.ENV.value} environment")

    def _serialize_key(self, hash_key: str, range_key: str) -> dict[str, Any]:
        return {
            HASH_KEY: self._serializer.serialize(hash_key),
            RANGE_KEY: self._serializer.serialize(range_key),
        }

    # ---- Generic helpers for multiple tables ----
    def _serialize_map(self, data: dict[str, Any]) -> dict[str, Any]:
        return {k: self._serializer.serialize(v) for k, v in data.items()}

    def get_item_raw(self, table_name: str, key: dict[str, Any]) -> Optional[dict[str, Any]]:
        key_ser = self._serialize_map(key)
        response = self.client.get_item(TableName=table_name, Key=key_ser, ConsistentRead=True)
        return response.get("Item")  # type: ignore [no-any-return]

    def put_item_raw(self, table_name: str, item: dict[str, Any]) -> None:
        item_ser = self._serialize_map(item)
        self.client.put_item(TableName=table_name, Item=item_ser)

    def update_item_raw(self, table_name: str, key: dict[str, Any], attributes: dict[str, Any]) -> None:
        key_ser = self._serialize_map(key)
        update_parts = []
        expr_attr_vals: dict[str, Any] = {}
        for attr_key, value in attributes.items():
            placeholder = f":{attr_key}"
            update_parts.append(f"{attr_key} = {placeholder}")
            expr_attr_vals[placeholder] = self._serializer.serialize(value)
        update_expression = "SET " + ", ".join(update_parts)
        self.client.update_item(
            TableName=table_name,
            Key=key_ser,
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expr_attr_vals,
        )

    def get_item(self, hash_key: str, range_key: str) -> Optional[dict[str, Any]]:
        key = self._serialize_key(hash_key, range_key)
        response = self.client.get_item(TableName=self.table_name, Key=key)
        return response.get("Item")  # type: ignore [no-any-return]

    def delete_item(self, hash_key: str, range_key: str) -> None:
        key = self._serialize_key(hash_key, range_key)
        self.client.delete_item(TableName=self.table_name, Key=key)

    def delete_by_hash_key(self, hash_key: str) -> None:
        resp = self.client.query(TableName=self.table_name, KeyConditionExpression=Key("pk").eq(hash_key))

        for item in resp["Items"]:
            range_key = item[RANGE_KEY]["S"]
            key = self._serialize_key(hash_key, range_key)
            self.client.delete_item(TableName=self.table_name, Key=key)

    def put_item(self, hash_key: str, range_key: str, attributes: dict[str, Any]) -> None:
        item = self._serialize_key(hash_key, range_key)
        for attr_key, value in attributes.items():
            item[attr_key] = self._serializer.serialize(value)
        self.client.put_item(TableName=self.table_name, Item=item)

    def update_item(self, hash_key: str, range_key: str, attributes: dict[str, Any]) -> None:
        key = self._serialize_key(hash_key, range_key)
        update_parts = []
        expr_attr_vals: dict[str, Any] = {}
        for attr_key, value in attributes.items():
            placeholder = f":{attr_key}"
            update_parts.append(f"{attr_key} = {placeholder}")
            expr_attr_vals[placeholder] = self._serializer.serialize(value)
        update_expression = "SET " + ", ".join(update_parts)
        self.client.update_item(
            TableName=self.table_name,
            Key=key,
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expr_attr_vals,
        )


_client: Optional[DynamoDBClient] = None


def client() -> DynamoDBClient:
    global _client
    if _client is None:
        _client = DynamoDBClient()
    return _client
