from __future__ import annotations

import base64
import hashlib
import hmac
import random
import secrets
from datetime import datetime
from datetime import timedelta
from typing import Literal
from typing import Optional
from typing import Union
from uuid import uuid4

import bcrypt
import jwt
from fastapi import APIRouter
from fastapi import Cookie
from fastapi import Depends
from fastapi import Request
from fastapi import status
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import EmailStr
from sqlalchemy.orm import Session

from src.clients import dynamodb
from src.constants import UserType
from src.constants import VerificationCodeType
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.db import get_session
from src.core.dt import now_utc
from src.core.email_utils import send_email
from src.core.exceptions import CustomHTTPException
from src.core.security import hash_token
from src.middlewares.auth_user import get_user_by_type
from src.model.business_developer import BusinessDeveloper
from src.model.driver import Driver
from src.model.shipper import Shipper
from src.model.transporter import Transporter
from src.model.verification_code import VerificationCode
from src.routers.responses import CustomORJSONResponse
from src.schemas.auth import ChangePassReq
from src.schemas.auth import ForgetPassReq
from src.schemas.auth import GoogleSsoReq
from src.schemas.auth import LoginCodeReq
from src.schemas.auth import LoginReq
from src.schemas.auth import LoginRespWeb
from src.schemas.auth import LogoutReq
from src.schemas.auth import RefreshReq
from src.schemas.auth import VerificationCodeReq
from src.services.rate_limit import enforce_and_count_auth_rate
from src.model.customer_support import CustomerSupport
from typing import Any

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)

# SAMESITE: Literal["strict"] | None = None if CONFIG.ENV in (Env.DEV, Env.LOCAL_DEV) else "strict"
SAMESITE: Literal["strict"] = "strict"


def get_or_create_cs_user(sess: Session, email: str, token_data: dict[str, Any]) -> CustomerSupport:
    """Fetch or create CustomerSupport user and update last_login_at."""
    now = now_utc()

    user = (
        sess.query(CustomerSupport)
        .filter_by(email=email)
        .first()
    )

    if user is None:
        # First-time login → create new user
        user = CustomerSupport(
            first_name=token_data.get("given_name", ""),
            last_name=token_data.get("family_name", ""),
            email=email,
            created_at=now,
            updated_at=now,
            last_login_at=now,
            created_by=1,
            updated_by=1,
        )
        sess.add(user)
        logger.info(f"[Google SSO] Created new CustomerSupport user: {email}")

    else:
        # Existing user → update last login only
        user.last_login_at = now
        user.updated_at = now
        logger.info(f"[Google SSO] Updated last_login_at for: {email}")

    sess.flush()
    return user


