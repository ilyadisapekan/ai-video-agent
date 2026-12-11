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

## Production flow

1. Create a job with `POST /api/v1/jobs`.
2. Generate the storyboard with `POST /api/v1/jobs/{job_id}/plan`.
3. Generate original AI images with `POST /api/v1/jobs/{job_id}/assets`.

Configure `GEMINI_API_KEY` and a reachable ComfyUI API instance using `COMFYUI_BASE_URL`. The default workflow is `workflows/comfyui_sdxl_api.json` and expects the SDXL checkpoint `sd_xl_base_1.0.safetensors` to be installed in ComfyUI.

The ComfyUI workflow template supports `{{PROMPT}}`, `{{NEGATIVE_PROMPT}}`, `{{WIDTH}}`, `{{HEIGHT}}`, and `{{SEED}}`. Generated images are stored under `MEDIA_OUTPUT_DIR` and served through `/media`.

The app no longer uses Pexels or another stock-image source in its production flow. This integration generates still images; motion-video rendering, voice, subtitles, and background workers are separate upcoming stages. Keep API keys in environment variables and never commit `.env`.
