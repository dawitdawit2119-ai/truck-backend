import json
import secrets
import string
import time
from base64 import b64decode
from base64 import b64encode
from typing import Any

import httpx
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from Crypto.Signature import pss

from src.clients.common import CommonHTTPClient
from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env

SIGN_TYPE = "SHA256WithRSA"


def sign_req(request: dict[str, str]) -> str:
    exclude_fields = ["sign", "sign_type", "header", "refund_info", "openType", "raw_request"]
    join = []
    for key in request:
        if key in exclude_fields:
            continue
        if key == "biz_content":
            biz_content = request["biz_content"]
            for k in biz_content:
                join.append(k + "=" + biz_content[k])  # type: ignore[index]
        else:
            join.append(key + "=" + request[key])
    join.sort()
    separator = "&"
    input_string = str(separator.join(join))
    return sign_with_rsa(input_string, CONFIG.TELEBIRR_PRIV_KEY, SIGN_TYPE)


def sign_with_rsa(data: str, key: str, sign_type: str = SIGN_TYPE) -> str:
    if sign_type == SIGN_TYPE:
        key_bytes = b64decode(key.encode("utf-8"))
        digest = SHA256.new()
        digest.update(data.encode("utf-8"))
        signer = pss.new(RSA.importKey(key_bytes))
        signature = signer.sign(digest)
        return b64encode(signature).decode("utf-8")
    else:
        return "Only allowed to the type SHA256withRSA hash"


# def create_merchant_order_id() -> str:
#     utc_now = datetime.now(timezone.utc)
#     utc_timestamp = utc_now.timestamp()
#     return str(int(utc_timestamp))


# def create_timestamp() -> str:
#     utc_now = datetime.now(timezone.utc)
#     utc_timestamp = utc_now.timestamp()
#     return str(int(utc_timestamp))


def create_nonce_str() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(32))


def create_merchant_order_id() -> str:
    return str(int(time.time()))


def create_timestamp() -> str:
    return str(int(time.time()))


class TelebirrClient(CommonHTTPClient):
    def __init__(self) -> None:
        assert CONFIG.ENV is not Env.LOCAL_TEST, f"Unmocked {self.__class__} client in test"
        super().__init__(transport=httpx.HTTPTransport(verify=False))
        self.fabric_app_id = CONFIG.TELEBIRR_FABRIC_APP_ID
        self.app_secret = CONFIG.TELEBIRR_APP_SECRET
        self.merchant_app_id = CONFIG.TELEBIRR_MERCHANT_APP_ID
        self.merchant_code = CONFIG.TELEBIRR_SHORT_CODE
        self.base_url = CONFIG.TELEBIRR_API_URL
        # Parameterized notify URL with sensible default to cookie domain
        self.notify_path = (
            CONFIG.TELEBIRR_NOTIFY_URL
            if CONFIG.TELEBIRR_NOTIFY_URL
            else f"https://{CONFIG.COOKIE_DOMAIN}/external/telebirr/callback"
        )
        # self.notify_path = "http://100.26.110.39:8000/external/telebirr/callback"

        self.web_url = CONFIG.TELEBIRR_WEB_URL

    def apply_fabric_token(self) -> str:
        headers = {"Content-Type": "application/json", "X-APP-Key": self.fabric_app_id}
        payload = {"appSecret": self.app_secret}
        data = json.dumps(payload)
        try:
            resp = self._client.post(
                url=self.base_url + "/payment/v1/token",
                headers=headers,
                data=data,  # type: ignore[arg-type]
                timeout=10.0,
            )
        except Exception:
            logger.exception("Telebirr fabric token HTTP request failed")
            raise

        if resp.status_code != 200:
            try:
                body = resp.text
            except Exception:
                body = "<unreadable>"
            logger.error(
                "Telebirr fabric token non-200 response",
                extra={"status_code": resp.status_code, "body": body},
            )
            raise RuntimeError(f"Telebirr token request failed with status {resp.status_code}")

        try:
            payload_json = resp.json()
        except Exception:
            logger.exception("Telebirr fabric token response is not valid JSON")
            raise RuntimeError("Telebirr token response parsing error")

        token = payload_json.get("token") if isinstance(payload_json, dict) else None
        if not token:
            logger.error("Telebirr fabric token missing in response", extra={"response": payload_json})
            raise RuntimeError("Telebirr token missing in response")

        return str(token)

    ################################################################################################
    # def auth_token(self, app_token: str):
    #     fabric_token = self.apply_fabric_token()
    #     return self.request_auth_token(fabric_token, app_token)

    # def request_auth_token(self, fabric_token: str, app_token: str):
    #     headers = {"Content-Type": "application/json", "X-APP-Key": self.fabric_app_id, "Authorization": fabric_token}

    #     request_object = self.create_request_object(app_token)

    #     response = self._client.post(
    #         url=self.base_url + "/payment/v1/auth/authToken",
    #         headers=headers,
    #         json=request_object,
    #     )
    #     return response.json()
    ################################################################################################

    def create_order(self, title: str, amount: str) -> str:
        fabric_token = self.apply_fabric_token()
        create_order_result = self.request_create_order(
            fabric_token,
            title=title,
            amount=amount,
        )

        prepay_id = create_order_result["biz_content"]["prepay_id"]
        raw_request = self.create_raw_request(prepay_id)

        return raw_request

    def request_create_order(self, fabric_token: str, title: str, amount: str) -> Any:
        headers = {"Content-Type": "application/json", "X-APP-Key": self.fabric_app_id, "Authorization": fabric_token}
        payload = self.create_request_object(title, amount)

        server_output = self._client.post(
            url=self.base_url + "/payment/v1/merchant/preOrder",
            headers=headers,
            data=payload,  # type: ignore[arg-type]
        )

        return server_output.json()

    def create_request_object(
        self,
        # app_token: str,
        title: str,
        amount: str,
    ) -> str:
        """
        Creates the request object required for the Auth Token request.
        """
        req: dict[str, Any] = {
            "timestamp": create_timestamp(),
            "nonce_str": create_nonce_str(),
            "method": "payment.preorder",
            "version": "1.0",
        }

        biz = {
            "notify_url": self.notify_path,
            "business_type": "TransferToOtherOrg",
            "trade_type": "WebCheckout",
            "appid": self.merchant_app_id,
            "merch_code": self.merchant_code,
            # "resource_type": "OpenId",
            "merch_order_id": create_merchant_order_id(),
            "title": title,
            "total_amount": amount,
            "trans_currency": "ETB",
            "timeout_express": "120m",
            "payee_identifier": self.merchant_code,  # what is it?
            "payee_identifier_type": "04",  # what is it?
            "payee_type": "5000",  # what is it?
        }

        req["biz_content"] = biz
        req["sign_type"] = SIGN_TYPE
        req["sign"] = sign_req(req)

        return json.dumps(req)

    def create_raw_request(self, prepay_id: str) -> str:
        maps = {
            "appid": self.merchant_app_id,
            "merch_code": self.merchant_code,
            "nonce_str": create_nonce_str(),
            "prepay_id": prepay_id,
            "timestamp": create_timestamp(),
            "sign_type": SIGN_TYPE,
        }
        raw_request = ""
        for key in maps:
            value = maps[key]
            raw_request = raw_request + key + "=" + value + "&"

        raw_request = raw_request + "sign=" + sign_req(maps)
        raw_request = raw_request + "&version=1.0&trade_type=WebCheckout&use_notice_key=false&language=en"

        return self.web_url + raw_request
