from __future__ import annotations

from typing import Awaitable, Callable
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from src.core.app_logging import logger


class AWSCorrelationIdLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        aws_context = request.scope.get("aws.context")
        request_id = (
            getattr(aws_context, "aws_request_id", None) if aws_context else None
        )
        logger.set_correlation_id(request_id or str(uuid.uuid4()))
        correlation_id = logger.get_correlation_id()
        logger.info(
            "AWS Correlation ID set",
            extra={"correlation_id": correlation_id},
        )
        response = await call_next(request)
        return response

