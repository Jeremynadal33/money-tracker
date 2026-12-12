import pytest
from pydantic import SecretStr

from money_tracker_backend.core.config import Settings


@pytest.fixture(autouse=True)
def without_real_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    for suffix in ("EMAIL", "PASSWORD", "EMAIL_OR", "PASSWORD_OR"):
        monkeypatch.delenv(f"MON_PETIT_PLACEMENT_{suffix}", raising=False)


def test_mon_petit_placement_logins_keep_complete_pairs_only() -> None:
    settings = Settings(
        _env_file=None,
        MON_PETIT_PLACEMENT_EMAIL="a@example.com",
        MON_PETIT_PLACEMENT_PASSWORD=SecretStr("a"),
        MON_PETIT_PLACEMENT_EMAIL_OR="b@example.com",
    )

    assert [email for email, _ in settings.mon_petit_placement_logins] == [
        "a@example.com"
    ]


def test_mon_petit_placement_logins_include_the_second_login() -> None:
    settings = Settings(
        _env_file=None,
        MON_PETIT_PLACEMENT_EMAIL="a@example.com",
        MON_PETIT_PLACEMENT_PASSWORD=SecretStr("a"),
        MON_PETIT_PLACEMENT_EMAIL_OR="b@example.com",
        MON_PETIT_PLACEMENT_PASSWORD_OR=SecretStr("b"),
    )

    assert [email for email, _ in settings.mon_petit_placement_logins] == [
        "a@example.com",
        "b@example.com",
    ]
