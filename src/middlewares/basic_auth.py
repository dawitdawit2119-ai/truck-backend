from __future__ import annotations

import secrets
from typing import Callable

from fastapi import Depends
from fastapi import HTTPException
from fastapi.security import HTTPBasic
from fastapi.security import HTTPBasicCredentials

security = HTTPBasic()


def basic_auth(username: str, password: str) -> Callable[[HTTPBasicCredentials], str]:
    def f(credentials: HTTPBasicCredentials = Depends(security)) -> str:
        correct_username = secrets.compare_digest(
            credentials.username.encode("utf-8"),
            username.encode("utf-8"),
        )
        correct_password = secrets.compare_digest(
            credentials.password.encode("utf-8"),
            password.encode("utf-8"),
        )
        if not (correct_username and correct_password):
            raise HTTPException(
                status_code=401,
                detail="Incorrect user or password",
                headers={"WWW-Authenticate": "Basic realm=docs"},
            )
        return credentials.username

    return f
