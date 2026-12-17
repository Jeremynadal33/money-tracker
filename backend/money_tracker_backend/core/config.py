from pathlib import Path

from pydantic import SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SECRET_KEY = "dev-only-secret-key-never-use-in-production"


class Settings(BaseSettings):
    DATA_DIR: Path = REPO_ROOT / "data"
    REFERENCE_DIR: Path = REPO_ROOT / "reference"
    DATABASE_URL: str = f"sqlite:///{REPO_ROOT / 'data' / 'money_tracker.db'}"

    INTER_GESTION_EMAIL: str | None = None
    INTER_GESTION_PASSWORD: SecretStr | None = None

    ARKEA_REIM_EMAIL: str | None = None
    ARKEA_REIM_PASSWORD: SecretStr | None = None

    MON_PETIT_PLACEMENT_EMAIL: str | None = None
    MON_PETIT_PLACEMENT_PASSWORD: SecretStr | None = None
    MON_PETIT_PLACEMENT_EMAIL_OR: str | None = None
    MON_PETIT_PLACEMENT_PASSWORD_OR: SecretStr | None = None

    ENV: str = "dev"
    # Directory of the built frontend; when unset, only the API is served
    STATIC_DIR: Path | None = None
    API_V1_STR: str = "/api/v1"

    # The only credential of the app: there is a single owner, hence no user table
    APP_PASSWORD: SecretStr | None = None
    SECRET_KEY: SecretStr = SecretStr(DEFAULT_SECRET_KEY)
    SESSION_EXPIRE_MINUTES: int = 60 * 24 * 30
    SESSION_COOKIE_NAME: str = "session"
    # Secure cookies are only sent over https; the app is served over plain http on the LAN
    COOKIE_SECURE: bool = False
    # Extra origins allowed to call state-changing endpoints, besides the request host
    ALLOWED_ORIGINS: list[str] = []

    SCHEDULER_ENABLED: bool = False
    # Local hour of the daily refresh of the sources that can be fetched
    SCHEDULER_HOUR: int = 6

    model_config = SettingsConfigDict(env_file=".env")

    # A deployment writes `VAR=` for a secret it lacks: blank must count as unset,
    # otherwise an empty APP_PASSWORD would let anyone log in with an empty password
    @field_validator("APP_PASSWORD", "SECRET_KEY", mode="before")
    @classmethod
    def _blank_secret_is_unset(cls, value: object, info: ValidationInfo) -> object:
        raw = value.get_secret_value() if isinstance(value, SecretStr) else value
        if isinstance(raw, str) and not raw.strip():
            return DEFAULT_SECRET_KEY if info.field_name == "SECRET_KEY" else None
        return value

    @model_validator(mode="after")
    def _require_secrets_outside_dev(self) -> "Settings":
        if self.ENV == "dev":
            return self
        if self.SECRET_KEY.get_secret_value() == DEFAULT_SECRET_KEY:
            raise ValueError("SECRET_KEY must be set when ENV is not 'dev'")
        if self.APP_PASSWORD is None:
            raise ValueError("APP_PASSWORD must be set when ENV is not 'dev'")
        return self

    @property
    def bronze_dir(self) -> Path:
        return self.DATA_DIR / "bronze"

    @property
    def mon_petit_placement_logins(self) -> list[tuple[str, SecretStr]]:
        """Each login gives access to its own investment accounts."""
        pairs = [
            (self.MON_PETIT_PLACEMENT_EMAIL, self.MON_PETIT_PLACEMENT_PASSWORD),
            (self.MON_PETIT_PLACEMENT_EMAIL_OR, self.MON_PETIT_PLACEMENT_PASSWORD_OR),
        ]
        return [(email, password) for email, password in pairs if email and password]

    @property
    def inbox_dir(self) -> Path:
        return self.DATA_DIR / "inbox"


settings = Settings()
