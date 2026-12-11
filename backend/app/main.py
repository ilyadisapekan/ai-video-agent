from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, status

from app.config import get_settings
from app.database import JobRepository
from app.schemas import JobCreate, JobResponse


settings = get_settings()
repository: JobRepository | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global repository
    settings.ensure_database_directory()
    repository = JobRepository(settings.database_path)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API foundation for automated short-form, long-form, and cinematic video production.",
    lifespan=lifespan,
)


def get_repository() -> JobRepository:
    if repository is None:
        raise HTTPException(status_code=503, detail="Database is not initialized")
    return repository


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"name": settings.app_name, "status": "running", "docs": "/docs"}


@app.get(f"{settings.api_prefix}/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai-video-agent-api"}


@app.post(
    f"{settings.api_prefix}/jobs",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["jobs"],
)
def create_job(payload: JobCreate) -> dict:
    aspect_ratio = payload.aspect_ratio or (
        "9:16" if payload.video_format == "short" else "16:9"
    )
    job = {
        "id": str(uuid4()),
        "prompt": payload.prompt,
        "video_format": payload.video_format,
        "aspect_ratio": aspect_ratio,
        "language": payload.language,
        "target_duration_seconds": payload.target_duration_seconds,
        "style": payload.style,
        "status": "queued",
        "progress": 0,
        "error": None,
    }
    return get_repository().create(job)


@app.get(f"{settings.api_prefix}/jobs", response_model=list[JobResponse], tags=["jobs"])
def list_jobs(limit: int = Query(default=20, ge=1, le=100)) -> list[dict]:
    return get_repository().list(limit)


@app.get(f"{settings.api_prefix}/jobs/{job_id}", response_model=JobResponse, tags=["jobs"])
def get_job(job_id: UUID) -> dict:
    job = get_repository().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    return job
