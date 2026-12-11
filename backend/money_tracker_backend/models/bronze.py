from datetime import datetime

from sqlmodel import Field, SQLModel

from money_tracker_backend.models.technical import utc_now


class BronzeDocument(SQLModel, table=True):
    """A raw file kept as-is under the bronze directory."""

    __tablename__ = "bronze_document"

    id: int | None = Field(default=None, primary_key=True)
    source: str = Field(index=True)
    relative_path: str
    sha256: str = Field(unique=True)
    ingested_at: datetime = Field(default_factory=utc_now)
