import json
from src.clients.common import CommonHTTPClient
from src.core.config import CONFIG
from src.core.config import Env
from typing import Any
import requests
import uuid
import time
from Crypto.PublicKey import RSA
from Crypto.Hash import SHA256
from Crypto.Signature import pss
from base64 import b64decode, b64encode


def sign_req(request: dict[str, str]):
    exclude_fields = ["sign", "sign_type", "header", "refund_info", "openType", "raw_request"]
    join = []
    for key in request:
        if key in exclude_fields:
            continue
        if key == "biz_content":
            biz_content = request["biz_content"]
            for k in biz_content:
                join.append(k + "=" + biz_content[k])
        else:
            join.append(key + "=" + request[key])
    join.sort()
    separator = "&"
    input_string = str(separator.join(join))
    return sign_with_rsa(input_string, CONFIG.TELEBIRR_PRIV_KEY, "SHA256withRSA")


def sign_with_rsa(data: str, key: str, sign_type: str = "SHA256withRSA") -> str:
    if sign_type == "SHA256withRSA":
        key_bytes = b64decode(key.encode("utf-8"))
        key = RSA.importKey(key_bytes)
        digest = SHA256.new()
        digest.update(data.encode("utf-8"))
        signer = pss.new(key)
        signature = signer.sign(digest)
        return b64encode(signature).decode("utf-8")
    else:
        return "Only allowed to the type SHA256withRSA hash"


def create_merchant_order_id() -> str:
    return str(int(time.time()))


def create_timestamp() -> str:
    return str(int(time.time()))


def create_nonce_str() -> str:
    return str(uuid.uuid1())


class TelebirrClient(CommonHTTPClient):
    def __init__(self):
        assert CONFIG.ENV is not Env.LOCAL_TEST, f"Unmocked {self.__class__} client in test"
        super().__init__()
        self.fabric_app_id = CONFIG.TELEBIRR_FABRIC_APP_ID
        self.app_secret = CONFIG.TELEBIRR_APP_SECRET
        self.merchant_app_id = CONFIG.MERCHANT_APP_ID
        self.base_url = CONFIG.TELEBIRR_API_URL

    def apply_fabric_token(self) -> Any:
        headers = {"Content-Type": "application/json", "X-APP-Key": self.fabric_app_id}
        payload = {"appSecret": self.app_secret}
        data = json.dumps(payload)
        fabric_token_res = self._client.post(url=self.base_url + "/payment/v1/token", headers=headers, data=data)
        # fabric_token_res = requests.post(
        #     url=self.base_url + "/payment/v1/token", headers=headers, data=data, verify=False
        # )
        return fabric_token_res.json()["token"]

    def auth_token(self, app_token: str):
        fabric_token = self.apply_fabric_token()
        return self.request_auth_token(fabric_token, app_token)

    def request_auth_token(self, fabric_token: str, app_token: str):
        headers = {"Content-Type": "application/json", "X-APP-Key": self.fabric_app_id, "Authorization": fabric_token}

        request_object = self.create_request_object(app_token)

        response = self._client.post(
            url=self.base_url + "/payment/v1/auth/authToken",
            headers=headers,
            json=request_object,
        )
        return response.json()

    def create_request_object(self, app_token: str):
        """
        Creates the request object required for the Auth Token request.
        """
        req = {
            "timestamp": create_timestamp(),
            "nonce_str": create_nonce_str(),
            "method": "payment.authtoken",
            "version": "1.0",
        }

        biz = {
            "access_token": app_token,
            "trade_type": "InApp",
            "appid": self.merchant_app_id,
            "resource_type": "OpenId",
        }

        req["biz_content"] = biz
        req["sign"] = sign_req(req)
        req["sign_type"] = "SHA256WithRSA"

        return req
