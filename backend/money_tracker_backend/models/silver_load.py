from datetime import datetime
from enum import StrEnum

from sqlmodel import Field, SQLModel

from money_tracker_backend.models.technical import utc_now


class SilverLoadStatus(StrEnum):
    LOADED = "loaded"
    SKIPPED = "skipped"
    FAILED = "failed"


class SilverLoad(SQLModel, table=True):
    """One attempt at loading a bronze document into silver.

    Failed attempts are retried on the next run; loaded and skipped ones are final.
    """

    __tablename__ = "silver_load"

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", index=True)
    status: SilverLoadStatus
    detail: str | None = None
    ingested_at: datetime = Field(default_factory=utc_now)
