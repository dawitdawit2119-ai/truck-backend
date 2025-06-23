from __future__ import annotations

import random
from datetime import datetime
from datetime import timedelta
from typing import Optional
from typing import Union

import bcrypt
import jwt
from fastapi import APIRouter
from fastapi import Depends
from fastapi import Request
from fastapi import status
from pydantic import EmailStr
from sqlalchemy.orm import Session

from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.config import CONFIG
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.email_utils import send_email
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_user
from src.middlewares.auth_user import get_user_by_type
from src.model.driver import Driver
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.business_developer import BusinessDeveloper
from src.model.verification_code import VerificationCode
from src.routers.responses import CustomORJSONResponse
from src.schemas.auth import ChangePassReq
from src.schemas.auth import ForgetPassReq
from src.schemas.auth import LoginCodeReq
from src.schemas.auth import LoginReq
from src.schemas.auth import LoginRespMobile
from src.schemas.auth import LoginRespWeb
from src.schemas.auth import VerificationCodeReq

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


def hash_password(pswd: str) -> str:
    return bcrypt.hashpw((pswd + CONFIG.PEPPER).encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def send_verification_code_email(email_to: str, code: int) -> None:
    message = f"This is your code to login that is expiring in 15 minutes: {code}"
    send_email(email_to, "Thank you for requesting login code. ", message)


@router.post("/sendVerificationCode")
def send_verification_code_to_user(
    verification_code_req: VerificationCodeReq, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    user = get_user_by_type(verification_code_req.user_type, verification_code_req.email, sess)

    match verification_code_req.code_type:
        case VerificationCodeType.Register:
            if user:
                raise CustomHTTPException(status_code=status.HTTP_409_CONFLICT, msg="User exists already")
        case VerificationCodeType.Login:
            if not user:
                raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")
        case VerificationCodeType.ForgetPassword:
            if not user:
                raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    # Step 3: Generate a 6-digit verification code
    random_code = random.randint(100000, 999999)

    # Step 4: Store the verification code in the database (or cache)
    verification_code = VerificationCode(
        code=random_code,
        email=verification_code_req.email,
        user_type=verification_code_req.user_type,
        code_type=verification_code_req.code_type,
        expires_at=now_utc()
        + timedelta(
            minutes=15,
        ),
        created_by=1,
        updated_by=1,
    )

    sess.add(verification_code)
    sess.flush()

    try:
        send_verification_code_email(verification_code_req.email, random_code)
    except Exception:
        raise CustomHTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, msg="Email service down")

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Verification code sent")


def verify_password(raw_pswd: str, hashed_pswd: str) -> bool:
    return bcrypt.checkpw((raw_pswd + CONFIG.PEPPER).encode("utf-8"), hashed_pswd.encode("utf-8"))


def create_access_token(data: dict[str, str | datetime], expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = now_utc() + expires_delta
    else:
        expire = now_utc() + timedelta(minutes=15)  # Default expiration
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, CONFIG.TOKEN_SECRET, algorithm="HS256")
    return encoded_jwt


def response_with_login(
    user: Union[Shipper, Driver, Transporter, BusinessDeveloper], req: Request, user_type: UserType
) -> CustomORJSONResponse:
    user_agent = req.headers.get("User-Agent", "").lower()

    if "mobile" in user_agent:
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "user_type": user_type.value,
                "email": user.company_email if isinstance(user, Transporter) else user.email,
            },
            expires_delta=timedelta(days=30),
        )

        return CustomORJSONResponse(
            model=LoginRespMobile(id=user.id, user_type=user_type, access_token=access_token),
            code=status.HTTP_200_OK,
            msg="Login Successful",
        )

    else:
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "user_type": user_type.value,
                "email": user.company_email if isinstance(user, Transporter) else user.email,
            },
            expires_delta=timedelta(days=7),
        )

        response = CustomORJSONResponse(
            model=LoginRespWeb(id=user.id, user_type=user_type),
            code=status.HTTP_200_OK,
            msg="Login Successful",
        )

        response.set_cookie(
            key="webToken",
            value=access_token,
            httponly=True,
            max_age=7 * 24 * 60 * 60,
            expires=7 * 24 * 60 * 60,
            secure=not CONFIG.INSECURE_COOKIE_INSECURE,
            samesite="strict",
            domain=CONFIG.COOKIE_DOMAIN,
            path="/",
        )

        return response


@router.post("/login")
def login(login_req: LoginReq, req: Request, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    user = get_user_by_type(login_req.user_type, login_req.email, sess)
    if not user:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if not verify_password(login_req.password, user.account_password):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid login credentials")

    return response_with_login(user, req, login_req.user_type)


def validate_code(
    email: EmailStr,
    user_type: UserType,
    code: int,
    sess: Session,
    code_type: Optional[VerificationCodeType] = None,
) -> Union[Shipper, Driver, Transporter, BusinessDeveloper]:
    user = get_user_by_type(user_type, email, sess)

    if not user:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if code and code_type:
        login_code = (
            sess.query(VerificationCode)
            .filter(
                VerificationCode.email == email,
                VerificationCode.code == code,
                VerificationCode.code_type == code_type,
            )
            .first()
        )

        if not login_code:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid verification code")

        if login_code.expires_at < now_utc():
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Expired verification code")

        login_code.expires_at = now_utc()

    return user


@router.post("/loginWithCode")
def login_with_code(
    login_req: LoginCodeReq, req: Request, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    user = validate_code(
        login_req.email, login_req.user_type, login_req.code, sess, code_type=VerificationCodeType.Login
    )

    sess.flush()

    return response_with_login(user, req, login_req.user_type)


@router.put("/changePassword")
def change_password(change_pass_req: ChangePassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    user = get_user_by_type(change_pass_req.user_type, change_pass_req.email, sess)

    if not user:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if not verify_password(change_pass_req.password, user.account_password):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid credentials")

    user.account_password = hash_password(change_pass_req.new_pass)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Password changed successfully")


@router.post("/logout")
def logout(
    sess: Session = Depends(get_session),
    auth_user: Union[Shipper, Driver, Transporter, BusinessDeveloper] = Depends(auth_user),
) -> CustomORJSONResponse:
    response = CustomORJSONResponse(code=status.HTTP_200_OK, msg="Logout success")
    response.set_cookie(
        key="webToken",
        value="",
        expires=None,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite="strict",
        domain=CONFIG.COOKIE_DOMAIN,  # need to be updated for production
        path="/",
    )

    sess.flush()

    return response


@router.post("/forgetPassword")
def forget_password(forget_password_req: ForgetPassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    shipper = validate_code(
        forget_password_req.email,
        forget_password_req.user_type,
        forget_password_req.code,
        sess,
        code_type=VerificationCodeType.ForgetPassword,
    )
    shipper.account_password = hash_password(forget_password_req.new_pass)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="New password saved")
