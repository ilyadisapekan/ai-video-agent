from uuid import UUID

from app.config import Settings
from app.database import JobRepository
from app.media import ComfyUIImageProvider
from app.planner import GeminiPlanner
from app.renderer import FFmpegRenderer


async def process_short_pipeline(
    job_id: UUID, repository: JobRepository, settings: Settings
) -> None:
    try:
        job = repository.get(job_id)
        if job is None:
            return

        if not job.get("plan"):
            repository.set_pipeline_stage(job_id, "planning", 5)
            plan = await GeminiPlanner(settings).create_plan(job)
            job = repository.save_plan(job_id, plan)
            if job is None:
                raise RuntimeError("Job tidak ditemukan setelah pembuatan storyboard.")

        if not job.get("assets"):
            repository.set_pipeline_stage(job_id, "generating_assets", 20)
            assets = await ComfyUIImageProvider(settings).create_scene_assets(
                job_id, job["plan"], job["aspect_ratio"]
            )
            if not assets:
                raise RuntimeError("ComfyUI tidak menghasilkan gambar untuk adegan mana pun.")
            job = repository.save_assets(job_id, assets)
            if job is None:
                raise RuntimeError("Job tidak ditemukan setelah pembuatan visual.")

        if not job.get("render") or not job["render"].get("video_url"):
            repository.set_pipeline_stage(job_id, "rendering", 45)
            render_result = await FFmpegRenderer(settings).render(job_id, job)
            repository.save_render(job_id, render_result)
    except Exception as exc:  # noqa: BLE001 - persist any unexpected pipeline failure.
        repository.mark_pipeline_failed(job_id, str(exc) or exc.__class__.__name__)
