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


def _table_name() -> str:
    return CONFIG.AUTH_BLOCKLIST_TABLE


def _account_key(user_type: UserType, email: str) -> str:
    return f"{user_type.value}#{email.lower()}"


def block_account(email: str, user_type: UserType, minutes: Optional[int] = None) -> None:
    """Blocks the account for given minutes (default: CONFIG.WAF_BLOCK_DURATION_MINUTES)."""
    ttl_minutes = minutes if minutes is not None else BLOCK_DURATION_MINUTES
    blocked_until = int(now_utc().timestamp()) + ttl_minutes * 60
    table = _table_name()
    if not table:
        return
    # Upsert item; schema: account (PK), rate_window_start, rate_count, blocked_until, updated_at
    dynamodb.client().put_item_raw(
        table,
        dict(
            account=_account_key(user_type, email),
            blocked_until=blocked_until,
            updated_at=int(now_utc().timestamp()),
        ),
    )


def is_blocked(email: str, user_type: UserType) -> bool:
    """Checks if the account is currently blocked."""
    table = _table_name()
    if not table:
        return False
    item = dynamodb.client().get_item_raw(table, dict(account=_account_key(user_type, email)))
    if not item:
        return False
    blocked_until = int(item.get("blocked_until", {}).get("N", "0"))
    return blocked_until > int(now_utc().timestamp())


def enforce_and_count_auth_rate(email: str, user_type: UserType) -> None:
    """Count a request for this account and enforce the 25/5m rule.

    - If already blocked: raise 429
    - Else increment within a 5 minute fixed window. If threshold reached, block for 30 minutes and raise 429
    - Otherwise persist the updated counter/window and continue
    """
    now = int(now_utc().timestamp())
    if is_blocked(email, user_type):
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, msg="Too many requests. Account temporarily blocked."
        )

    table = _table_name()
    if not table:
        return
    key = dict(account=_account_key(user_type, email))
    item = dynamodb.client().get_item_raw(table, key) or {}

    window_start = int(item.get("rate_window_start", {}).get("N", "0"))
    count = int(item.get("rate_count", {}).get("N", "0"))

    # Reset window if elapsed
    if not item or (now - window_start >= WINDOW_SECONDS):
        window_start = now
        count = 1
    else:
        count += 1

    # If threshold met/exceeded, block and error
    if count >= RATE_LIMIT_MAX:
        blocked_until = now + BLOCK_DURATION_SECONDS
        dynamodb.client().put_item_raw(
            table,
            dict(
                account=key["account"],
                rate_window_start=window_start,
                rate_count=count,
                blocked_until=blocked_until,
                updated_at=now,
            ),
        )
        raise CustomHTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, msg="Too many requests. Account temporarily blocked."
        )

    # Save updated window state
    if item:
        dynamodb.client().update_item_raw(
            table,
            key,
            dict(
                rate_window_start=window_start,
                rate_count=count,
                updated_at=now,
            ),
        )
    else:
        dynamodb.client().put_item_raw(
            table,
            dict(
                account=key["account"],
                rate_window_start=window_start,
                rate_count=count,
                blocked_until=0,
                updated_at=now,
            ),
        )
