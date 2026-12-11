import logging
from datetime import UTC, datetime
from itertools import groupby

from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import (
    Disposition,
    Establishment,
    Resolution,
    SplitTerms,
    disposition_for,
    settled,
    split_terms,
)
from app.adapters.market.base import Capability, MarketProvider
from app.instruments.history import HISTORY_START
from app.models import CorporateAction, CorporateActionObservation, Instrument

logger = logging.getLogger(__name__)


class NotFound(LookupError):
    """The message names what is missing."""


class Refused(Exception):
    """The request conflicts with what is recorded. The message says why."""


def record_splits(
    session: Session, provider: MarketProvider, symbol_id: str, provider_symbol: str, today: str
) -> int:
    """Record the provider's splits for one instrument and return how many it had not reported
    before.

    A split on a date with no fact and no conflict establishes one. A report that disagrees with
    the fact on its date, or with another report, is kept as a conflict for the instrument's page
    to settle. A split the provider stops reporting is never treated as withdrawn.
    """
    if Capability.SPLITS in provider.lacks:
        return 0
    reported: set[SplitTerms] = set()
    for split in provider.splits(provider_symbol, HISTORY_START, today):
        try:
            terms = split_terms(split.ex_date, split.old_shares, split.new_shares)
        except ValueError as exc:
            logger.warning("skipped a split of %s from %s: %s", symbol_id, provider.name, exc)
            continue
        if HISTORY_START <= terms.ex_date <= today:
            reported.add(terms)
    if not reported:
        return 0
    _lock(session, symbol_id)
    now = datetime.now(UTC)
    new = 0
    for ex_date, on_date in groupby(sorted(reported), key=lambda terms: terms.ex_date):
        candidates = list(on_date)
        fact = _fact_on(session, symbol_id, ex_date)
        ratio = None if fact is None else (fact.old_shares, fact.new_shares)
        others = [Disposition(o.disposition) for o in _observations_on(session, symbol_id, ex_date)]
        for terms in candidates:
            disposition = disposition_for(terms, ratio, others, ambiguous=len(candidates) > 1)
            observation_id = session.scalar(
                insert(CorporateActionObservation)
                .values(
                    symbol_id=symbol_id,
                    ex_date=terms.ex_date,
                    old_shares=terms.old_shares,
                    new_shares=terms.new_shares,
                    provider=provider.key,
                    disposition=disposition,
                    observed_at=now,
                )
                .on_conflict_do_nothing()
                .returning(CorporateActionObservation.id)
            )
            if observation_id is None:
                continue
            new += 1
            if disposition == Disposition.ESTABLISHED:
                session.add(
                    CorporateAction(
                        symbol_id=symbol_id,
                        ex_date=terms.ex_date,
                        old_shares=terms.old_shares,
                        new_shares=terms.new_shares,
                        established_by=observation_id,
                        establishment=Establishment.AUTOMATIC,
                        established_at=now,
                    )
                )
                session.flush()
    return new


def enter_split(session: Session, symbol_id: str, terms: SplitTerms, today: str) -> None:
    """Record a split entered by hand. Reports on its date are settled against it."""
    if terms.ex_date > today:
        raise ValueError("Enter a split once it has taken effect.")
    _lock(session, symbol_id)
    if _fact_on(session, symbol_id, terms.ex_date) is not None:
        raise Refused(f"A split is already recorded on {terms.ex_date}.")
    session.add(
        CorporateAction(
            symbol_id=symbol_id,
            ex_date=terms.ex_date,
            old_shares=terms.old_shares,
            new_shares=terms.new_shares,
            established_by=None,
            establishment=Establishment.MANUAL,
            established_at=datetime.now(UTC),
        )
    )
    _settle(session, symbol_id, terms, chosen=None)
    session.flush()


