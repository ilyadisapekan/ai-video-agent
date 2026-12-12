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
    image_provider: str = "auto"
    hf_token: str = ""
    hf_image_model: str = "black-forest-labs/FLUX.1-dev"
    comfyui_base_url: str = "http://127.0.0.1:8188"
    comfyui_workflow_path: str = "./workflows/comfyui_sdxl_api.json"
    comfyui_character_reference_path: str = ""
    comfyui_character_reference_weight: float = 0.7
    media_output_dir: str = "./data/generated"
    comfyui_timeout_seconds: int = 240
    ffmpeg_binary: str = "ffmpeg"
    tts_voice: str = "id-ID-GadisNeural"
    default_render_aspect_ratio: str = "9:16"

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_database_directory(self) -> None:
        Path(self.database_path).expanduser().resolve().parent.mkdir(
            parents=True, exist_ok=True
        )
        Path(self.media_output_dir).expanduser().mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
