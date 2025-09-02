from __future__ import annotations

from typing import Optional
from typing import Union

import jwt
from fastapi import Cookie
from fastapi import Depends
from fastapi import status
from sqlalchemy.orm import Session

from src.constants import UserType
from src.core.config import CONFIG
from src.core.db import get_session
from src.core.exceptions import CustomHTTPException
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
    sess: Session = Depends(get_session),
    # secondary_token: Optional[str] = Cookie(alias="secondaryToken", default=None),
    web_token: Optional[str] = Cookie(alias="webToken", default=None),
    # authorization: Optional[str] = Header(None),
) -> Union[Shipper, Driver, Transporter, BusinessDeveloper]:
    # if not authorization:
    #     raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing access token")
    print("check web token", web_token)
    if not web_token:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing access token")
    # parts = authorization.split(" ")
    # if len(parts) == 2 and parts[0].lower() == "bearer":
    #     access_token = parts[1]
    # else:
    #     raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    try:
        payload = jwt.decode(web_token, CONFIG.TOKEN_SECRET, algorithms=["HS256"])
        id = payload.get("sub")
        user_type = UserType(payload.get("user_type")) if payload.get("user_type") else payload.get("user_type")
        email = payload.get("email")
        if id is None:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")
        auth_user = get_user_by_type(user_type, email, sess)
        if auth_user is None or str(auth_user.id) != id:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Unauthorized user")
    except jwt.ExpiredSignatureError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token expired")
    except jwt.InvalidTokenError:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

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
