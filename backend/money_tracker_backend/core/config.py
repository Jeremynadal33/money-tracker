from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    DATA_DIR: Path = REPO_ROOT / "data"
    REFERENCE_DIR: Path = REPO_ROOT / "reference"
    DATABASE_URL: str = f"sqlite:///{REPO_ROOT / 'data' / 'money_tracker.db'}"

    INTER_GESTION_EMAIL: str | None = None
    INTER_GESTION_PASSWORD: SecretStr | None = None

    MON_PETIT_PLACEMENT_EMAIL: str | None = None
    MON_PETIT_PLACEMENT_PASSWORD: SecretStr | None = None
    MON_PETIT_PLACEMENT_EMAIL_OR: str | None = None
    MON_PETIT_PLACEMENT_PASSWORD_OR: SecretStr | None = None

    model_config = SettingsConfigDict(env_file=".env")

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
