from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import get_settings

DEV_URL = make_url(get_settings().database_url)
TEST_URL = DEV_URL.set(database=f"{DEV_URL.database}_test")
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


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
