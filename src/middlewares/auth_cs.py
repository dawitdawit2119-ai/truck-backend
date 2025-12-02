from typing import Optional

import jwt
from fastapi import Cookie
from fastapi import Depends
from fastapi import Request
from fastapi import status
from sqlalchemy.orm import Session

from src.clients import dynamodb
from src.constants import UserType
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env
from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
from src.core.security import hash_token
from src.model.customer_support import CustomerSupport


def auth_cs_user(
    req: Request,
    sess: Session = Depends(get_session),
    web_token: Optional[str] = Cookie(alias="webToken", default=None),
    device_id: str = Cookie(alias="deviceId"),
) -> CustomerSupport:
    """
    Authenticate CustomerSupport users via webToken (Google SSO).
    This is separate from password-based login users.
    """
    if not web_token:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing access token")

    try:
        payload = jwt.decode(web_token, CONFIG.TOKEN_SECRET, algorithms=["HS256"])
        user_type = UserType(payload.get("user_type"))
        if user_type != UserType.CS:
            raise CustomHTTPException(status_code=status.HTTP_403_FORBIDDEN, msg="Unauthorized user type")

        email = payload.get("email")
        user_id = payload.get("sub")
        jti = payload.get("jti")
        if not user_id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

        user = sess.query(CustomerSupport).filter_by(email=email).first()
        if not user or str(user.id) != user_id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")

    except jwt.ExpiredSignatureError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token expired")
    except jwt.InvalidTokenError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    if not jti:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    # DynamoDB session/JTI check
    partition_key = f"{UserType.CS.value}#{user.id}"
    try:
        item = dynamodb.client().get_item(partition_key, device_id)
    except Exception:
        item = None

    if not item:
        if CONFIG.ENV is not Env.LOCAL_TEST:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid session")
        return user

    stored_hash = item.get("access_jti_hash", {}).get("S")
    if stored_hash != hash_token(jti):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token revoked")

    stored_ip = item.get("ip_address", {}).get("S")
    stored_ua = item.get("user_agent", {}).get("S")
    current_ip = req.client.host if req.client else ""
    current_ua = req.headers.get("User-Agent", "")

    if (stored_ip and stored_ip != current_ip) and (stored_ua and stored_ua != current_ua):
        logger.warning(
            "Suspicious activity detected for CustomerSupport",
            extra=dict(
                stored_ip=stored_ip,
                current_ip=current_ip,
                stored_ua=stored_ua,
                current_ua=current_ua,
                user_id=user.id,
            ),
        )
        dynamodb.client().delete_item(partition_key, device_id)
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Please login again")

    return user
