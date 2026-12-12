import hmac
from datetime import UTC, datetime, timedelta

import jwt

from money_tracker_backend.core.config import settings

ALGORITHM = "HS256"
SESSION_SUBJECT = "owner"


def password_matches(candidate: str) -> bool:
    if settings.APP_PASSWORD is None:
        return False
    return hmac.compare_digest(
        candidate.encode(), settings.APP_PASSWORD.get_secret_value().encode()
    )


def create_session_token(now: datetime | None = None) -> str:
    issued_at = now or datetime.now(UTC)
    payload = {
        "sub": SESSION_SUBJECT,
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=settings.SESSION_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY.get_secret_value(), ALGORITHM)


def session_token_is_valid(token: str) -> bool:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY.get_secret_value(), algorithms=[ALGORITHM]
        )
    except jwt.InvalidTokenError:
        return False
    return payload.get("sub") == SESSION_SUBJECT
