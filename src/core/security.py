from __future__ import annotations

import hashlib


def hash_token(token: str) -> str:
    """Return a SHA-256 hash for the provided token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