def hash_password(pswd: str) -> str:
    return bcrypt.hashpw((pswd + CONFIG.PEPPER).encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def send_verification_code_email(email_to: str, code: int, code_type: VerificationCodeType) -> None:
    message = f"This is your code for {code_type.name} that is expiring in 15 minutes: {code}"
    send_email(email_to, "Thank you for requesting login code. ", message)


@router.post("/sendVerificationCode")
def send_verification_code_to_user(
    verification_code_req: VerificationCodeReq, sess: Session = Depends(get_session)
) -> CustomORJSONResponse:
    enforce_and_count_auth_rate(verification_code_req.email, verification_code_req.user_type)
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
        send_verification_code_email(verification_code_req.email, random_code, verification_code_req.code_type)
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


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(64)


def sign_token(token: str) -> str:
    signature = (
        base64.b64encode(
            hmac.new(
                CONFIG.TOKEN_SECRET.encode("utf-8"),
                msg=token.encode("utf-8"),
                digestmod=hashlib.sha256,
            ).digest()
        )
        .decode()
        .rstrip("=")
    )
    return f"s:{token}.{signature}"


def verify_signed_token(signed_token: str) -> str:
    if not signed_token.startswith("s:"):
        raise ValueError("Invalid token format")
    try:
        token, signature = signed_token[2:].rsplit(".", 1)
    except ValueError as exc:
        raise ValueError("Invalid token format") from exc
    expected_signature = (
        base64.b64encode(
            hmac.new(
                CONFIG.TOKEN_SECRET.encode("utf-8"),
                msg=token.encode("utf-8"),
                digestmod=hashlib.sha256,
            ).digest()
        )
        .decode()
        .rstrip("=")
    )
    if not hmac.compare_digest(signature, expected_signature):
        raise ValueError("Invalid token signature")
    return token


def response_with_login(
    user: Union[Shipper, Driver, Transporter, BusinessDeveloper], req: Request, user_type: UserType
) -> CustomORJSONResponse:
    user_agent = req.headers.get("User-Agent", "")

    access_jti = str(uuid4())
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "user_type": user_type.value,
            "email": user.company_email if isinstance(user, Transporter) else user.email,
            "jti": access_jti,
        },
        expires_delta=timedelta(minutes=15),
    )
    device_id = req.cookies.get("deviceId")
    if not device_id:
        device_id = str(uuid4())
    partition_key = f"{user_type.value}#{user.id}"

    raw_refresh = generate_refresh_token()
    refresh_token_id = str(uuid4())
    expire = now_utc() + timedelta(hours=25)
    token_hash = hash_token(raw_refresh)

    dynamodb.client().put_item(
        partition_key,
        device_id,
        {
            "refresh_token_id": refresh_token_id,
            "token_hash": token_hash,
            "access_jti_hash": hash_token(access_jti),
            "expires_at": int(expire.timestamp()),
            "created_at": int(now_utc().timestamp()),
            "ip_address": req.client.host if req.client else "",
            "user_agent": user_agent,
            "email": user.company_email if isinstance(user, Transporter) else user.email,
        },
    )

    # if "mobile" in user_agent.lower():
    #     return CustomORJSONResponse(
    #         model=LoginRespMobile(
    #             id=user.id,
    #             user_type=user_type,
    #             access_token=access_token,
    #             secondary_token=sign_token(raw_refresh),
    #             device_id=device_id,
    #         ),
    #         code=status.HTTP_200_OK,
    #         msg="Login Successful",
    #     )

    response = CustomORJSONResponse(
        model=LoginRespWeb(id=user.id, user_type=user_type),
        code=status.HTTP_200_OK,
        msg="Login Successful",
    )

    response.set_cookie(
        key="deviceId",
        value=device_id,
        httponly=True,
        max_age=365 * 24 * 60 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="webToken",
        value=access_token,
        httponly=True,
        max_age=15 * 60,
        expires=15 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="secondaryToken",
        value=sign_token(raw_refresh),
        httponly=True,
        max_age=25 * 60 * 60,
        expires=25 * 60 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    return response


@router.post("/login")
def login(login_req: LoginReq, req: Request, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    enforce_and_count_auth_rate(login_req.email, login_req.user_type)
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
    enforce_and_count_auth_rate(login_req.email, login_req.user_type)
    user = validate_code(
        login_req.email, login_req.user_type, login_req.code, sess, code_type=VerificationCodeType.Login
    )

    sess.flush()

    return response_with_login(user, req, login_req.user_type)


@router.post("/refresh")
def refresh_tokens(
    req: Request,
    refresh_req: RefreshReq,
    secondary_token: Optional[str] = Cookie(alias="secondaryToken", default=None),
    device_id: Optional[str] = Cookie(alias="deviceId", default=None),
) -> CustomORJSONResponse:
    # signed_token = secondary_token
    if not secondary_token:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Missing secondary token")
    try:
        token = verify_signed_token(secondary_token)
    except Exception:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    partition_key = f"{refresh_req.user_type.value}#{refresh_req.id}"

    if not device_id:
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, msg="No device associated, please login again"
        )

    item = dynamodb.client().get_item(partition_key, device_id)
    if not item:
        logger.error(
            "no item found",
            extra=dict(device_id=device_id, user_type=refresh_req.user_type.value, user_id=refresh_req.id),
        )
        raise CustomHTTPException(
            status_code=status.HTTP_404_NOT_FOUND, msg="No valid secondary token found, please login again"
        )

    stored_hash = item.get("token_hash", {}).get("S")

    if stored_hash != hash_token(token):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    expires_at = int(item.get("expires_at", {}).get("N", "0"))
    if expires_at < int(now_utc().timestamp()):
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Token expired")

    stored_ip = item.get("ip_address", {}).get("S")
    stored_ua = item.get("user_agent", {}).get("S")
    current_ip = req.client.host if req.client else ""
    current_ua = req.headers.get("User-Agent", "")
    if (stored_ip and stored_ip != current_ip) and (stored_ua and stored_ua != current_ua):
        logger.warning(
            "suspicious refresh attempt",
            extra=dict(stored_ip=stored_ip, access_ip=current_ip, stored_ua=stored_ua, access_ua=current_ua),
        )
        dynamodb.client().delete_item(partition_key, device_id)
        response = CustomORJSONResponse(code=status.HTTP_401_UNAUTHORIZED, msg="Please login again")
        response.set_cookie(
            key="webToken",
            value="",
            expires=0,
            max_age=0,
            httponly=True,
            secure=not CONFIG.INSECURE_COOKIE_INSECURE,
            samesite=SAMESITE,
            domain=CONFIG.COOKIE_DOMAIN,
            path="/",
        )
        response.set_cookie(
            key="secondaryToken",
            value="",
            expires=0,
            max_age=0,
            httponly=True,
            secure=not CONFIG.INSECURE_COOKIE_INSECURE,
            samesite=SAMESITE,
            domain=CONFIG.COOKIE_DOMAIN,
            path="/",
        )
        return response

    email = item.get("email", {}).get("S")
    if not email:
        raise CustomHTTPException(status_code=status.HTTP_401_UNAUTHORIZED, msg="Invalid token")

    # Enforce per-account auth rate limits for refresh as well
    enforce_and_count_auth_rate(email, refresh_req.user_type)

    new_token = generate_refresh_token()
    new_token_hash = hash_token(new_token)
    new_token_id = str(uuid4())
    access_jti = str(uuid4())
    if refresh_req.user_type.value == "customer support":
     expire = now_utc() + timedelta(hours=13)
     access_expires = 120
     web_token_exp = 120 * 60
     secondary_token_exp = 13 * 60 * 60
    else:
     expire = now_utc() + timedelta(hours=25)
     access_expires = 15
     web_token_exp = 15 * 60
     secondary_token_exp = 25 * 60 * 60

    dynamodb.client().update_item(
        partition_key,
        device_id,
        {
            "refresh_token_id": new_token_id,
            "token_hash": new_token_hash,
            "access_jti_hash": hash_token(access_jti),
            "expires_at": int(expire.timestamp()),
            "created_at": int(now_utc().timestamp()),
            "ip_address": current_ip,
            "user_agent": current_ua,
            "email": email,
        },
    )

    access_token = create_access_token(
        {
            "sub": str(refresh_req.id),
            "user_type": refresh_req.user_type.value,
            "email": email,
            "jti": access_jti,
        },
        expires_delta=timedelta(minutes=access_expires),
    )
    signed_token = sign_token(new_token)
    # if secondary_token:
    response = CustomORJSONResponse(
        model=LoginRespWeb(id=refresh_req.id, user_type=refresh_req.user_type),
        code=status.HTTP_200_OK,
        msg="Token refreshed",
    )

    response.set_cookie(
        key="webToken",
        value=access_token,
        httponly=True,
        max_age=web_token_exp,
        expires=web_token_exp,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="secondaryToken",
        value=signed_token,
        httponly=True,
        max_age=secondary_token_exp,
        expires=secondary_token_exp,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )
    return response

    # return CustomORJSONResponse(
    #     model=LoginRespMobile(
    #         id=refresh_req.id,
    #         user_type=refresh_req.user_type,
    #         access_token=access_token,
    #         secondary_token=signed_token,
    #         device_id=device_id,
    #     ),
    #     code=status.HTTP_200_OK,
    #     msg="Token refreshed",
    # )


@router.put("/changePassword")
def change_password(change_pass_req: ChangePassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    enforce_and_count_auth_rate(change_pass_req.email, change_pass_req.user_type)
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
    logout_req: LogoutReq,
    device_id: Optional[str] = Cookie(alias="deviceId", default=None),
    # secondary_token: Optional[str] = Cookie(alias="secondaryToken", default=None),
) -> CustomORJSONResponse:
    partition_key = f"{logout_req.user_type.value}#{logout_req.id}"
    try:
        dynamodb.client().delete_item(partition_key, device_id)  # type: ignore [arg-type]
    except Exception:
        pass
    response = CustomORJSONResponse(code=status.HTTP_200_OK, msg="Logout success")

    response.set_cookie(
        key="secondaryToken",
        value="",
        expires=0,
        max_age=0,
        httponly=True,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="webToken",
        value="",
        expires=0,
        max_age=0,
        httponly=True,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    return response


@router.post("/forgetPassword")
def forget_password(forget_password_req: ForgetPassReq, sess: Session = Depends(get_session)) -> CustomORJSONResponse:
    enforce_and_count_auth_rate(forget_password_req.email, forget_password_req.user_type)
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


@router.post("/googleSso")
def google_sso_login(
    login_req: GoogleSsoReq,
    req: Request,
    sess: Session = Depends(get_session),
) -> CustomORJSONResponse:

    # Step 1 — Verify Google ID Token
    try:
        token_data = id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
            login_req.id_token,
            google_requests.Request(),  # type: ignore[no-untyped-call]
            CONFIG.GOOGLE_CLIENT_ID,
        )

    except GoogleAuthError as e:
        logger.warning("Google token validation failed: %s", str(e))
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            msg="Invalid Google token",
        )

    except ValueError as e:
        logger.warning("Malformed Google ID token: %s", str(e))
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Malformed ID token",
        )

    except Exception as e:
        logger.error("Unexpected Google SSO error", exc_info=e)
        raise CustomHTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            msg="Google SSO processing failed",
        )

    # Step 2 — Require verified Google email
    if token_data.get("email_verified") is not True:
        raise CustomHTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            msg="Email not verified by Google",
        )

    email = token_data.get("email")
    if not email:
        logger.warning("Google token is missing email claim despite being verified.")
        raise CustomHTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            msg="Email not found in token",
        )
    domain = email.split("@")[1]
    if domain != "wetruck.ai":
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            msg="Unauthorized domain",
        )
    # Step 3 — Enforce Workspace domain using hd claim
    if token_data.get("hd") != "wetruck.ai":
        raise CustomHTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            msg="Unauthorized Workspace domain",
        )

    # Step 4 — Minimal structured logging
    logger.info(
        "✅ Google SSO verified",
        extra={
            "email": email,
            "google_sub": token_data.get("sub"),
            "issuer": token_data.get("iss"),
        },
    )

    # Step 5 — Lookup user in DB by email — create if not exists

    user = get_or_create_cs_user(sess, email, token_data)

    # Step 6 —  Generate access & refresh JWT tokens
    user_agent = req.headers.get("User-Agent", "")

    access_jti = str(uuid4())
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "user_type": UserType.CS.value,
            "email":email,
            "jti": access_jti,
        },
        expires_delta=timedelta(minutes=120),
    )
    device_id = req.cookies.get("deviceId")
    if not device_id:
        device_id = str(uuid4())
    partition_key = f"{UserType.CS.value}#{user.id}"

    raw_refresh = generate_refresh_token()
    refresh_token_id = str(uuid4())
    expire = now_utc() + timedelta(hours=13)
    token_hash = hash_token(raw_refresh)

    dynamodb.client().put_item(
        partition_key,
        device_id,
        {
            "refresh_token_id": refresh_token_id,
            "token_hash": token_hash,
            "access_jti_hash": hash_token(access_jti),
            "expires_at": int(expire.timestamp()),
            "created_at": int(now_utc().timestamp()),
            "ip_address": req.client.host if req.client else "",
            "user_agent": user_agent,
            "email": email,
        },
    )

    response = CustomORJSONResponse(
        model=LoginRespWeb(id=user.id, user_type=UserType.CS),
        code=status.HTTP_200_OK,
        msg="Login Successful",
    )

    response.set_cookie(
        key="deviceId",
        value=device_id,
        httponly=True,
        max_age=365 * 24 * 60 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="webToken",
        value=access_token,
        httponly=True,
        max_age=120 * 60,
        expires=120 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    response.set_cookie(
        key="secondaryToken",
        value=sign_token(raw_refresh),
        httponly=True,
        max_age=13 * 60 * 60,
        expires=13 * 60 * 60,
        secure=not CONFIG.INSECURE_COOKIE_INSECURE,
        samesite=SAMESITE,
        domain=CONFIG.COOKIE_DOMAIN,
        path="/",
    )

    return response

