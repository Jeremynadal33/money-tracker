from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    DATA_DIR: Path = REPO_ROOT / "data"
    DATABASE_URL: str = f"sqlite:///{REPO_ROOT / 'data' / 'money_tracker.db'}"

    INTER_GESTION_EMAIL: str | None = None
    INTER_GESTION_PASSWORD: SecretStr | None = None

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def bronze_dir(self) -> Path:
        return self.DATA_DIR / "bronze"

    @property
    def inbox_dir(self) -> Path:
        return self.DATA_DIR / "inbox"


settings = Settings()
