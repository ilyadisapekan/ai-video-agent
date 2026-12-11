# AI Video Agent

An automated production system for short-form social videos, long-form YouTube videos, and cinematic AI-assisted videos.

## Project status

**Phase 3 — Media asset sourcing foundation**

- FastAPI application and interactive API docs.
- SQLite-backed video job records and persisted production plans.
- Validated job creation, listing, retrieval, and storyboard generation.
- Gemini planner adapter with configurable model and server-side API key.
- Pexels image provider that searches a scene-specific stock-image candidate and stores photographer, source, and license metadata.
- SQLite persistence for media asset manifests.
- Environment-based configuration; secrets are not stored in Git.
- API, planner-schema, and persistence tests plus continuous integration.

The API can now turn a queued brief into a structured storyboard and search Pexels for one stock-image candidate per scene when valid API keys are configured. This is asset sourcing, not finished video generation: it still does **not** synthesize narration, generate motion video, or render MP4 files. Durable background workers, voice, subtitles, FFmpeg rendering, and the web dashboard remain subsequent phases.

## Repository layout

```text
backend/
  app/
    config.py       # environment settings
    database.py     # SQLite persistence
    main.py         # FastAPI routes
    media.py        # Pexels stock-image provider
    schemas.py      # request and response contracts
  tests/
.env.example
```

## Run the backend

Requirements: Python 3.11 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

Health check: http://127.0.0.1:8000/api/v1/health

Create a job with `POST /api/v1/jobs`, then generate its storyboard with `POST /api/v1/jobs/{job_id}/plan`. The returned job includes a persisted `plan` with scenes, narration, visual prompts, and on-screen text. After planning, the assets endpoint searches Pexels and returns a persisted `assets` manifest with image URL, photographer attribution, source page, and license reference.

## Initial API

- `GET /api/v1/health`
- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/plan`
- `POST /api/v1/jobs/{job_id}/assets`

Never commit real API keys, access tokens, or local database files.
