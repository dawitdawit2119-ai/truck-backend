from __future__ import annotations

import json
from functools import partial
from typing import Any
from typing import Iterator
from typing import Optional
from typing import Type

import httpx
from httpx import MockTransport
from pydantic import BaseModel

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class RequestMetadata(BaseModel):
    host: Optional[str] = None
    method: Optional[str] = None
    proto: Optional[str] = None
    uri: Optional[str] = None
    client: Optional[str] = None
    query_string: Optional[str] = None
    body: Optional[str] = None


def log_request(client: str, request: httpx.Request) -> None:
    logger.append_keys(
        request_metadata_3p=RequestMetadata(
            method=request.method,
            uri=str(request.url),
            client=client,
            body=request._content or "",  # type: ignore[arg-type]
        ).model_dump(exclude_none=True, exclude_unset=True)
    )
    logger.info(f"Outgoing Request from {client} started")


def log_response(client: str, response: httpx.Response) -> None:
    try:
        response_stream = response.read()

        try:
            response_json = json.loads(response_stream)
            if isinstance(response_json, str):
                response_body = {"response_text": response_json}
            else:
                response_body = response_json
        except json.JSONDecodeError:
            response_body = {"response_text": response_stream.decode("utf-8")}
    except httpx.StreamError:
        response_body = {"response_text": "Error reading response content"}
    logger.append_keys(unstructured_event=response_body)
    logger.info(f"Outgoing Request from {client} complete", extra={"status_code": response.status_code})


class CommonHTTPClient:
    def __init__(self, *args: Any, transport: httpx.BaseTransport = httpx.HTTPTransport(), **kwargs: Any):
        if CONFIG.ENV == Env.LOCAL_TEST:
            assert isinstance(transport, MockTransport), f"Unmocked {self.__class__} client in test"

        self._client = httpx.Client(
            *args,
            transport=transport,
            event_hooks={
                "request": [partial(log_request, self.__class__.__name__)],
                "response": [partial(log_response, self.__class__.__name__)],
            },
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
            **kwargs,
        )

    @classmethod
    def create(cls: Type[CommonHTTPClient]) -> Iterator[CommonHTTPClient]:
        assert CONFIG.ENV is not Env.LOCAL_TEST, f"Unmocked {cls.__name__} client in test"
        client = None
        try:
            client = cls()
            logger.info(f"Creating a {cls.__name__}")
            yield client
            logger.info(f"Cleaning up a {cls.__name__}")
        except Exception:
            logger.info(f"Failed to create {cls.__name__}", exc_info=True)
            raise
        finally:
            if client:
                client._client.close()
