from typing import Optional

import jwt
from fastapi import Cookie
from fastapi import Depends
from fastapi import Header
from fastapi import HTTPException
from fastapi import status
from sqlalchemy.orm import Session

from src.core.config import CONFIG
from src.core.db import get_session
from src.model.shipper import Shipper


def auth_user(
    sess: Session = Depends(get_session),
    access_token: Optional[str] = Cookie(alias="accessToken", default=None),
    authorization: Optional[str] = Header(None),
) -> Shipper:
    if not access_token:
        if authorization:
            parts = authorization.split(" ")
            if len(parts) == 2 and parts[0].lower() == "bearer":
                access_token = parts[1]
            else:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        else:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing AccessToken")

    try:
        payload = jwt.decode(access_token, CONFIG.TOKEN_SECRET, algorithms=["HS256"])
        id = payload.get("sub")
        if id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        auth_user = sess.query(Shipper).filter(Shipper.id == id).first()
        if auth_user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized user")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    if auth_user.logged_out:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login expired, please login again")

    return auth_user
