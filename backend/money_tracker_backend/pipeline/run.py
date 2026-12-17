"""Update a source end to end: bronze, silver, then the gold rebuild."""

import json
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from sqlalchemy import Engine
from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import (
    BronzeChannel,
    IngestionRun,
    RunStatus,
    RunTrigger,
)
from money_tracker_backend.sources.abeille import silver as abeille_silver
from money_tracker_backend.sources.alderan import silver as alderan_silver
from money_tracker_backend.sources.arkea_reim import bronze as arkea_reim_bronze
from money_tracker_backend.sources.arkea_reim import silver as arkea_reim_silver
from money_tracker_backend.sources.bronze_store import land_file, land_inbox
from money_tracker_backend.sources.credit_agricole import (
    silver as credit_agricole_silver,
)
from money_tracker_backend.sources.inter_gestion import bronze as inter_gestion_bronze
from money_tracker_backend.sources.inter_gestion import silver as inter_gestion_silver
from money_tracker_backend.sources.mon_petit_placement import (
    bronze as mon_petit_placement_bronze,
)
from money_tracker_backend.sources.mon_petit_placement import (
    silver as mon_petit_placement_silver,
)

logger = logging.getLogger(__name__)

Fetcher = Callable[[Session, Path, datetime], object]
SilverLoader = Callable[[Session, Path], int]

FETCHERS: dict[str, Fetcher] = {
    inter_gestion_silver.SOURCE: inter_gestion_bronze.fetch,
    arkea_reim_silver.SOURCE: arkea_reim_bronze.fetch,
    mon_petit_placement_silver.SOURCE: mon_petit_placement_bronze.fetch,
}
SILVER_LOADERS: dict[str, SilverLoader] = {
    inter_gestion_silver.SOURCE: inter_gestion_silver.load_silver,
    mon_petit_placement_silver.SOURCE: mon_petit_placement_silver.load_silver,
    abeille_silver.SOURCE: abeille_silver.load_silver,
    alderan_silver.SOURCE: alderan_silver.load_silver,
    arkea_reim_silver.SOURCE: arkea_reim_silver.load_silver,
    credit_agricole_silver.SOURCE: credit_agricole_silver.load_silver,
}


class SourceBusyError(Exception):
    pass


class InvalidUploadError(Exception):
    pass


@dataclass(frozen=True)
class Upload:
    filename: str
    content: bytes


def update_source(
    session: Session,
    source: str,
    upload: Upload | None,
    now: datetime,
    bronze_dir: Path,
    inbox_dir: Path,
) -> str:
    """Land the new documents, load them into silver and rebuild gold.

    Returns a short summary for the run log.
    """
    if upload is not None:
        landed = land_file(
            session,
            bronze_dir,
            source,
            upload.filename,
            upload.content,
            BronzeChannel.UPLOAD,
            now,
        )
        new_documents = 0 if landed is None else 1
    elif source in FETCHERS:
        new_documents = len(FETCHERS[source](session, bronze_dir, now))
    else:
        new_documents = 0
    new_documents += len(land_inbox(session, bronze_dir, inbox_dir, source, now))
    loaded = SILVER_LOADERS[source](session, bronze_dir)
    rebuild_gold(session, today=now.date())
    return f"{new_documents} nouveau(x) document(s), {loaded} chargé(s) en silver"


def credit_agricole_upload(text: str) -> Upload:
    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        raise InvalidUploadError(f"JSON invalide : {error.msg}") from error
    return Upload("synthesis.json", text.encode())


def pdf_upload(filename: str, content: bytes) -> Upload:
    if not content.startswith(b"%PDF"):
        raise InvalidUploadError("Le fichier n'est pas un PDF")
    return Upload(Path(filename).name or "document.pdf", content)


class Runner:
    """Run updates in the background, one at a time, and record them."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._lock = Lock()
        with Session(engine) as session:
            for run in session.exec(
                select(IngestionRun).where(IngestionRun.status == RunStatus.RUNNING)
            ):
                run.status = RunStatus.FAILED
                run.detail = "Interrompu par un redémarrage de l'application"
                run.finished_at = datetime.now(UTC)
                session.add(run)
            session.commit()

    def submit(
        self, source: str, trigger: RunTrigger, upload: Upload | None = None
    ) -> IngestionRun:
        with self._lock, Session(self._engine) as session:
            busy = session.exec(
                select(IngestionRun).where(
                    IngestionRun.source == source,
                    IngestionRun.status == RunStatus.RUNNING,
                )
            ).first()
            if busy:
                raise SourceBusyError(f"{source} est déjà en cours de mise à jour")
            run = IngestionRun(source=source, trigger=trigger)
            session.add(run)
            session.commit()
            session.refresh(run)
        self._executor.submit(self._run, run.id, upload)
        return run

    def wait(self) -> None:
        """Block until the submitted runs are done (tests, shutdown)."""
        self._executor.submit(lambda: None).result()

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run(self, run_id: int, upload: Upload | None) -> None:
        with Session(self._engine) as session:
            run = session.get(IngestionRun, run_id)
            try:
                detail = update_source(
                    session,
                    run.source,
                    upload,
                    datetime.now(UTC),
                    settings.bronze_dir,
                    settings.inbox_dir,
                )
            except Exception as error:
                session.rollback()
                logger.exception("Update of %s failed", run.source)
                run = session.get(IngestionRun, run_id)
                run.status = RunStatus.FAILED
                run.detail = f"{type(error).__name__}: {error}"
            else:
                run.status = RunStatus.SUCCESS
                run.detail = detail
            run.finished_at = datetime.now(UTC)
            session.add(run)
            session.commit()
