from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.openapi.utils import get_openapi
from mangum import Mangum

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env
from src.core.exceptions import CustomHTTPException
from src.core.exceptions import custom_http_exception_handler
from src.core.third_party_logging import install_third_party_client_logging
from src.middlewares import ExceptionHandlerMiddleware
from src.middlewares.basic_auth import basic_auth
from src.middlewares.request_logging import AWSCorrelationIdLoggingMiddleware
from src.middlewares.request_logging import RequestLoggingMiddleware
from src.middlewares.security_headers import SecurityHeadersMiddleware
from src.routers import address_book_entry
from src.routers import auth
from src.routers import bd
from src.routers import device
from src.routers import driver
from src.routers import ducks
from src.routers import location
from src.routers import public
from src.routers import shipment
from src.routers import shipper
from src.routers import telebirr
from src.routers import transporter
from src.routers import truck


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    loop = asyncio.get_running_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=CONFIG.THREAD_COUNT))
    install_third_party_client_logging()
    yield


# app = FastAPI(docs_url="/ducks", redoc_url=None, openapi_url="/openapi.json", lifespan=lifespan)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

handler = Mangum(app)
handler = logger.inject_lambda_context(handler, clear_state=True)
if CONFIG.ENV == Env.DEV:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://dev-transporter.wetruck.ai",
            "https://dev-shipper.wetruck.ai",
            "https://dev-driver.wetruck.ai",
            "https://dev-bd.wetruck.ai",
            # "http://dev.web.wetruck.ai:8991",
            # "http://dev.web.wetruck.ai:8992",
            # "http://dev.web.wetruck.ai:8993",
            # "http://dev.web.wetruck.ai:8994",
            # "http://localhost:8991",
            # "http://localhost:8992",
            # "http://localhost:8993",
            # "http://localhost:8994",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
elif CONFIG.ENV == Env.PROD:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://transporter.wetruck.ai",
            "https://shipper.wetruck.ai",
            "https://driver.wetruck.ai",
            "https://bd.wetruck.ai",
            "https://www.wetruck.ai",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
elif CONFIG.ENV == Env.LOCAL_DEV:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://www.wetruck.ai",
            "http://dev.web.wetruck.ai:8991",
            "http://dev.web.wetruck.ai:8992",
            "http://dev.web.wetruck.ai:8993",
            "http://dev.web.wetruck.ai:8994",
            # "http://localhost:8991",
            # "http://localhost:8992",
            # "http://localhost:8993",
            # "http://localhost:8994",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8991",
            "http://localhost:8992",
            "http://localhost:8993",
            "http://localhost:8994",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(AWSCorrelationIdLoggingMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ExceptionHandlerMiddleware)
app.add_exception_handler(CustomHTTPException, custom_http_exception_handler)
if CONFIG.ENV != Env.PROD:
    app.include_router(ducks.router)

api_routers = [
    auth.router,
    bd.router,
    shipper.router,
    driver.router,
    shipment.router,
    address_book_entry.router,
    transporter.router,
    truck.router,
    location.router,
    device.router,
    telebirr.router,
    public.router,
]

for router in api_routers:
    app.include_router(router, prefix="/api/v1")

app.include_router(telebirr.callback_router)


@app.get("/openapi.json", tags=["ducks"], include_in_schema=False)
def openapi(username: str = Depends(basic_auth(CONFIG.SWAGGER_USERNAME, CONFIG.SWAGGER_PASSWORD))) -> dict[str, Any]:
    openapi_schema = get_openapi(
        title="FastAPI",
        version="0.1.0",
        routes=app.routes,
    )
    openapi_schema.setdefault("components", {}).setdefault("securitySchemes", {})
    openapi_schema["components"]["securitySchemes"]["bearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
    }
    openapi_schema["security"] = [{"bearerAuth": []}]
    return openapi_schema


@app.get("/healthcheck")
def root() -> dict[str, str]:
    return {"message": "Hello World"}


# import sys
# import os
# import uvicorn

# if __name__ == "__main__":
#     is_bundled = getattr(sys, "frozen", False)
#     env = os.environ.get("ENV", "dev")
#     print(f"Starting application in {env} mode")

#     reload_enabled = (env == "dev") and not is_bundled
#     uvicorn.run(
#         "src.main:app",  # Import path for the app
#         host="0.0.0.0",
#         port=8000,
#         reload=reload_enabled,  # Enable hot-reload only in "dev" mode
#     )
