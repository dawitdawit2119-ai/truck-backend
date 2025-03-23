from datetime import timedelta
from typing import Iterator
from unittest import mock
from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from src.clients import google_maps
from src.clients import s3
from src.clients.google_maps import GoogleMapsClient
from src.clients.s3 import S3Client
from src.constants import VerificationCodeType
from src.core.db import get_session_registry
from src.core.dt import now_utc
from src.main import app
from src.model.base import Base
from src.model.shipper import Shipper
from src.model.verification_code import VerificationCode
from src.routers.auth import hash_password


def get_test_client(cookies: dict[str, str] = {}) -> TestClient:
    return TestClient(app, cookies=cookies)


@pytest.fixture
def test_db_session() -> Iterator[Session]:
    session_registry = get_session_registry()
    sess = session_registry()

    engine = sess.get_bind()
    assert isinstance(engine, Engine)
    assert "localhost" in engine.url

    for table in Base.metadata.tables.values():
        sess.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
    sess.commit()

    try:
        yield sess
        sess.commit()

    except Exception:
        sess.rollback()

    finally:
        sess.close()


@pytest.fixture
def base_shippers(
    test_db_session: Session,
) -> tuple[Shipper, ...]:
    shipper1 = Shipper(
        id=uuid4(),
        email="test@example.com",
        account_password=hash_password("testpassword1234!"),
        is_active=True,
        created_by=1,
        updated_by=1,
        created_at=now_utc(),
        updated_at=now_utc(),
    )

    shipper2 = Shipper(
        id=uuid4(),
        email="test@test.com",
        account_password=hash_password("testpass999999!"),
        is_active=True,
        created_by=1,
        updated_by=1,
        created_at=now_utc() + timedelta(minutes=1),
        updated_at=now_utc() + timedelta(minutes=1),
    )

    test_db_session.add(shipper1)
    test_db_session.add(shipper2)
    test_db_session.commit()

    return (shipper1, shipper2)


@pytest.fixture
def mock_send_email() -> Iterator[MagicMock]:
    """Fixture to mock the email sending function."""
    with patch("src.routers.auth.send_verification_code_email") as mock_email:
        yield mock_email


@pytest.fixture
def base_verification_codes(test_db_session: Session) -> tuple[VerificationCode, ...]:
    verification_code1 = VerificationCode(
        code=111111,
        email="test@example.com",
        code_type=VerificationCodeType.Login.value,
        expires_at=now_utc() + timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )

    verification_code2 = VerificationCode(
        code=222222,
        email="test@example.com",
        code_type=VerificationCodeType.Login.value,
        expires_at=now_utc() - timedelta(minutes=15),
        created_by=1,
        updated_by=1,
    )

    test_db_session.add(verification_code1)
    test_db_session.add(verification_code2)
    test_db_session.commit()

    return (verification_code1, verification_code2)


@pytest.fixture
def google_maps_mock() -> Iterator[GoogleMapsClient]:
    mocked_client = mock.Mock(spec=GoogleMapsClient)
    google_maps._client = mocked_client
    yield mocked_client
    google_maps._client = None


@pytest.fixture
def s3_client_mock() -> Iterator[S3Client]:
    mocked_client = mock.Mock(spec=S3Client)
    s3._client = mocked_client
    yield mocked_client
    s3._client = None
