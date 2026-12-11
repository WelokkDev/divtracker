import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.adapters.market.base import MarketProvider
from app.adapters.market.loader import get_provider
from app.db import get_session

logger = logging.getLogger(__name__)

SessionDep = Annotated[Session, Depends(get_session)]
ProviderDep = Annotated[MarketProvider, Depends(get_provider)]

MAX_ID = 2**31 - 1
"""The largest integer primary key. A path id outside `1..MAX_ID` is simply not found."""


@contextmanager
def provider_errors(provider: MarketProvider) -> Iterator[None]:
    """Report a failed provider call as a 502, so an outage never reads as an unknown ticker."""
    try:
        yield
    except Exception as exc:
        logger.warning("%s call failed: %s", provider.name, exc)
        raise HTTPException(502, f"{provider.name} could not be reached. Try again.") from exc
