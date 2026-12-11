from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


VideoFormat = Literal["short", "long", "cinematic"]
AspectRatio = Literal["9:16", "16:9", "1:1"]


class JobCreate(BaseModel):
    prompt: str = Field(min_length=8, max_length=4000)
    video_format: VideoFormat = "short"
    aspect_ratio: AspectRatio | None = None
    language: str = Field(default="id", min_length=2, max_length=12)
    target_duration_seconds: int = Field(default=45, ge=5, le=3600)
    style: str = Field(default="cinematic", min_length=2, max_length=80)


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    prompt: str
    video_format: VideoFormat
    aspect_ratio: AspectRatio
    language: str
    target_duration_seconds: int
    style: str
    status: str
    progress: int
    error: str | None = None
    plan: dict | None = None
    assets: list[dict] | None = None
    render: dict | None = None
    created_at: datetime
    updated_at: datetime
