import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.adapters.market.base import MarketProvider
from app.adapters.market.loader import get_provider
from app.db import get_session
from app.errors import NotFound, Refused
from app.instruments.identity import split_symbol_id
from app.instruments.registry import ListingTaken, ensure_instrument, find_listing
from app.models import Instrument

logger = logging.getLogger(__name__)

SessionDep = Annotated[Session, Depends(get_session)]
ProviderDep = Annotated[MarketProvider, Depends(get_provider)]


@contextmanager
def provider_errors(provider: MarketProvider) -> Iterator[None]:
    """Report a failed provider call as a 502, so an outage never reads as an unknown ticker."""
    try:
        yield
    except Exception as exc:
        logger.warning("%s call failed: %s", provider.name, exc)
        raise HTTPException(502, f"{provider.name} could not be reached. Try again.") from exc


def register_instrument(
    session: Session, provider: MarketProvider, symbol_id: str, need_splits: bool = False
) -> None:
    """Track `SYMBOL_CURRENCY` from the provider's listing, as a POST may. With `need_splits`, a
    failed split fetch is a 502 like a failed lookup."""
    symbol, currency = split_symbol_id(symbol_id)
    with provider_errors(provider):
        listing = find_listing(provider, symbol, currency)
    if listing is None:
        raise HTTPException(404, f"{symbol} in {currency} is not listed by {provider.name}")
    try:
        ensure_instrument(session, provider, listing, need_splits)
    except ListingTaken as exc:
        existing, _ = split_symbol_id(exc.symbol_id)
        raise HTTPException(
            409, f"{symbol} is already tracked as {existing}. Use {existing} instead."
        ) from exc
    except Exception:
        with provider_errors(provider):
            raise


def track(session: Session, provider: MarketProvider, symbol_id: str) -> None:
    """Its splits must be fetched too, or its positions would miss them."""
    if session.get(Instrument, symbol_id) is None:
        register_instrument(session, provider, symbol_id, need_splits=True)


@contextmanager
def refusals() -> Iterator[None]:
    """Report what is missing as a 404, a conflict with what is recorded as a 409, and invalid
    input as a 422."""
    try:
        yield
    except NotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except Refused as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
