import logging
import sys
from datetime import UTC, datetime

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import Connection

from app.adapters.market.base import MarketProvider
from app.adapters.market.loader import load_provider
from app.clock import utc_today
from app.config import get_settings
from app.db import ALEMBIC_INI, SessionLocal, engine
from app.instruments.fx import store_fx
from app.instruments.quotes import refresh_quotes
from app.instruments.registry import SERIES, provider_symbols, refresh_each

logger = logging.getLogger("divtracker.worker")


def schema_mismatch(connection: Connection) -> str | None:
    """Why the database cannot serve this worker yet, or `None` when it is at this code's head.

    The API migrates on start, so a worker that starts first refuses and is restarted.
    """
    head = ScriptDirectory.from_config(Config(ALEMBIC_INI)).get_current_head()
    current = MigrationContext.configure(connection).get_current_revision()
    if current == head:
        return None
    return f"database is at migration {current or 'none'}, this worker needs {head}"


def refresh_all_quotes(provider: MarketProvider) -> None:
    with SessionLocal.begin() as session:
        stored = refresh_quotes(session, provider, provider_symbols(session, provider))
    logger.info("stored %d quotes from %s", stored, provider.name)


def refresh_all_series(provider: MarketProvider) -> None:
    with SessionLocal() as session:
        targets = provider_symbols(session, provider)
        session.commit()
        for what, top_up in SERIES:
            stored = refresh_each(session, provider, targets, top_up, what, utc_today())
            logger.info("stored %d rows of %s from %s", stored, what, provider.name)


def refresh_fx(provider: MarketProvider) -> None:
    with SessionLocal.begin() as session:
        stored = store_fx(session, provider, utc_today())
    logger.info("stored %d FX rates from %s", stored, provider.name)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    with engine.connect() as connection:
        mismatch = schema_mismatch(connection)
    if mismatch:
        sys.exit(f"worker refusing to start: {mismatch}")
    settings = get_settings()
    provider = load_provider(settings.market_provider)
    scheduler = BlockingScheduler(timezone="UTC")
    for job, minutes in (
        (refresh_all_quotes, settings.quote_refresh_minutes),
        (refresh_all_series, settings.history_refresh_minutes),
        (refresh_fx, settings.history_refresh_minutes),
    ):
        scheduler.add_job(
            job,
            "interval",
            minutes=minutes,
            args=[provider],
            next_run_time=datetime.now(UTC),
            misfire_grace_time=None,
        )
    logger.info("worker started with %s", provider.name)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
