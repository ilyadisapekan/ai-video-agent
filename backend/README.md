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

Open `/docs` for interactive API documentation and `/api/v1/health` for the health check.

## Current capabilities

- Health endpoint.
- Validated video-job creation and retrieval.
- SQLite persistence with a repository layer.
- Explicit job states; generation providers and rendering workers are added in later stages.

The API does not claim a video is rendered until a worker actually completes it. Keep API keys in environment variables and never commit `.env`.
