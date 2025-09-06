from __future__ import annotations

from typing import Optional
from typing import Union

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
from src.model.business_developer import BusinessDeveloper
from src.model.driver import Driver
from src.model.shipper import Shipper
from src.model.transporter import Transporter


def get_user_by_type(
    user_type: Optional[UserType], email: Optional[str], sess: Session = Depends(get_session)
) -> Shipper | Driver | Transporter | BusinessDeveloper | None:
    match user_type:
        case UserType.Shipper:
            return sess.query(Shipper).filter(Shipper.email == email).first()
        case UserType.Driver:
            return sess.query(Driver).filter(Driver.email == email).first()
        case UserType.Transporter:
            return sess.query(Transporter).filter(Transporter.company_email == email).first()
        case UserType.BD:
            return sess.query(BusinessDeveloper).filter(BusinessDeveloper.email == email).first()
        case _:
            raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Invalid user type")


def auth_user(
    req: Request,
    sess: Session = Depends(get_session),
    web_token: Optional[str] = Cookie(alias="webToken", default=None),
    device_id: str = Cookie(alias="deviceId"),
) -> Union[Shipper, Driver, Transporter, BusinessDeveloper]:
    # if not authorization:
    #     raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing access token")
    if not web_token:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing access token")

    try:
        payload = jwt.decode(web_token, CONFIG.TOKEN_SECRET, algorithms=["HS256"])
        id = payload.get("sub")
        user_type = UserType(payload.get("user_type")) if payload.get("user_type") else payload.get("user_type")
        email = payload.get("email")
        jti = payload.get("jti")
        if id is None:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")
        auth_user = get_user_by_type(user_type, email, sess)
        if auth_user is None or str(auth_user.id) != id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    except jwt.ExpiredSignatureError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token expired")
    except jwt.InvalidTokenError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    # In non-test environments, require JTI to be present in access token
    if not jti:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    partition_key = f"{user_type.value}#{auth_user.id}"
    try:
        item = dynamodb.client().get_item(partition_key, device_id)
    except Exception:
        item = None
    if not item:
        if CONFIG.ENV is not Env.LOCAL_TEST:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid session")
        return auth_user
    stored_hash = item.get("access_jti_hash", {}).get("S")
    if jti and stored_hash != hash_token(jti):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token revoked")
    stored_ip = item.get("ip_address", {}).get("S")
    stored_ua = item.get("user_agent", {}).get("S")
    current_ip = req.client.host if req.client else ""
    current_ua = req.headers.get("User-Agent", "")
    if (stored_ip and stored_ip != current_ip) and (stored_ua and stored_ua != current_ua):
        logger.warning(
            "suspicious activity",
            extra=dict(
                stored_ip=stored_ip,
                access_ip=current_ip,
                stored_ua=stored_ua,
                access_ua=current_ua,
                auth_id=auth_user.id,
                user_type=user_type.value,
            ),
        )
        dynamodb.client().delete_item(partition_key, device_id)
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Please login again")

    return auth_user


def auth_shipper(user: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user)) -> Shipper:
    if not isinstance(user, Shipper):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    return user


def auth_driver(user: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user)) -> Driver:
    if not isinstance(user, Driver):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    return user


def auth_transporter(user: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user)) -> Transporter:
    if not isinstance(user, Transporter):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    return user


def auth_bd(
    user: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user),
) -> BusinessDeveloper:
    if not isinstance(user, BusinessDeveloper):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    return user
