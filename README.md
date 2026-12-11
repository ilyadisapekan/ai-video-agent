# AI Video Agent

An automated production system for short-form social videos, long-form YouTube videos, and cinematic AI-generated videos.

## Project status

**Phase 4 — Original AI visual generation integration**

- FastAPI application and interactive API docs.
- SQLite-backed video jobs and persisted storyboards.
- Gemini storyboard planner.
- ComfyUI API adapter for generating original images scene by scene.
- Configurable ComfyUI workflow template with prompt, aspect-ratio dimensions, and deterministic scene seed placeholders.
- Generated images are stored locally and served from the API's `/media` path.
- No stock-photo provider is used in the production flow.
- API tests and continuous integration.

This phase generates **still images**, not finished motion video. FFmpeg rendering, motion effects, narration, subtitles, background workers, and the web dashboard remain subsequent phases. A reachable ComfyUI instance and a compatible checkpoint are required for real image generation.

## Architecture

1. Create a video job: `POST /api/v1/jobs`.
2. Generate a storyboard: `POST /api/v1/jobs/{job_id}/plan`.
3. Generate one original image for each scene: `POST /api/v1/jobs/{job_id}/assets`.
4. Retrieve the generated images through the `image_url` values in the job response.

ComfyUI is the image-generation engine. The included workflow uses standard SDXL nodes and expects the checkpoint `sd_xl_base_1.0.safetensors` to be installed in ComfyUI. Edit `backend/workflows/comfyui_sdxl_api.json` to use another installed checkpoint or workflow.

## Configuration

Copy `.env.example` to `.env` and configure:

- `GEMINI_API_KEY`: Gemini API key for storyboard planning.
- `COMFYUI_BASE_URL`: URL reachable by the backend, default `http://127.0.0.1:8188`.
- `COMFYUI_WORKFLOW_PATH`: path to the ComfyUI API-format workflow JSON.
- `MEDIA_OUTPUT_DIR`: local directory for generated image files.
- `COMFYUI_TIMEOUT_SECONDS`: maximum wait for each scene image.

The workflow template recognizes these exact placeholder values: `{{PROMPT}}`, `{{NEGATIVE_PROMPT}}`, `{{WIDTH}}`, `{{HEIGHT}}`, and `{{SEED}}`. Keep those placeholders in the matching workflow inputs when adapting the graph.

The included default workflow uses SDXL and standard ComfyUI nodes. Install the matching SDXL checkpoint in ComfyUI before running it. The backend and ComfyUI must be able to reach one another over the configured network. If the backend runs in a cloud container, `127.0.0.1` refers to that container—not your personal computer—so configure a reachable ComfyUI host instead.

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

## API

- `GET /api/v1/health`
- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{job_id}`
- `POST /api/v1/jobs/{job_id}/plan`
- `POST /api/v1/jobs/{job_id}/assets`
- `GET /media/{job_id}/{filename}`

Never commit real API keys, access tokens, generated media, or local database files.
