from contextlib import nullcontext
from unittest.mock import patch

import pytest
from sqlalchemy import exists, select, text
from sqlalchemy.orm import Session

from app.adapters.market.demo import DemoProvider
from app.models import CorporateAction, DividendHistory, PriceHistory
from app.worker.main import refresh_all_series, schema_mismatch
from tests.helpers import add_instruments


def test_a_migrated_database_passes(session: Session) -> None:
    assert schema_mismatch(session.connection()) is None


@pytest.mark.parametrize(
    "sql",
    ["UPDATE alembic_version SET version_num = 'elsewhere'", "DELETE FROM alembic_version"],
)
def test_a_database_not_at_this_codes_migration_is_refused(session: Session, sql: str) -> None:
    session.execute(text(sql))
    assert schema_mismatch(session.connection()) is not None


def test_the_series_job_stores_every_series(session: Session) -> None:
    add_instruments(session, "MAPL_USD")

    with patch("app.worker.main.SessionLocal", return_value=nullcontext(session)):
        refresh_all_series(DemoProvider())

    for model in (CorporateAction, PriceHistory, DividendHistory):
        assert session.scalar(select(exists().where(model.symbol_id == "MAPL_USD")))
