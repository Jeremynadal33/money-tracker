from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import Engine

from money_tracker_backend.api.all_routes import api_router
from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.frontend import mount_frontend


def create_app(engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        init_db(app.state.engine)
        yield

    app = FastAPI(title="Money Tracker", lifespan=lifespan)
    app.state.engine = engine or get_engine()
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # Must stay after every other route: it catches everything else
    if settings.STATIC_DIR:
        mount_frontend(app, settings.STATIC_DIR, settings.API_V1_STR)
    return app


app = create_app()
