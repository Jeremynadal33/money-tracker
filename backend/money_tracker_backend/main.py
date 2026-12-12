import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import Engine
from sqlmodel import Session

from money_tracker_backend.api.all_routes import api_router
from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.frontend import mount_frontend
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.pipeline.run import Runner
from money_tracker_backend.pipeline.scheduler import run_daily
from money_tracker_backend.reference.csv_tables import (
    ensure_default_owner,
    seed_empty_tables,
)

logger = logging.getLogger(__name__)


def create_app(engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = app.state.engine
        init_db(engine)
        with Session(engine) as session:
            ensure_default_owner(session)
            seeded = seed_empty_tables(session, settings.REFERENCE_DIR)
            if seeded:
                logger.info("Reference tables seeded: %s", ", ".join(seeded))
            rebuild_gold(session)
        app.state.runner = Runner(engine)
        scheduler = None
        if settings.SCHEDULER_ENABLED:
            scheduler = asyncio.create_task(
                run_daily(app.state.runner, settings.SCHEDULER_HOUR)
            )
        yield
        if scheduler:
            scheduler.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await scheduler
        app.state.runner.shutdown()

    app = FastAPI(title="Money Tracker", lifespan=lifespan)
    app.state.engine = engine or get_engine()
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # Must stay after every other route: it catches everything else
    if settings.STATIC_DIR:
        mount_frontend(app, settings.STATIC_DIR, settings.API_V1_STR)
    return app


app = create_app()
