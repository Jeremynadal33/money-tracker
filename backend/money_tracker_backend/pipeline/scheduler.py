"""Daily update of the sources the app can fetch by itself."""

import asyncio
import logging
from datetime import datetime, timedelta

from money_tracker_backend.models import RunTrigger
from money_tracker_backend.pipeline.run import Runner, SourceBusyError
from money_tracker_backend.pipeline.sources import SOURCES, UpdateMode

logger = logging.getLogger(__name__)


def seconds_until(hour: int, now: datetime) -> float:
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def run_fetchable_sources(runner: Runner) -> None:
    for spec in SOURCES.values():
        if spec.mode != UpdateMode.FETCH:
            continue
        try:
            runner.submit(spec.name, RunTrigger.SCHEDULED)
        except SourceBusyError:
            logger.info("Scheduled update of %s skipped: already running", spec.name)


async def run_daily(runner: Runner, hour: int) -> None:
    while True:
        await asyncio.sleep(seconds_until(hour, datetime.now().astimezone()))
        run_fetchable_sources(runner)
