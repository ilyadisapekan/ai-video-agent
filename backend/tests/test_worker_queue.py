from uuid import uuid4

from app.database import JobRepository


def _new_job() -> dict:
    return {
        "id": str(uuid4()),
        "prompt": "Buat video pendek tentang alam Indonesia",
        "video_format": "short",
        "aspect_ratio": "9:16",
        "language": "id",
        "target_duration_seconds": 30,
        "style": "cinematic",
        "status": "queued",
        "progress": 0,
        "error": None,
    }


def test_pipeline_job_is_claimed_once(tmp_path) -> None:
    repository = JobRepository(str(tmp_path / "jobs.db"))
    job = repository.create(_new_job())
    job_id = uuid4()
    # Queueing uses the UUID from the created record.
    from uuid import UUID

    queued_id = UUID(job["id"])
    assert repository.start_pipeline(queued_id) is True
    assert repository.claim_next_pipeline_job() == queued_id
    assert repository.claim_next_pipeline_job() is None
    assert repository.get(queued_id)["status"] == "pipeline_running"


def test_worker_requeues_interrupted_jobs(tmp_path) -> None:
    repository = JobRepository(str(tmp_path / "jobs.db"))
    job = repository.create(_new_job())
    from uuid import UUID

    job_id = UUID(job["id"])
    assert repository.start_pipeline(job_id) is True
    assert repository.claim_next_pipeline_job() == job_id
    repository.set_pipeline_stage(job_id, "rendering", 45)

    assert repository.recover_interrupted_pipeline_jobs() == 1
    recovered = repository.get(job_id)
    assert recovered["status"] == "pipeline_queued"
    assert recovered["progress"] == 1
    assert repository.claim_next_pipeline_job() == job_id
