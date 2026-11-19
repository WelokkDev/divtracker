import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.worker.main import schema_mismatch


def test_a_migrated_database_passes(session: Session) -> None:
    assert schema_mismatch(session.connection()) is None


@pytest.mark.parametrize(
    "sql",
    ["UPDATE alembic_version SET version_num = 'elsewhere'", "DELETE FROM alembic_version"],
)
def test_a_database_not_at_this_codes_migration_is_refused(session: Session, sql: str) -> None:
    session.execute(text(sql))
    assert schema_mismatch(session.connection()) is not None
