from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.adapters.market.demo import DemoProvider
from app.adapters.market.loader import get_provider
from app.config import get_settings
from app.db import ALEMBIC_INI, get_session
from app.main import app

DEV_URL = make_url(get_settings().database_url)
TEST_URL = DEV_URL.set(database=f"{DEV_URL.database}_test")


def _run_as_admin(sql: str) -> None:
    admin = create_engine(TEST_URL.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(sql))
    admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """A fresh test database built by the migration chain.

    Downgrading to base and upgrading again checks every migration's `downgrade()` on each run.
    """
    _run_as_admin(f'DROP DATABASE IF EXISTS "{TEST_URL.database}" WITH (FORCE)')
    _run_as_admin(f'CREATE DATABASE "{TEST_URL.database}"')
    config = Config(ALEMBIC_INI)
    # Alembic's config reads % as interpolation; a password with @, / or : is percent-encoded.
    url = TEST_URL.render_as_string(hide_password=False).replace("%", "%%")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    engine = create_engine(TEST_URL)
    yield engine
    engine.dispose()
    _run_as_admin(f'DROP DATABASE "{TEST_URL.database}" WITH (FORCE)')


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session whose writes, commits included, are rolled back after the test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def demo() -> DemoProvider:
    return DemoProvider()


@pytest.fixture
def client(session: Session, demo: DemoProvider) -> Iterator[TestClient]:
    """The API on the test session. A failed request rolls back, as a real one does."""

    def request_session() -> Iterator[Session]:
        try:
            yield session
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_session] = request_session
    app.dependency_overrides[get_provider] = lambda: demo
    yield TestClient(app)
    app.dependency_overrides.clear()
