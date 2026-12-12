from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Response, status

from money_tracker_backend.api.dependencies import Authenticated, OriginCheck
from money_tracker_backend.core import security
from money_tracker_backend.core.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login", status_code=status.HTTP_204_NO_CONTENT, dependencies=[OriginCheck]
)
def login(password: Annotated[str, Form()], response: Response) -> None:
    if not security.password_matches(password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Mot de passe incorrect"
        )
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        security.create_session_token(),
        max_age=settings.SESSION_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[OriginCheck]
)
def logout(response: Response) -> None:
    response.delete_cookie(settings.SESSION_COOKIE_NAME)


@router.get("/me", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Authenticated])
def me() -> None:
    """Probe of the session: 204 when logged in, 401 otherwise."""
