from uuid import uuid4

from app.database import JobRepository
from app.planner import ProductionPlan


def test_plan_schema_accepts_storyboard() -> None:
    plan = ProductionPlan.model_validate(
        {
            "title": "Pesona Nusantara",
            "logline": "Perjalanan singkat melintasi alam Indonesia.",
            "target_audience": "Penonton umum",
            "tone": "Inspiratif",
            "visual_style": "Cinematic travel",
            "music_direction": "Orkestra ringan",
            "scenes": [
                {
                    "scene_number": 1,
                    "duration_seconds": 5,
                    "narration": "Indonesia menyimpan keindahan.",
                    "visual_prompt": "Aerial view of tropical coastline at sunrise.",
                    "on_screen_text": "INDONESIA",
                    "transition": "fade",
                }
            ],
        }
    )
    assert plan.scenes[0].duration_seconds == 5


def test_job_repository_persists_plan(tmp_path) -> None:
    repository = JobRepository(str(tmp_path / "jobs.sqlite3"))
    job_id = uuid4()
    repository.create(
        {
            "id": str(job_id),
            "prompt": "Buat video wisata Indonesia",
            "video_format": "short",
            "aspect_ratio": "9:16",
            "language": "id",
            "target_duration_seconds": 30,
            "style": "cinematic",
            "status": "queued",
            "progress": 0,
            "error": None,
        }
    )
    plan = {
        "title": "Wisata Indonesia",
        "logline": "Perjalanan visual.",
        "target_audience": "Umum",
        "tone": "Inspiratif",
        "visual_style": "Cinematic",
        "music_direction": "Ambient",
        "scenes": [],
    }
    saved = repository.save_plan(job_id, plan)
    assert saved is not None
    assert saved["status"] == "planned"
    assert saved["plan"]["title"] == "Wisata Indonesia"
