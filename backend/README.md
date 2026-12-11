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

1. Create a job: `POST /api/v1/jobs`.
2. Generate the storyboard: `POST /api/v1/jobs/{job_id}/plan`.
3. Generate original scene images: `POST /api/v1/jobs/{job_id}/assets`.
4. Render the finished MP4: `POST /api/v1/jobs/{job_id}/render`.
5. Read the job: `GET /api/v1/jobs/{job_id}`; its `render` object contains the MP4 and subtitle URLs.

ComfyUI generates the original still images. FFmpeg applies pan/zoom motion, fades, and burned-in SRT subtitles. Edge TTS creates voiceover from each scene's narration text. Configure `FFMPEG_BINARY` and `TTS_VOICE` in the environment.

The default ComfyUI workflow expects `sd_xl_base_1.0.safetensors`. Configure `COMFYUI_BASE_URL` and `COMFYUI_WORKFLOW_PATH` as needed. Generated media is saved below `MEDIA_OUTPUT_DIR` and served through `/media`.

This endpoint runs rendering in the API process; it is suitable for the current MVP, but long videos should move to a background worker and persistent object storage before production-scale use. Keep API keys in environment variables and never commit `.env`.
