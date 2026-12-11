# AI Video Agent

An automated production system for short-form social videos, long-form YouTube videos, and cinematic AI-assisted videos.

## Project status

**Phase 2 — AI planning foundation**

- FastAPI application and interactive API docs.
- SQLite-backed video job records and persisted production plans.
- Validated job creation, listing, retrieval, and storyboard generation.
- Gemini planner adapter with configurable model and server-side API key.
- Environment-based configuration; secrets are not stored in Git.
- API, planner-schema, and persistence tests plus continuous integration.

The API can now turn a queued brief into a structured, scene-by-scene storyboard through Gemini when a valid API key and supported model are configured. It still does **not** generate media assets or render finished MP4 videos. Image/video providers, durable background workers, voice, subtitles, FFmpeg rendering, and the web dashboard remain subsequent phases.

## Repository layout

```text
backend/
  app/
    config.py       # environment settings
    database.py     # SQLite persistence
    main.py         # FastAPI routes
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

Create a job with `POST /api/v1/jobs`, then generate its storyboard with `POST /api/v1/jobs/{job_id}/plan`. The returned job includes a persisted `plan` with scenes, narration, visual prompts, and on-screen text.

## Initial API

- `GET /api/v1/health`
- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/plan`

Never commit real API keys, access tokens, or local database files.
