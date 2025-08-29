from __future__ import annotations

from botocore.stub import Stubber

from src.clients.dynamodb import HASH_KEY
from src.clients.dynamodb import RANGE_KEY
from src.clients.dynamodb import DynamoDBClient
from src.core.config import CONFIG
from src.core.config import Env


def test_dynamodb_client_region_default() -> None:
    client = DynamoDBClient()
    expected_region = "af-south-1" if CONFIG.ENV is Env.PROD else "us-east-1"
    assert client.client.meta.region_name == expected_region


def test_dynamodb_client_put_get_update_delete() -> None:
    dynamo = DynamoDBClient()
    stubber = Stubber(dynamo.client)

    key = {HASH_KEY: {"S": "type_user"}, RANGE_KEY: {"S": "device1"}}
    item = {HASH_KEY: {"S": "type_user"}, RANGE_KEY: {"S": "device1"}, "refresh_token": {"S": "token"}}
    stubber.add_response(
        "put_item",
        {},
        {"TableName": CONFIG.REFRESH_TOKEN_TABLE, "Item": item},
    )
    stubber.add_response(
        "get_item",
        {"Item": {"refresh_token": {"S": "token"}}},
        {"TableName": CONFIG.REFRESH_TOKEN_TABLE, "Key": key},
    )
    stubber.add_response(
        "update_item",
        {},
        {
            "TableName": CONFIG.REFRESH_TOKEN_TABLE,
            "Key": key,
            "UpdateExpression": "SET refresh_token = :refresh_token",
            "ExpressionAttributeValues": {":refresh_token": {"S": "newtoken"}},
        },
    )
    stubber.add_response(
        "delete_item",
        {},
        {"TableName": CONFIG.REFRESH_TOKEN_TABLE, "Key": key},
    )

    stubber.activate()
    dynamo.put_item("type_user", "device1", {"refresh_token": "token"})
    item = dynamo.get_item("type_user", "device1")  # type: ignore [assignment]
    assert item == {"refresh_token": {"S": "token"}}
    dynamo.update_item("type_user", "device1", {"refresh_token": "newtoken"})
    dynamo.delete_item("type_user", "device1")
    stubber.deactivate()
