from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, status
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import JobRepository
from app.media import ComfyUIImageProvider
from app.planner import GeminiPlanner
from app.renderer import FFmpegRenderer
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
    version="0.4.0",
    description="AI video planning, original visual generation, narration, subtitles, and rendering.",
    lifespan=lifespan,
)
app.mount(
    "/media",
    StaticFiles(directory=str(Path(settings.media_output_dir).expanduser()), check_dir=False),
    name="media",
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


@app.get(settings.api_prefix + "/jobs/{job_id}", response_model=JobResponse, tags=["jobs"])
def get_job(job_id: UUID) -> dict:
    job = get_repository().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    return job



async def _run_short_pipeline(job_id: UUID) -> None:
    repo = get_repository()
    try:
        job = repo.get(job_id)
        if job is None:
            return

        if not job.get("plan"):
            repo.set_pipeline_stage(job_id, "planning", 5)
            plan = await GeminiPlanner(settings).create_plan(job)
            job = repo.save_plan(job_id, plan)
            if job is None:
                raise RuntimeError("Job tidak ditemukan setelah pembuatan storyboard.")

        if not job.get("assets"):
            repo.set_pipeline_stage(job_id, "generating_assets", 20)
            assets = await ComfyUIImageProvider(settings).create_scene_assets(
                job_id, job["plan"], job["aspect_ratio"]
            )
            if not assets:
                raise RuntimeError("ComfyUI tidak menghasilkan gambar untuk adegan mana pun.")
            job = repo.save_assets(job_id, assets)
            if job is None:
                raise RuntimeError("Job tidak ditemukan setelah pembuatan visual.")

        if not job.get("render") or not job["render"].get("video_url"):
            repo.set_pipeline_stage(job_id, "rendering", 45)
            render_result = await FFmpegRenderer(settings).render(job_id, job)
            repo.save_render(job_id, render_result)
    except Exception as exc:  # noqa: BLE001 - persist any unexpected pipeline failure on the job.
        repo.mark_pipeline_failed(job_id, str(exc) or exc.__class__.__name__)


@app.post(
    settings.api_prefix + "/jobs/{job_id}/run",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["production"],
)
def run_short_pipeline(job_id: UUID, background_tasks: BackgroundTasks) -> dict:
    repo = get_repository()
    job = repo.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    if job.get("video_format") != "short":
        raise HTTPException(
            status_code=422,
            detail="Pipeline otomatis saat ini hanya mendukung video pendek (Shorts/Reels/TikTok).",
        )
    if int(job.get("target_duration_seconds") or 0) > 180:
        raise HTTPException(
            status_code=422,
            detail="Durasi pipeline video pendek dibatasi maksimal 180 detik.",
        )
    if job.get("render") and job["render"].get("video_url"):
        return job
    if not repo.start_pipeline(job_id):
        raise HTTPException(
            status_code=409,
            detail="Job sedang diproses atau statusnya belum dapat dijalankan ulang.",
        )
    queued_job = repo.get(job_id)
    background_tasks.add_task(_run_short_pipeline, job_id)
    return queued_job


@app.post(
    settings.api_prefix + "/jobs/{job_id}/plan",
    response_model=JobResponse,
    tags=["production"],
)
async def create_job_plan(job_id: UUID) -> dict:
    repo = get_repository()
    job = repo.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    if job.get("plan"):
        return job

    try:
        plan = await GeminiPlanner(settings).create_plan(job)
        planned_job = repo.save_plan(job_id, plan)
        if planned_job is None:
            raise HTTPException(status_code=404, detail="Video job not found")
        return planned_job
    except RuntimeError as exc:
        repo.mark_plan_failed(job_id, str(exc))
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        repo.mark_plan_failed(job_id, "Gemini API request failed.")
        raise HTTPException(
            status_code=502,
            detail=f"Gemini API returned HTTP {exc.response.status_code}. Check model availability and API key.",
        ) from exc
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        repo.mark_plan_failed(job_id, "Could not connect to Gemini API.")
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi Gemini API.") from exc


@app.post(
    settings.api_prefix + "/jobs/{job_id}/assets",
    response_model=JobResponse,
    tags=["production"],
)
async def create_job_assets(job_id: UUID) -> dict:
    repo = get_repository()
    job = repo.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    if not job.get("plan"):
        raise HTTPException(status_code=409, detail="Generate the storyboard before generating visuals.")
    if job.get("assets"):
        return job

    try:
        assets = await ComfyUIImageProvider(settings).create_scene_assets(
            job_id, job["plan"], job["aspect_ratio"]
        )
        if not assets:
            raise HTTPException(
                status_code=502,
                detail="ComfyUI tidak menghasilkan gambar untuk adegan mana pun.",
            )
        saved_job = repo.save_assets(job_id, assets)
        if saved_job is None:
            raise HTTPException(status_code=404, detail="Video job not found")
        return saved_job
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"ComfyUI API mengembalikan HTTP {exc.response.status_code}.",
        ) from exc
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        raise HTTPException(status_code=502, detail="Tidak dapat terhubung ke ComfyUI.") from exc


@app.post(
    settings.api_prefix + "/jobs/{job_id}/render",
    response_model=JobResponse,
    tags=["production"],
)
async def render_job(job_id: UUID) -> dict:
    repo = get_repository()
    job = repo.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found")
    if not job.get("plan") or not job.get("assets"):
        raise HTTPException(
            status_code=409,
            detail="Generate the storyboard and AI scene images before rendering.",
        )
    if job.get("render") and job["render"].get("video_url"):
        return job

    try:
        render_result = await FFmpegRenderer(settings).render(job_id, job)
        saved_job = repo.save_render(job_id, render_result)
        if saved_job is None:
            raise HTTPException(status_code=404, detail="Video job not found")
        return saved_job
    except RuntimeError as exc:
        repo.mark_render_failed(job_id, str(exc))
        raise HTTPException(status_code=503, detail=str(exc)) from exc
