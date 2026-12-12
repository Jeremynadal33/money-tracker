"""Bronze storage: immutable raw files, each described by a .meta.json sidecar.

The sidecar is the source of truth and is written after its file, so a file
without sidecar is an incomplete landing. The bronze_document table indexes
the sidecars and can be rebuilt from them with sync_bronze_index.
"""

import hashlib
import json
import logging
import mimetypes
import os
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import BronzeChannel, BronzeDocument

METADATA_SUFFIX = ".meta.json"
RUN_FORMAT = "%Y-%m-%dT%H%M%SZ"
_PARTIAL_SUFFIX = ".part"
_SIDECAR_FIELDS = (
    "source",
    "original_filename",
    "sha256",
    "size_bytes",
    "media_type",
    "channel",
    "source_url",
    "landed_at",
)

logger = logging.getLogger(__name__)


class MissingCredentialsError(Exception):
    """A source that logs in was asked to fetch without its credentials."""


def land_file(
    session: Session,
    bronze_dir: Path,
    source: str,
    filename: str,
    content: bytes,
    channel: BronzeChannel,
    landed_at: datetime,
    source_url: str | None = None,
) -> BronzeDocument | None:
    """Store a file in the run directory of landed_at and register it.

    Returns None, storing nothing, when the same content is already in bronze.
    """
    sha256 = hashlib.sha256(content).hexdigest()
    if session.exec(
        select(BronzeDocument).where(BronzeDocument.sha256 == sha256)
    ).first():
        return None
    path = bronze_dir / source / landed_at.strftime(RUN_FORMAT) / filename
    if path.exists():
        raise FileExistsError(f"{path} already exists in bronze")
    document = BronzeDocument(
        source=source,
        relative_path=path.relative_to(bronze_dir).as_posix(),
        original_filename=filename,
        sha256=sha256,
        size_bytes=len(content),
        media_type=mimetypes.guess_type(filename)[0],
        channel=channel,
        source_url=source_url,
        landed_at=landed_at,
        ingested_at=landed_at,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_atomically(path, content)
    _write_atomically(_sidecar_path(path), _sidecar_json(document).encode())
    session.add(document)
    session.commit()
    return document


def land_inbox(
    session: Session,
    bronze_dir: Path,
    inbox_dir: Path,
    source: str,
    landed_at: datetime,
) -> list[BronzeDocument]:
    """Move the files dropped in the source's inbox into bronze."""
    landed = []
    source_inbox = inbox_dir / source
    if not source_inbox.is_dir():
        return landed
    for path in sorted(source_inbox.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        document = land_file(
            session,
            bronze_dir,
            source,
            path.name,
            path.read_bytes(),
            BronzeChannel.MANUAL_DROP,
            landed_at,
        )
        if document is None:
            logger.info("Already in bronze, dropped from inbox: %s", path.name)
        else:
            landed.append(document)
            logger.info("Landed %s", document.relative_path)
        path.unlink()
    return landed


def sync_bronze_index(session: Session, bronze_dir: Path, now: datetime) -> int:
    """Register the sidecars missing from the table, e.g. after a rebuild.

    Returns the number of documents registered.
    """
    known = set(session.exec(select(BronzeDocument.relative_path)))
    registered = 0
    for path in sorted(p for p in bronze_dir.glob("**/*") if p.is_file()):
        if path.name.endswith((METADATA_SUFFIX, _PARTIAL_SUFFIX)):
            continue
        relative_path = path.relative_to(bronze_dir).as_posix()
        if relative_path in known:
            continue
        sidecar = _sidecar_path(path)
        if not sidecar.exists():
            logger.warning("Ignored, no %s sidecar: %s", METADATA_SUFFIX, relative_path)
            continue
        metadata = json.loads(sidecar.read_text())
        if hashlib.sha256(path.read_bytes()).hexdigest() != metadata["sha256"]:
            raise ValueError(f"{relative_path} no longer matches its sidecar sha256")
        session.add(
            BronzeDocument.model_validate(
                {
                    **{field: metadata[field] for field in _SIDECAR_FIELDS},
                    "relative_path": relative_path,
                    "ingested_at": now,
                }
            )
        )
        registered += 1
    session.commit()
    return registered


def _sidecar_path(path: Path) -> Path:
    return path.with_name(path.name + METADATA_SUFFIX)


def _sidecar_json(document: BronzeDocument) -> str:
    return json.dumps(
        document.model_dump(mode="json", include=set(_SIDECAR_FIELDS)), indent=2
    )


def _write_atomically(path: Path, content: bytes) -> None:
    partial = path.with_name(path.name + _PARTIAL_SUFFIX)
    partial.write_bytes(content)
    os.replace(partial, path)
