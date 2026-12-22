from collections import defaultdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models import Account, Portfolio
from app.routers.deps import SessionDep
from app.routers.inputs import NameIn, clean_name, require

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


class AccountOut(BaseModel):
    id: int
    name: str


class PortfolioOut(BaseModel):
    id: int
    name: str
    accounts: list[AccountOut]
    """By name."""


@router.get("")
def list_portfolios(session: SessionDep) -> list[PortfolioOut]:
    """By name, then by id: two portfolios may share a name."""
    accounts: dict[int, list[AccountOut]] = defaultdict(list)
    for account in session.scalars(select(Account).order_by(Account.name, Account.id)):
        accounts[account.portfolio_id].append(AccountOut(id=account.id, name=account.name))
    return [
        PortfolioOut(id=portfolio.id, name=portfolio.name, accounts=accounts[portfolio.id])
        for portfolio in session.scalars(select(Portfolio).order_by(Portfolio.name, Portfolio.id))
    ]


@router.post("", status_code=201)
def create_portfolio(body: NameIn, session: SessionDep) -> PortfolioOut:
    portfolio = Portfolio(name=clean_name(body.name))
    session.add(portfolio)
    session.commit()
    return PortfolioOut(id=portfolio.id, name=portfolio.name, accounts=[])


@router.post("/{portfolio_id}/accounts", status_code=201)
def create_account(portfolio_id: int, body: NameIn, session: SessionDep) -> AccountOut:
    name = clean_name(body.name)
    require(session, Portfolio, portfolio_id, "Portfolio")
    account_id = session.scalar(
        insert(Account)
        .values(portfolio_id=portfolio_id, name=name)
        .on_conflict_do_nothing()
        .returning(Account.id)
    )
    if account_id is None:
        raise HTTPException(409, f"This portfolio already has an account named “{name}”.")
    session.commit()
    return AccountOut(id=account_id, name=name)
