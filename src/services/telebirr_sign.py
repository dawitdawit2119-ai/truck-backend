from __future__ import annotations

from base64 import b64decode
from typing import Any
from typing import Dict

from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from Crypto.Signature import pss

SIGN_TYPE = "SHA256WithRSA"
EXCLUDE_FIELDS = {"sign", "sign_type", "header", "refund_info", "openType", "raw_request"}


def import_key_auto(public_key_text: str) -> RSA.RsaKey:
    try:
        return RSA.import_key(public_key_text)  # PEM
    except Exception:
        return RSA.import_key(b64decode(public_key_text.encode("utf-8")))  # base64 DER


def build_canonical_string(request: Dict[str, Any]) -> str:
    pairs: list[str] = []
    for key, val in request.items():
        if key in EXCLUDE_FIELDS:
            continue
        if key == "biz_content" and isinstance(val, dict):
            for k, v in val.items():
                pairs.append(f"{k}={v}")
        else:
            pairs.append(f"{key}={val}")
    pairs.sort()
    return "&".join(pairs)


def verify_signature_for_request(request: Dict[str, Any], public_key_text: str) -> bool:
    if request.get("sign_type") != SIGN_TYPE:
        return False
    signature_b64 = request.get("sign")
    if not signature_b64:
        return False
    canonical = build_canonical_string(request)
    h = SHA256.new(canonical.encode("utf-8"))
    pub = import_key_auto(public_key_text)
    verifier = pss.new(pub)
    try:
        verifier.verify(h, b64decode(signature_b64.encode("utf-8")))
        return True
    except Exception:
        return False
