from __future__ import annotations

# from typing import Optional
from typing import Union
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field

from src.constants import UserType
from src.constants import VerificationCodeType
from src.schemas.common import CommonBaseModel


class LoginReq(CommonBaseModel):
    email: EmailStr
    password: str
    user_type: UserType


class LoginCodeReq(CommonBaseModel):
    email: EmailStr
    code: int
    user_type: UserType


class ForgetPassReq(LoginCodeReq):
    new_pass: str


class ChangePassReq(LoginReq):
    new_pass: str


class VerificationCodeReq(CommonBaseModel):
    email: EmailStr
    code_type: VerificationCodeType = Field(
        description="The type of verification code. Options: 1-Register, 2-Login, 3-ForgetPassword."
    )
    user_type: UserType


class VerifyAccountReq(CommonBaseModel):
    email: EmailStr
    token: UUID


class LoginRespWeb(CommonBaseModel):
    id: Union[UUID, int]
    user_type: UserType


class LoginRespMobile(LoginRespWeb):
    access_token: str
