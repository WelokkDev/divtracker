from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


class Base(DeclarativeBase):
    pass


engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def upsert(
    session: Session,
    model: type[Base],
    rows: Sequence[Mapping[str, object]],
    keys: Sequence[str],
) -> None:
    """Insert `rows`. A row whose `keys` already exist gets its other supplied columns updated."""
    if not rows:
        return
    stmt = insert(model).values([dict(row) for row in rows])
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=keys,
            set_={column: stmt.excluded[column] for column in rows[0] if column not in keys},
        )
    )
