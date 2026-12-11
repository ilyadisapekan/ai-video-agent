# Backend

FastAPI service and orchestration core for AI Video Agent.

## Run locally

From this directory:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

Open `/docs` for interactive API documentation and `/api/v1/health` for the health check. Create a job, call `POST /api/v1/jobs/{job_id}/plan` to generate its storyboard, then call `POST /api/v1/jobs/{job_id}/assets` to find one stock-image candidate per scene. Configure `GEMINI_API_KEY`, `GEMINI_MODEL`, and `PEXELS_API_KEY` in the root `.env` file first.

## Current capabilities

- Health endpoint.
- Validated video-job creation and retrieval.
- SQLite persistence with a repository layer.
- Gemini-powered storyboard planning with validated scene structure and SQLite persistence.
- Pexels stock-image search for storyboard scenes, with photographer, source URL, and license metadata persisted in SQLite.
- Explicit job states; media generation providers and rendering workers are added in later stages.

The API does not claim a video is rendered until a worker actually completes it. Pexels image search requires a free API key from Pexels. Keep API keys in environment variables and never commit `.env`.
