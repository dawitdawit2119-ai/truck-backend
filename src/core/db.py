from __future__ import annotations

from contextlib import contextmanager
from typing import Any
from typing import Iterator

import sqlalchemy.event
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env
from src.core.math_utils import constrain

DEFAULT_POOL_SIZE = max(CONFIG.THREAD_COUNT, 20)

SESSION_REGISTRY = None


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transactional scope around a series of operations."""
    session_registry = get_session_registry()
    sess = session_registry()
    try:
        logger.info(f"Yielding DB Session {id(sess)}")
        yield sess
        logger.info(f"Committing DB Transaction {id(sess)}")
        sess.commit()
        logger.info(f"Committed DB Transaction {id(sess)}")
    except Exception:
        logger.info("DB Transaction Rollling Back", exc_info=True)
        sess.rollback()
        raise
    finally:
        sess.close()


def build_db_url() -> URL:
    return URL.create(
        "postgresql",
        username=CONFIG.DB_USER,
        password=CONFIG.DB_PASS,
        host=CONFIG.DB_HOST,
        port=CONFIG.DB_PORT,
        database=CONFIG.DB_NAME,
    )


def make_pool_args() -> dict[str, Any]:
    return dict(
        pool_size=DEFAULT_POOL_SIZE,
        max_overflow=int(constrain(CONFIG.THREAD_COUNT - DEFAULT_POOL_SIZE, 0, CONFIG.THREAD_COUNT)),
        pool_recycle=3600,
        pool_timeout=3,
        pool_pre_ping=True,
    )


def get_session() -> Iterator[Session]:
    """FastAPI dependency that yields a database session."""
    with session_scope() as sess:
        yield sess


def get_session_registry() -> sessionmaker[Session]:
    global SESSION_REGISTRY
    if SESSION_REGISTRY is None:
        engine = create_engine(
            url=build_db_url(),
            connect_args=(
                {"sslmode": "require"} if CONFIG.ENV not in (Env.LOCAL_TEST, Env.LOCAL_DEV, Env.DEV) else {}
            ),  # TODO, Remove Env.DEV when a production dev db sets up
            **make_pool_args(),
            future=True,
        )

        @sqlalchemy.event.listens_for(engine, "before_cursor_execute")
        def before_cursor_logger(conn: Connection, cur: Any, stmt: str, *args: Any, **kwargs: Any) -> None:
            pass

        @sqlalchemy.event.listens_for(engine, "after_cursor_execute")
        def after_cursor_logger(conn: Connection, cur: Any, stmt: str, *args: Any, **kwargs: Any) -> None:
            pass

        SESSION_REGISTRY = sessionmaker(engine, expire_on_commit=False, autoflush=False, future=True)

    return SESSION_REGISTRY
