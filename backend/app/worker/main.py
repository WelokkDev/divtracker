import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import Connection

from app.adapters.market.base import MarketProvider
from app.adapters.market.loader import load_provider
from app.config import get_settings
from app.db import SessionLocal, engine
from app.instruments.quotes import refresh_quotes
from app.instruments.registry import provider_symbols

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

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


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    with engine.connect() as connection:
        mismatch = schema_mismatch(connection)
    if mismatch:
        sys.exit(f"worker refusing to start: {mismatch}")
    settings = get_settings()
    provider = load_provider(settings.market_provider)
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        refresh_all_quotes,
        "interval",
        minutes=settings.quote_refresh_minutes,
        args=[provider],
        next_run_time=datetime.now(UTC),
    )
    logger.info("worker started with %s", provider.name)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
