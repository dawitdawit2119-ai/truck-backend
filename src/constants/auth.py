from __future__ import annotations

from enum import IntEnum


class VerificationCodeType(IntEnum):
    """IntEnum representing verification code statuses.
    1 - Register
    2 - Login
    3 - ForgetPassword
    """

    Register = 1
    Login = 2
    ForgetPassword = 3
