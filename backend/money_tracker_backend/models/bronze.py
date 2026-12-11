from datetime import datetime
from enum import StrEnum

from sqlmodel import Field, SQLModel

from money_tracker_backend.models.technical import utc_now


class BronzeChannel(StrEnum):
    HTTP_FETCH = "http_fetch"
    MANUAL_DROP = "manual_drop"
    UPLOAD = "upload"


class BronzeDocument(SQLModel, table=True):
    """A raw file kept as-is under the bronze directory.

    Rows mirror the file's .meta.json sidecar, so the table can be rebuilt
    from the bronze directory alone.
    """

    __tablename__ = "bronze_document"

    id: int | None = Field(default=None, primary_key=True)
    source: str = Field(index=True)
    relative_path: str = Field(unique=True)
    original_filename: str
    sha256: str = Field(unique=True)
    size_bytes: int
    media_type: str | None
    channel: BronzeChannel
    source_url: str | None
    landed_at: datetime
    ingested_at: datetime = Field(default_factory=utc_now)
