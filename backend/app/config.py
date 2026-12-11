from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Video Agent"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    database_path: str = "./data/ai_video_agent.db"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"
    pexels_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_database_directory(self) -> None:
        Path(self.database_path).expanduser().resolve().parent.mkdir(
            parents=True, exist_ok=True
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
