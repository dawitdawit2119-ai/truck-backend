from __future__ import annotations

from fastapi import APIRouter
from fastapi import Depends
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

from src.core.config import CONFIG
from src.middlewares.basic_auth import basic_auth

router = APIRouter(
    tags=["ducks"],
)


@router.get("/ducks", include_in_schema=False)
def get_documentation(
    username: str = Depends(basic_auth(CONFIG.SWAGGER_USERNAME, CONFIG.SWAGGER_PASSWORD))
) -> HTMLResponse:
    return get_swagger_ui_html(openapi_url="openapi.json", title="docs")
