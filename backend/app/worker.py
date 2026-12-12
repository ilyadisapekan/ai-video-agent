import asyncio
import logging
import time

from app.config import get_settings
from app.database import JobRepository
from app.pipeline import process_short_pipeline


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("ai_video_agent.worker")


def run_worker(poll_interval: float = 2.0) -> None:
    settings = get_settings()
    settings.ensure_database_directory()
    repository = JobRepository(settings.database_path)

    recovered = repository.recover_interrupted_pipeline_jobs()
    if recovered:
        logger.warning("Re-queued %s interrupted pipeline job(s)", recovered)

    logger.info("Short-form worker started; polling every %.1f seconds", poll_interval)
    while True:
        job_id = repository.claim_next_pipeline_job()
        if job_id is None:
            time.sleep(poll_interval)
            continue

        logger.info("Processing job %s", job_id)
        asyncio.run(process_short_pipeline(job_id, repository, settings))
        job = repository.get(job_id)
        logger.info(
            "Job %s finished with status %s",
            job_id,
            job["status"] if job else "missing",
        )


if __name__ == "__main__":
    run_worker()
