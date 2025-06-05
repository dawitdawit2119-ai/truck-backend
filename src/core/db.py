from __future__ import annotations

from typing import Any
from typing import Iterator

import sqlalchemy.event
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker

from src.core.app_logging import logger
from src.core.config import CONFIG
from src.core.config import Env
from src.core.math_utils import constrain

DEFAULT_POOL_SIZE = max(CONFIG.THREAD_COUNT, 20)

SESSION_REGISTRY = None


def get_session() -> Iterator[Session]:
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


def get_session_registry() -> sessionmaker[Session]:
    global SESSION_REGISTRY
    if SESSION_REGISTRY is None:
        db = CONFIG.DB_NAME
        host = CONFIG.DB_HOST
        user = CONFIG.DB_USER
        port = CONFIG.DB_PORT
        password = CONFIG.DB_PASS

        engine = create_engine(
            f"postgresql://{user}:{password}@{host}:{port}/{db}",
            connect_args=(
                {"sslmode": "require"} if CONFIG.ENV not in (Env.LOCAL_TEST, Env.LOCAL_DEV, Env.DEV) else {}
            ),  # TODO, Remove Env.DEV when a production dev db sets up
            max_overflow=int(constrain(CONFIG.THREAD_COUNT - DEFAULT_POOL_SIZE, 0, CONFIG.THREAD_COUNT)),
            pool_size=DEFAULT_POOL_SIZE,
            pool_recycle=3600,  # 1 hour
            pool_timeout=3,
            pool_pre_ping=True,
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
