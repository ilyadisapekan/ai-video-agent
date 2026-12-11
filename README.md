# AI Video Agent

An automated production system for short-form social videos, long-form YouTube videos, and cinematic AI-generated videos.

## Project status

**Phase 5 — MP4 rendering, motion effects, subtitles, and narration**

- FastAPI application, SQLite-backed jobs, and Gemini storyboard planner.
- ComfyUI API adapter for original AI-generated scene images; no stock-photo source in the production flow.
- FFmpeg renderer creates MP4 videos with animated pan/zoom, scene fades, and burned-in subtitles.
- Edge TTS creates Indonesian neural narration from each storyboard scene.
- Render metadata and downloadable media URLs are persisted with the video job.
- API tests and continuous integration.

This phase creates a rendered MP4 from completed storyboard images. A reachable ComfyUI instance with a compatible checkpoint is still required for image generation. FFmpeg with libass subtitle support must be installed on the backend host. TTS uses the Edge neural voice service and therefore needs internet access; voice availability and service limits are outside this project's control.

## Production flow

1. Create a job: `POST /api/v1/jobs`.
2. Generate its storyboard: `POST /api/v1/jobs/{job_id}/plan`.
3. Generate original AI images for each scene: `POST /api/v1/jobs/{job_id}/assets`.
4. Render the MP4, narration, and subtitles: `POST /api/v1/jobs/{job_id}/render`.
5. Retrieve the completed job: `GET /api/v1/jobs/{job_id}`. The response contains `render.video_url` and `render.subtitle_url`.

Rendering normalizes storyboard scene durations to the requested job duration. It applies a subtle Ken Burns zoom, fades each scene in and out, and burns narration captions into the video. TTS voice is configurable with `TTS_VOICE` (default `id-ID-GadisNeural`). If no scene has narration text, the renderer creates a silent video with captions from any available on-screen text.

## Configuration

Copy `.env.example` to `.env` and configure:

- `GEMINI_API_KEY`: Gemini API key for storyboard planning.
- `COMFYUI_BASE_URL`: URL reachable by the backend, default `http://127.0.0.1:8188`.
- `COMFYUI_WORKFLOW_PATH`: ComfyUI API-format workflow JSON.
- `MEDIA_OUTPUT_DIR`: local directory for generated images and MP4 files.
- `FFMPEG_BINARY`: FFmpeg executable name or absolute path.
- `TTS_VOICE`: Edge TTS voice, default `id-ID-GadisNeural`.

The default ComfyUI workflow expects `sd_xl_base_1.0.safetensors`. Its placeholders are `{{PROMPT}}`, `{{NEGATIVE_PROMPT}}`, `{{WIDTH}}`, `{{HEIGHT}}`, and `{{SEED}}`. If the backend runs in a cloud container, `127.0.0.1` refers to that container, not your personal computer.

## Run the backend

Requirements: Python 3.11+, FFmpeg with libass subtitle support, a reachable ComfyUI server for image generation, and internet access for Edge TTS.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

## API

- `GET /api/v1/health`
- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/plan`
- `POST /api/v1/jobs/{job_id}/assets`
- `POST /api/v1/jobs/{job_id}/render`
- `GET /media/{job_id}/{filename}`

Never commit API keys, access tokens, generated media, or local database files.
