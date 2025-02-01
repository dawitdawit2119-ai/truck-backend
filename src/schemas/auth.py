from typing import Optional
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field

from src.constants import UserType
from src.constants import VerificationCodeType
from src.schemas.common import CommonBaseModel


class LoginReq(CommonBaseModel):
    email: EmailStr
    password: str


class LoginCodeReq(CommonBaseModel):
    email: EmailStr
    code: int


class ForgetPassReq(LoginCodeReq):
    new_pass: str


class ChangePassReq(LoginReq):
    new_pass: str


class VerificationCodeReq(CommonBaseModel):
    email: EmailStr
    code_type: VerificationCodeType = Field(
        description="The type of verification code. Options: 1-Register, 2-Login, 3-ForgetPassword."
    )


class VerifyAccountReq(CommonBaseModel):
    email: EmailStr
    token: UUID


class LoginUserResp(CommonBaseModel):
    id: int
    user_type: Optional[UserType]


class LoginResp(CommonBaseModel):
    user: LoginUserResp