def remove_split(session: Session, symbol_id: str, fact_id: int) -> None:
    """Remove a split entered by hand, unless a provider reports the same split."""
    _lock(session, symbol_id)
    fact = session.scalar(
        select(CorporateAction).where(
            CorporateAction.id == fact_id, CorporateAction.symbol_id == symbol_id
        )
    )
    if fact is None:
        raise NotFound("Split not found")
    if fact.establishment != Establishment.MANUAL:
        raise Refused("Only a split entered by hand can be removed.")
    if session.scalar(
        select(
            exists().where(
                CorporateActionObservation.symbol_id == symbol_id,
                CorporateActionObservation.ex_date == fact.ex_date,
                CorporateActionObservation.disposition == Disposition.CORROBORATING,
            )
        )
    ):
        raise Refused(f"The provider reports the same split on {fact.ex_date}, so it stays.")
    session.delete(fact)
    session.flush()


def resolve_conflict(
    session: Session, symbol_id: str, observation_id: int, resolution: Resolution
) -> None:
    """Settle a conflicting report by keeping the fact on its date, or by setting the fact to the
    reported terms. Asking again for the resolution already made changes nothing."""
    _lock(session, symbol_id)
    observation = session.scalar(
        select(CorporateActionObservation)
        .where(
            CorporateActionObservation.id == observation_id,
            CorporateActionObservation.symbol_id == symbol_id,
        )
        .execution_options(populate_existing=True)
    )
    if observation is None:
        raise NotFound("Report not found")
    disposition = Disposition(observation.disposition)
    if resolution == Resolution.KEEP_CURRENT:
        if disposition == Disposition.RESOLVED_KEPT:
            return
        _require_unresolved(disposition)
        observation.disposition = Disposition.RESOLVED_KEPT
        session.flush()
        return
    fact = _fact_on(session, symbol_id, observation.ex_date)
    if fact is not None and fact.established_by == observation.id:
        return
    _require_unresolved(disposition)
    now = datetime.now(UTC)
    if fact is None:
        fact = CorporateAction(symbol_id=symbol_id, ex_date=observation.ex_date)
        session.add(fact)
    fact.old_shares, fact.new_shares = observation.old_shares, observation.new_shares
    fact.established_by = observation.id
    fact.establishment = Establishment.RESOLUTION
    fact.established_at = now
    observation.disposition = Disposition.ESTABLISHED
    terms = SplitTerms(observation.ex_date, observation.old_shares, observation.new_shares)
    _settle(session, symbol_id, terms, chosen=observation.id)
    session.flush()


def _require_unresolved(disposition: Disposition) -> None:
    if disposition != Disposition.UNRESOLVED_CONFLICT:
        raise Refused("This report is already settled.")


def _lock(session: Session, symbol_id: str) -> None:
    """Serialize every write to one instrument's corporate actions. Foreign key inserts that
    reference the instrument are not blocked."""
    locked = session.scalar(
        select(Instrument.symbol_id)
        .where(Instrument.symbol_id == symbol_id)
        .with_for_update(key_share=True)
    )
    if locked is None:
        raise NotFound("Instrument not found")


def _fact_on(session: Session, symbol_id: str, ex_date: str) -> CorporateAction | None:
    return session.scalar(
        select(CorporateAction)
        .where(CorporateAction.symbol_id == symbol_id, CorporateAction.ex_date == ex_date)
        .execution_options(populate_existing=True)
    )


def _observations_on(
    session: Session, symbol_id: str, ex_date: str
) -> list[CorporateActionObservation]:
    return list(
        session.scalars(
            select(CorporateActionObservation).where(
                CorporateActionObservation.symbol_id == symbol_id,
                CorporateActionObservation.ex_date == ex_date,
            )
        )
    )


def _settle(session: Session, symbol_id: str, terms: SplitTerms, chosen: int | None) -> None:
    for other in _observations_on(session, symbol_id, terms.ex_date):
        if other.id != chosen:
            same = (other.old_shares, other.new_shares) == terms.ratio
            other.disposition = settled(Disposition(other.disposition), same)
