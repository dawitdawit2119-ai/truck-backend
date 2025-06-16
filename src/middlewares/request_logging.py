from __future__ import annotations

import uuid
from typing import Awaitable
from typing import Callable
from typing import Optional

import jwt
from fastapi import Request
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from src.core.app_logging import logger
from src.core.config import CONFIG


class RequestMetadata(BaseModel):
    host: Optional[str] = None
    method: Optional[str] = None
    proto: Optional[str] = None
    uri: Optional[str] = None
    client: Optional[str] = None
    query_string: Optional[str] = None
    body: Optional[str] = None


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        ctx = RequestMetadata(
            host=request.headers.get("host"),
            method=request.method,
            proto=request.scope["scheme"],
            uri=request.scope["path"],
            query_string=request.scope["query_string"],
        ).model_dump(exclude_unset=True, exclude_none=True)

        token: Optional[str] = request.cookies.get("webToken")
        if not token:
            authorization = request.headers.get("Authorization")
            if authorization:
                parts = authorization.split(" ")
                if len(parts) == 2 and parts[0].lower() == "bearer":
                    token = parts[1]
        user_type: Optional[str] = None
        if token:
            try:
                payload = jwt.decode(token, CONFIG.TOKEN_SECRET, algorithms=["HS256"])
                user_type = payload.get("user_type")
            except Exception:
                pass

        logger.append_keys(request_meta=ctx, uesr_type=user_type)
        logger.info("API Request Started")
        response = await call_next(request)
        return response


class AWSCorrelationIdLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        aws_context = request.scope.get("aws.context")
        request_id = getattr(aws_context, "aws_request_id", None) if aws_context else None
        logger.set_correlation_id(request_id or str(uuid.uuid4()))
        response = await call_next(request)
        return response
