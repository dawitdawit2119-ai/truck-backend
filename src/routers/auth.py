import random
from datetime import datetime
from datetime import timedelta
from typing import Optional

import bcrypt
import jwt
from fastapi import APIRouter
from fastapi import Depends
from fastapi import Request
from fastapi import Response
from fastapi import status
from pydantic import EmailStr
from sqlalchemy.orm import Session

from src.constants import VerificationCodeType
from src.core.config import CONFIG
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.email import send_email
from src.core.exceptions import CustomHTTPException
from src.middlewares.auth_user import auth_user
from src.model.shipper import Shipper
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
def send_verification_code_to_shipper(
    verification_code_req: VerificationCodeReq, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    if verification_code_req.code_type == VerificationCodeType.Login:
        shipper = sess.query(Shipper).filter(Shipper.email == verification_code_req.email).first()

        if not shipper:
            raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    elif verification_code_req.code_type == VerificationCodeType.Register:
        shipper = sess.query(Shipper).filter(Shipper.email == verification_code_req.email).first()
        if shipper:
            raise CustomHTTPException(status_code=status.HTTP_400_BAD_REQUEST, msg="Email already registered")

    elif verification_code_req.code_type == VerificationCodeType.ForgetPassword:
        shipper = sess.query(Shipper).filter(Shipper.email == verification_code_req.email).first()

        if not shipper:
            raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")
    # Step 3: Generate a 6-digit verification code
    random_code = random.randint(100000, 999999)

    # Step 4: Store the verification code in the database (or cache)
    verification_code = VerificationCode(
        code=random_code,
        email=verification_code_req.email,
        code_type=verification_code_req.code_type.value,
        expires_at=now_utc()
        + timedelta(
            minutes=15,
        ),
        created_by=1,
        updated_by=1,
    )

    sess.add(verification_code)
    sess.commit()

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


def response_with_login(shipper: Shipper, req: Request, access_token: str) -> CustomORJSONResponse:
    user_agent = req.headers.get("User-Agent", "").lower()

    if "mobile" in user_agent:
        return CustomORJSONResponse(
            model=LoginRespMobile(id=shipper.id, access_token=access_token),
            code=status.HTTP_200_OK,
            msg="Login Successful",
        )

    else:
        response = CustomORJSONResponse(
            model=LoginRespWeb(id=shipper.id), code=status.HTTP_200_OK, msg="Login Successful"
        )
        response.set_cookie(
            key="accessToken",
            value=access_token,
            httponly=True,
            max_age=1 * 24 * 60 * 60,
            expires=1 * 24 * 60 * 60,
            secure=not CONFIG.INSECURE_COOKIE_INSECURE,
            samesite="strict",
            domain=CONFIG.COOKIE_DOMAIN,  # need to be updated for production
            path="/",
        )

        return response


@router.post("/login")
def login(login_req: LoginReq, req: Request, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    shipper = sess.query(Shipper).filter(Shipper.email == login_req.email).first()

    if not shipper:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if not verify_password(login_req.password, shipper.account_password):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid login credentials")

    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))
    shipper.logged_out = False

    return response_with_login(shipper, req, access_token)


def validate_code(
    email: EmailStr,
    sess: Session,
    verification_code: Optional[int] = None,
    code_type: Optional[VerificationCodeType] = None,
) -> Shipper:
    shipper = sess.query(Shipper).filter(Shipper.email == email).first()

    if not shipper:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if verification_code and code_type:
        login_code = (
            sess.query(VerificationCode)
            .filter(
                VerificationCode.email == email,
                VerificationCode.code == verification_code,
                VerificationCode.code_type == code_type.value,
            )
            .first()
        )

        if not login_code:
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid verification code")

        if login_code.expires_at < now_utc():
            raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Expired verification code")

        login_code.expires_at = now_utc()

    return shipper


@router.post("/loginWithCode")
def login_with_code(
    login_req: LoginCodeReq, req: Request, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    shipper = validate_code(login_req.email, sess, login_req.code, code_type=VerificationCodeType.Login)

    sess.flush()

    access_token = create_access_token(data={"sub": str(shipper.id)}, expires_delta=timedelta(days=1))
    shipper.logged_out = False

    return response_with_login(shipper, req, access_token)


@router.put("/changePassword")
def change_password(change_pass_req: ChangePassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    shipper = sess.query(Shipper).filter(Shipper.email == change_pass_req.email).first()

    if not shipper:
        raise CustomHTTPException(status_code=status.HTTP_404_NOT_FOUND, msg="Account not found")

    if not verify_password(change_pass_req.password, shipper.account_password):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid credentials")

    shipper.account_password = hash_password(change_pass_req.new_pass)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="Password changed successfully")


@router.post("/logout")
def logout(
    resp: Response, sess: Session = Depends(get_session), auth_user: Shipper = Depends(auth_user)
) -> CustomORJSONResponse:
    response = CustomORJSONResponse(code=status.HTTP_200_OK, msg="Logout success")
    response.set_cookie(
        key="accessToken",
        value="",
        expires=None,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite="strict",
        domain=CONFIG.COOKIE_DOMAIN,  # need to be updated for production
        path="/",
    )
    auth_user.logged_out = True
    sess.commit()

    return response


@router.post("/forgetPassword")
def forget_password(forget_password_req: ForgetPassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    shipper = validate_code(
        forget_password_req.email, sess, forget_password_req.code, code_type=VerificationCodeType.ForgetPassword
    )
    shipper.account_password = hash_password(forget_password_req.new_pass)
    sess.flush()

    return CustomORJSONResponse(code=status.HTTP_200_OK, msg="New password saved")
