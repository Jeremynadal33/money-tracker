from datetime import datetime
from enum import StrEnum

from sqlmodel import Field, SQLModel

from money_tracker_backend.models.technical import utc_now


class RunTrigger(StrEnum):
    MANUAL = "manual"
    SCHEDULED = "scheduled"
    UPLOAD = "upload"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class IngestionRun(SQLModel, table=True):
    """One update of a source, from bronze to gold, started from the app."""

    __tablename__ = "ingestion_run"

    id: int | None = Field(default=None, primary_key=True)
    source: str = Field(index=True)
    trigger: RunTrigger
    status: RunStatus = RunStatus.RUNNING
    started_at: datetime = Field(default_factory=utc_now)
    finished_at: datetime | None = None
    detail: str | None = None
