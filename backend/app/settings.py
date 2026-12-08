from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr


class Settings(BaseSettings):
    database_url: str = "sqlite:///" + str(Path(__file__).resolve().parents[1] / "workspace.db")
    app_env: str = "development"
    submission_url: str = ""
    submission_token: str = ""
    live_jobs_enabled: bool = True
    background_refresh_enabled: bool = True
    career_sources_enabled: bool = True
    personal_ai_key: SecretStr = SecretStr("")
    submission_status_url: str = ""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        extra="ignore",
    )


settings = Settings()
