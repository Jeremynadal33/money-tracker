from collections.abc import Generator
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import Engine
from sqlmodel import Session

from money_tracker_backend.core import security
from money_tracker_backend.core.config import settings


def get_engine_dep(request: Request) -> Engine:
    return request.app.state.engine


EngineDep = Annotated[Engine, Depends(get_engine_dep)]


def get_db(engine: EngineDep) -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]


def require_session(request: Request) -> None:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if token is None or not security.session_token_is_valid(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )


def verify_origin(request: Request) -> None:
    """Refuse browser requests sent from another site (CSRF, login CSRF included).

    Requests without Origin/Referer (curl, server to server) are not browser
    cross-site requests and are let through.
    """
    source = request.headers.get("origin") or request.headers.get("referer")
    if source is None:
        return
    parsed = urlparse(source)
    same_host = parsed.netloc != "" and parsed.netloc == request.headers.get("host")
    if same_host or f"{parsed.scheme}://{parsed.netloc}" in settings.ALLOWED_ORIGINS:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN, detail="Cross-origin request refused"
    )


Authenticated = Depends(require_session)
OriginCheck = Depends(verify_origin)
