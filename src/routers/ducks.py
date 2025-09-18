from __future__ import annotations

# import httpx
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


# @router.get("/ducks/myip", tags=["ducks"], include_in_schema=False)
# def get_egress_ip() -> dict[str, str]:
#     """Fetch and return the server's public egress IP (via NAT if configured)."""
#     try:
#         with httpx.Client(timeout=5.0) as client:
#             r = client.get("https://api.ipify.org", params={"format": "json"})
#             r.raise_for_status()
#             data = r.json()
#             ip = data.get("ip", "")
#             return {"ip": ip, "source": "api.ipify.org"}
#     except Exception:
#         # Avoid leaking internal errors; signal failure clearly
#         return {"ip": "", "error": "unreachable", "source": "api.ipify.org"}
