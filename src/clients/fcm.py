from __future__ import annotations

import json
from typing import Optional

import firebase_admin  # type: ignore[import-untyped]
from firebase_admin import messaging
from google.auth import load_credentials_from_dict
from google.auth.impersonated_credentials import Credentials as ImpersonatedCredentials

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env


class FCMClient:
    def __init__(self) -> None:
        if CONFIG.ENV is Env.LOCAL_TEST:
            logger.info("Creating FCM Client in local test environment")
            self._messaging = messaging
            self._enabled = False
            return
        logger.info("Creating FCM Client in %s environment", CONFIG.ENV.value)
        fcm_config = json.loads(CONFIG.FCM_CONFIG)
        source_creds, _ = load_credentials_from_dict(  # type: ignore[no-untyped-call]
            fcm_config,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )

        impersonated_creds = ImpersonatedCredentials(  # type: ignore[no-untyped-call]
            source_credentials=source_creds,
            target_principal=CONFIG.FCM_SERVICE_ACCOUNT,
            target_scopes=["https://www.googleapis.com/auth/firebase.messaging"],
            lifetime=3600,
        )
        try:
            firebase_admin.get_app()
        except ValueError:
            firebase_admin.initialize_app(credential=impersonated_creds, options=dict(projectId=CONFIG.FCM_PROJECT_ID))
        self._messaging = messaging
        self._enabled = True

    def send(self, token: str, title: str, body: str, data: Optional[dict[str, str]] = None) -> None:
        if not self._enabled:
            logger.info(
                "Skipping FCM send in local test environment",
                extra=dict(token=token, title=title),
            )
            return

        message = self._messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data=data or {},
            token=token,
        )
        try:
            self._messaging.send(message)
            logger.info("FCM message sent", extra=dict(token=token))
        except Exception:
            logger.exception("Failed to send FCM message", extra=dict(token=token))
            raise


_client: Optional[FCMClient] = None


def client() -> FCMClient:
    global _client
    if _client is None:
        _client = FCMClient()
    return _client
