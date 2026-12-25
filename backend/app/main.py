from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routers import (
    holdings,
    income,
    instruments,
    market,
    portfolios,
    trades,
    transfers,
    watchlist,
)

api = APIRouter(prefix="/api")
api.include_router(holdings.router)
api.include_router(income.router)
api.include_router(instruments.router)
api.include_router(market.router)
api.include_router(portfolios.router)
api.include_router(trades.router)
api.include_router(transfers.router)
api.include_router(watchlist.router)


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def mount_spa(app: FastAPI, dist: Path) -> None:
    """Serve the built frontend; unknown non-API paths get index.html for client-side routing."""
    root = dist.resolve()
    index = root / "index.html"
    app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404)
        candidate = (root / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index)


def create_app() -> FastAPI:
    app = FastAPI(title="divtracker")
    app.include_router(api)
    dist = get_settings().web_dist_dir
    if dist is not None:
        mount_spa(app, dist)
    return app


app = create_app()
