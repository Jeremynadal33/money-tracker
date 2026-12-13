from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr

from money_tracker_backend.core import security
from money_tracker_backend.core.config import Settings, settings


def test_password_never_matches_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "APP_PASSWORD", None)

    assert not security.password_matches("")


def test_expired_session_token_is_invalid() -> None:
    long_ago = datetime.now(UTC) - timedelta(
        minutes=settings.SESSION_EXPIRE_MINUTES + 1
    )

    assert not security.session_token_is_valid(security.create_session_token(long_ago))


def test_production_requires_the_secrets() -> None:
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(_env_file=None, ENV="prod", APP_PASSWORD=SecretStr("x"))
    with pytest.raises(ValueError, match="APP_PASSWORD"):
        Settings(_env_file=None, ENV="prod", SECRET_KEY=SecretStr("s"))


@pytest.mark.parametrize("blank", ["", "  "])
def test_production_rejects_blank_secrets(blank: str) -> None:
    with pytest.raises(ValueError, match="APP_PASSWORD"):
        Settings(
            _env_file=None,
            ENV="prod",
            SECRET_KEY=SecretStr("s"),
            APP_PASSWORD=SecretStr(blank),
        )
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            _env_file=None,
            ENV="prod",
            SECRET_KEY=SecretStr(blank),
            APP_PASSWORD=SecretStr("x"),
        )


def test_blank_secrets_from_the_environment_count_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_PASSWORD", "")
    monkeypatch.setenv("SECRET_KEY", "")

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(_env_file=None, ENV="prod")
