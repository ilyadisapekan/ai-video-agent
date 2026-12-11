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


def test_job_repository_persists_asset_manifest(tmp_path) -> None:
    repository = JobRepository(str(tmp_path / "assets.sqlite3"))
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
            "status": "planned",
            "progress": 10,
            "error": None,
        }
    )
    assets = [
        {
            "scene_number": 1,
            "provider": "pexels",
            "provider_asset_id": "123",
            "photographer": "A Photographer",
            "source_url": "https://www.pexels.com/photo/example/",
            "image_url": "https://images.pexels.com/example.jpeg",
            "license_url": "https://www.pexels.com/license/",
        }
    ]

    saved = repository.save_assets(job_id, assets)

    assert saved is not None
    assert saved["status"] == "assets_ready"
    assert saved["progress"] == 25
    assert saved["assets"] == assets
