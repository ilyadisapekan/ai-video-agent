# Backend

FastAPI orchestration service for AI Video Agent.

## Run locally

Requirements: Python 3.11+, FFmpeg with libass subtitle support, reachable ComfyUI for image generation, and internet access for Edge TTS.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

Open `/docs` for API documentation and `/api/v1/health` for the health check.

## Automated production flow

1. Create a job with `video_format: "short"` and `aspect_ratio: "9:16"` using `POST /api/v1/jobs`.
2. Start all production stages with `POST /api/v1/jobs/{job_id}/run` (HTTP 202).
3. Poll `GET /api/v1/jobs/{job_id}` and follow `status` and `progress`.
4. When status is `completed`, read `render.video_url` and `render.subtitle_url`.

The automatic route currently supports short-form videos up to 180 seconds. Existing individual planning, asset, and render routes remain available. The route uses FastAPI background tasks, which are convenient for this MVP but are not a durable queue: if the API process stops mid-job, work may be interrupted. A separate persistent worker is a later hardening step.

ComfyUI generates the original still images. FFmpeg applies pan/zoom motion, fades, and burned-in SRT subtitles. Edge TTS creates voiceover from each scene's narration text. Configure `FFMPEG_BINARY` and `TTS_VOICE` in the environment.

The default ComfyUI workflow expects `sd_xl_base_1.0.safetensors`. Configure `COMFYUI_BASE_URL` and `COMFYUI_WORKFLOW_PATH` as needed. Generated media is saved below `MEDIA_OUTPUT_DIR` and served through `/media`.

This endpoint runs rendering in the API process; it is suitable for the current MVP, but long videos should move to a background worker and persistent object storage before production-scale use. Keep API keys in environment variables and never commit `.env`.
