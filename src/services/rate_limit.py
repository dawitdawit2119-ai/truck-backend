from __future__ import annotations

from typing import Optional

from fastapi import status

from src.clients import dynamodb
from src.constants import UserType
from src.core.config import CONFIG
from src.core.dt import now_utc
from src.core.exceptions import CustomHTTPException

# Configuration
RATE_LIMIT_MAX = 25  # max requests per window
WINDOW_SECONDS = 5 * 60  # 5 minutes
BLOCK_DURATION_SECONDS = 30 * 60  # 30 minutes
BLOCK_DURATION_MINUTES = 30
PUBLIC_RATE_LIMIT = 1  # max requests per window for public shipment status
PUBLIC_WINDOW_SECONDS = 60  # 1 minute window
PUBLIC_BLOCK_THRESHOLD = 5  # block after 5 attempts within the window


def _table_name() -> str:
    return CONFIG.AUTH_BLOCKLIST_TABLE


def _account_key(user_type: UserType, email: str) -> str:
    return f"{user_type.value}#{email.lower()}"


def _ip_key(ip_address: str) -> str:

    return f"ip#{ip_address.strip().lower()}"


def _block_identifier(identifier: str, minutes: Optional[int] = None) -> None:
    ttl_minutes = minutes if minutes is not None else BLOCK_DURATION_MINUTES
    blocked_until = int(now_utc().timestamp()) + ttl_minutes * 60
    table = _table_name()
    if not table:
        return
    dynamodb.client().put_item_raw(
        table,
        dict(
            account=identifier,
            blocked_until=blocked_until,
            updated_at=int(now_utc().timestamp()),
        ),
    )


def _is_identifier_blocked(identifier: str) -> bool:
    table = _table_name()
    if not table:
        return False
    item = dynamodb.client().get_item_raw(table, dict(account=identifier))
    if not item:
        return False
    blocked_until = int(item.get("blocked_until", {}).get("N", "0"))
    return blocked_until > int(now_utc().timestamp())


def _persist_rate_state(table: str, identifier: str, payload: dict[str, int], *, item_exists: bool) -> None:
    if item_exists:
        dynamodb.client().update_item_raw(table, dict(account=identifier), payload)
    else:
        dynamodb.client().put_item_raw(table, dict(account=identifier, **payload))


def _enforce_rate(
    identifier: str,
    *,
    limit: int,
    window_seconds: int,
    block_threshold: Optional[int],
    block_duration_seconds: int,
    limit_msg: str,
    block_msg: str,
) -> None:
    table = _table_name()
    if not table:
        return

    now_ts = int(now_utc().timestamp())
    item = dynamodb.client().get_item_raw(table, dict(account=identifier)) or {}
    item_exists = bool(item)

    blocked_until = int(item.get("blocked_until", {}).get("N", "0"))
    if blocked_until > now_ts:
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            msg=block_msg,
        )

    window_start = int(item.get("rate_window_start", {}).get("N", "0"))
    count = int(item.get("rate_count", {}).get("N", "0"))

    if not item or (now_ts - window_start >= window_seconds):
        window_start = now_ts
        count = 1
    else:
        count += 1

    payload = dict(
        rate_window_start=window_start,
        rate_count=count,
        blocked_until=blocked_until,
        updated_at=now_ts,
    )

    if block_threshold is not None and count >= block_threshold:
        payload["blocked_until"] = now_ts + block_duration_seconds
        _persist_rate_state(table, identifier, payload, item_exists=item_exists)
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            msg=block_msg,
        )

    _persist_rate_state(table, identifier, payload, item_exists=item_exists)

    if count > limit:
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            msg=limit_msg,
        )


def block_account(email: str, user_type: UserType, minutes: Optional[int] = None) -> None:
    """Blocks the account for given minutes (default: CONFIG.WAF_BLOCK_DURATION_MINUTES)."""
    _block_identifier(_account_key(user_type, email), minutes)


def block_ip(ip_address: str, minutes: Optional[int] = None) -> None:
    """Blocks the IP address for given minutes."""
    _block_identifier(_ip_key(ip_address), minutes)


def is_blocked(email: str, user_type: UserType) -> bool:
    """Checks if the account is currently blocked."""
    return _is_identifier_blocked(_account_key(user_type, email))


def is_ip_blocked(ip_address: str) -> bool:
    """Checks if the IP address is currently blocked."""
    return _is_identifier_blocked(_ip_key(ip_address))


def enforce_and_count_auth_rate(email: str, user_type: UserType) -> None:
    """Count a request for this account and enforce the 25/5m rule.

    - If already blocked: raise 429
    - Else increment within a 5 minute fixed window. If threshold reached, block for 30 minutes and raise 429
    - Otherwise persist the updated counter/window and continue
    """
    _enforce_rate(
        _account_key(user_type, email),
        limit=RATE_LIMIT_MAX - 1,
        window_seconds=WINDOW_SECONDS,
        block_threshold=RATE_LIMIT_MAX,
        block_duration_seconds=BLOCK_DURATION_SECONDS,
        limit_msg="Too many requests. Account temporarily blocked.",
        block_msg="Too many requests. Account temporarily blocked.",
    )


def enforce_public_shipment_status_rate(ip_address: str) -> None:
    """Enforce public shipment status rate limits on a per-IP basis."""
    _enforce_rate(
        _ip_key(ip_address),
        limit=PUBLIC_RATE_LIMIT,
        window_seconds=PUBLIC_WINDOW_SECONDS,
        block_threshold=PUBLIC_BLOCK_THRESHOLD,
        block_duration_seconds=BLOCK_DURATION_SECONDS,
        limit_msg="Too many requests, try again later.",
        block_msg="Too many requests. IP temporarily blocked.",
    )
