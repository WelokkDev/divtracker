import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.adapters.market.base import MarketProvider
from app.adapters.market.loader import get_provider
from app.db import get_session
from app.instruments.identity import split_symbol_id
from app.instruments.registry import ListingTaken, ensure_instrument, find_listing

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


def register_instrument(session: Session, provider: MarketProvider, symbol_id: str) -> None:
    """Track `SYMBOL_CURRENCY` from the provider's listing, as a POST may."""
    symbol, currency = split_symbol_id(symbol_id)
    with provider_errors(provider):
        listing = find_listing(provider, symbol, currency)
    if listing is None:
        raise HTTPException(404, f"{symbol} in {currency} is not listed by {provider.name}")
    try:
        ensure_instrument(session, provider, listing)
    except ListingTaken as exc:
        existing, _ = split_symbol_id(exc.symbol_id)
        raise HTTPException(
            409, f"{symbol} is already tracked as {existing}. Use {existing} instead."
        ) from exc
