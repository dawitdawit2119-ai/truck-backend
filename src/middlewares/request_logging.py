from __future__ import annotations

from typing import Awaitable
from typing import Callable
from typing import Optional

import jwt
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from src.core.app_logging import logger
from src.core.config import CONFIG


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        host = request.headers.get("host")
        proto = request.scope["scheme"]
        uri = request.scope["path"]
        query_string = request.scope["query_string"]
        method = request.method
        path = request.url.path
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

        logger.info(
            f"Incoming request {method} {path}",
            extra={
                "host": host,
                "proto": proto,
                "uri": uri,
                "query_string": query_string,
                "method": method,
                "path": path,
                "user_type": user_type,
            },
        )
        logger.info("API Request Started")
        response = await call_next(request)
        return response
