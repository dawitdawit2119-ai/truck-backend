from __future__ import annotations

from typing import Union
from uuid import UUID

from pydantic import EmailStr
from pydantic import Field
from pydantic import field_validator

from src.constants import UserType
from src.constants import VerificationCodeType
from src.schemas.common import CommonBaseModel
from src.schemas.common import validate_password


class LoginReq(CommonBaseModel):
    email: EmailStr
    password: str
    user_type: UserType


class LoginCodeReq(CommonBaseModel):
    email: EmailStr
    code: int
    user_type: UserType


class ForgetPassReq(LoginCodeReq):
    new_pass: str = Field(
        description="Password must be at least 8 characters long, "
        "contain at least one number, one letter, and "
        "one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
    )

    @field_validator("new_pass")
    @classmethod
    def password_validation(cls, value: str) -> str:
        return validate_password(value)


class ChangePassReq(LoginReq):
    new_pass: str = Field(
        description="Password must be at least 8 characters long, "
        "contain at least one number, one letter, and "
        "one special character (~, !, @, #, $, %, ^, &, *, _, +, -, =)"
    )

    @field_validator("new_pass")
    @classmethod
    def password_validation(cls, value: str) -> str:
        return validate_password(value)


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
    # access_token: str


class LoginRespMobile(LoginRespWeb):
    secondary_token: str
    device_id: str


class RefreshReq(CommonBaseModel):
    # secondary_token: Optional[str] = None
    id: Union[UUID, int]
    user_type: UserType
    # device_id: Optional[str] = None


class LogoutReq(CommonBaseModel):
    # secondary_token: Optional[str] = None
    id: Union[UUID, int]
    user_type: UserType
    # device_id: Optional[str] = None

class GoogleSsoReq(CommonBaseModel):
    id_token: str