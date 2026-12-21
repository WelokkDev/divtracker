from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import Disposition, Establishment, Resolution, split_terms
from app.instruments import corporate_actions
from app.instruments.history import utc_today
from app.instruments.identity import clean_symbol_id
from app.instruments.registry import refresh_history, reload_instrument
from app.models import CorporateAction, CorporateActionObservation, Instrument
from app.routers.deps import MAX_ID, ProviderDep, SessionDep, provider_errors
from app.routers.schemas import PlainDecimal

router = APIRouter(prefix="/instruments/{symbol_id}", tags=["instruments"])


Shares = Annotated[Decimal, Field(max_digits=12, decimal_places=6)]


class SplitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ex_date: str
    old_shares: Shares
    new_shares: Shares


class ActiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active: bool


class ResolutionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution: Resolution


class SplitOut(BaseModel):
    id: int
    ex_date: str
    old_shares: PlainDecimal
    new_shares: PlainDecimal
    establishment: Establishment
    reported_by: str | None
    """The provider whose report the fact came from. `None` when entered by hand."""
    recorded_on: str


class ConflictOut(BaseModel):
    id: int
    ex_date: str
    old_shares: PlainDecimal
    new_shares: PlainDecimal
    reported_by: str
    reported_on: str


class CorporateActionsOut(BaseModel):
    splits: list[SplitOut]
    """Newest first."""
    conflicts: list[ConflictOut]
    """Reports that disagree with the fact on their date, or with each other. Newest first."""


def _instrument(session: Session, raw: str) -> str:
    symbol_id = clean_symbol_id(raw)
    if symbol_id is None or session.get(Instrument, symbol_id) is None:
        raise HTTPException(404, "Instrument not found")
    return symbol_id


def _row_id(value: int, what: str) -> int:
    if not 0 < value <= MAX_ID:
        raise HTTPException(404, f"{what} not found")
    return value


def _day(moment: datetime) -> str:
    return moment.astimezone(UTC).date().isoformat()


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except corporate_actions.NotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except corporate_actions.Refused as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/active", status_code=204)
def set_active(symbol_id: str, body: ActiveIn, session: SessionDep, provider: ProviderDep) -> None:
    """Reactivating fetches the quote and every series, the price series in full; when the
    provider cannot be reached, the instrument stays inactive."""
    instrument = session.get_one(Instrument, _instrument(session, symbol_id))
    reactivated = body.active and not instrument.active
    instrument.active = body.active
    if reactivated:
        session.flush()
        with provider_errors(provider):
            reload_instrument(session, provider, instrument.symbol_id)
    session.commit()


@router.get("/corporate-actions")
def get_corporate_actions(
    symbol_id: str, session: SessionDep, provider: ProviderDep
) -> CorporateActionsOut:
    clean = _instrument(session, symbol_id)

    def name(key: str) -> str:
        return provider.name if key == provider.key else key

    facts = session.execute(
        select(CorporateAction, CorporateActionObservation.provider)
        .outerjoin(
            CorporateActionObservation,
            CorporateActionObservation.id == CorporateAction.established_by,
        )
        .where(CorporateAction.symbol_id == clean)
        .order_by(CorporateAction.ex_date.desc())
    ).all()
    conflicts = session.scalars(
        select(CorporateActionObservation)
        .where(
            CorporateActionObservation.symbol_id == clean,
            CorporateActionObservation.disposition == Disposition.UNRESOLVED_CONFLICT,
        )
        .order_by(CorporateActionObservation.ex_date.desc(), CorporateActionObservation.id)
    )
    return CorporateActionsOut(
        splits=[
            SplitOut(
                id=fact.id,
                ex_date=fact.ex_date,
                old_shares=fact.old_shares,
                new_shares=fact.new_shares,
                establishment=Establishment(fact.establishment),
                reported_by=None if key is None else name(key),
                recorded_on=_day(fact.established_at),
            )
            for fact, key in facts
        ],
        conflicts=[
            ConflictOut(
                id=report.id,
                ex_date=report.ex_date,
                old_shares=report.old_shares,
                new_shares=report.new_shares,
                reported_by=name(report.provider),
                reported_on=_day(report.observed_at),
            )
            for report in conflicts
        ],
    )


@router.post("/corporate-actions", status_code=204)
def enter_split(symbol_id: str, body: SplitIn, session: SessionDep, provider: ProviderDep) -> None:
    """Also refreshes the price history, which fetches the full series after a split."""
    clean = _instrument(session, symbol_id)
    with _refusals():
        terms = split_terms(body.ex_date, body.old_shares, body.new_shares)
        corporate_actions.enter_split(session, clean, terms, utc_today())
    refresh_history(session, provider, clean)
    session.commit()


@router.delete("/corporate-actions/{split_id}", status_code=204)
def remove_split(symbol_id: str, split_id: int, session: SessionDep) -> None:
    clean = _instrument(session, symbol_id)
    with _refusals():
        corporate_actions.remove_split(session, clean, _row_id(split_id, "Split"))
    session.commit()


@router.post("/corporate-actions/conflicts/{report_id}", status_code=204)
def resolve_conflict(
    symbol_id: str, report_id: int, body: ResolutionIn, session: SessionDep
) -> None:
    clean = _instrument(session, symbol_id)
    with _refusals():
        corporate_actions.resolve_conflict(
            session, clean, _row_id(report_id, "Report"), body.resolution
        )
    session.commit()
