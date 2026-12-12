# Backend

FastAPI orchestration service for AI Video Agent.

## Run locally

Requirements: Python 3.11+, FFmpeg with libass subtitle support, Gemini API access, and internet access for Edge TTS. Image generation can use hosted Hugging Face Inference Providers or a reachable ComfyUI instance.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -e ".[dev]"
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

Open `/` for the browser-based AI Video Agent Studio, `/docs` for API documentation, and `/api/v1/health` for the health check.

## Automated production flow

1. Create a job with `video_format: "short"` and `aspect_ratio: "9:16"` using `POST /api/v1/jobs`.
2. Start all production stages with `POST /api/v1/jobs/{job_id}/run` (HTTP 202).
3. Poll `GET /api/v1/jobs/{job_id}` and follow `status` and `progress`.
4. When status is `completed`, read `render.video_url` and `render.subtitle_url`.

The automatic route currently supports short-form videos up to 180 seconds. Existing individual planning, asset, and render routes remain available. The API writes work to a durable SQLite queue. Start one worker process separately with `python -m app.worker` from this `backend` directory. The API and worker must share the same `DATABASE_PATH` and `MEDIA_OUTPUT_DIR`.

ComfyUI generates original still images. Downloaded images are decoded and validated before saving. FFmpeg applies varied Ken Burns-style camera moves, brief fades through black between scenes, and burned-in subtitles. Scene durations are normalized so the final video remains at the requested duration. Crossfade is deferred until it can be validated against the target FFmpeg runtime. Edge TTS creates voiceover from scene narration. Configure `FFMPEG_BINARY` and `TTS_VOICE` in the environment.


### Hosted image generation (no local ComfyUI required)

Set `IMAGE_PROVIDER=huggingface` and provide `HF_TOKEN` to generate original scene images through Hugging Face Inference Providers. The default model is `black-forest-labs/FLUX.1-dev`; change `HF_IMAGE_MODEL` to another text-to-image model available to your Hugging Face account. With `IMAGE_PROVIDER=auto` (the default), the backend selects Hugging Face when `HF_TOKEN` is present and otherwise uses ComfyUI. Set `IMAGE_PROVIDER=comfyui` to force the local ComfyUI route.

This removes the requirement to install a GPU and ComfyUI on the user's computer, but it does **not** guarantee free generation. Hugging Face's current pricing page says free accounts have no included Inference Providers credits; paid credits may be required. The application does not purchase credits or enable billing. Check your Hugging Face billing and model/provider availability before running generation. Store `HF_TOKEN` as a deployment secret; never commit it.

### Optional character reference

Set `COMFYUI_CHARACTER_REFERENCE_PATH` to a local image file accessible to the backend. The provider validates it and uploads it to ComfyUI's `/upload/image` endpoint once per job. Set `COMFYUI_CHARACTER_REFERENCE_WEIGHT` between 0 and 1 to control the strength value injected into a custom workflow.

For the reference to affect generated images, the selected ComfyUI API workflow must contain an IP-Adapter (or compatible image-conditioning) graph and use the placeholders `{{REFERENCE_IMAGE}}` and `{{REFERENCE_WEIGHT}}` in the appropriate node inputs. The standard SDXL workflow does not use these placeholders and therefore remains text-only. Install the matching custom nodes and model files in ComfyUI yourself; availability and compatibility are runtime-specific. Do not expect a reference image to change generation unless the workflow actually connects it to the sampler's model conditioning.

The default ComfyUI workflow expects `sd_xl_base_1.0.safetensors`. Configure `COMFYUI_BASE_URL` and `COMFYUI_WORKFLOW_PATH` as needed. Generated media is saved below `MEDIA_OUTPUT_DIR` and served through `/media`.

The worker re-queues interrupted stages on startup. This is an at-least-once MVP: if a process stops during an external image, TTS, or render request, that stage may be repeated. Run exactly one worker instance; distributed leases and multi-worker coordination are not implemented. SQLite and local media storage must be on a persistent shared volume. For production-scale deployment, move media to object storage and add worker leases/monitoring. Keep API keys in environment variables and never commit `.env`.


## Container deployment

Build and run the API and its single background worker in one container:

```bash
docker build -t ai-video-agent .
docker run --rm -p 8000:8000 \
  -v ai-video-agent-data:/data \
  -e GEMINI_API_KEY=your_gemini_key \
  -e IMAGE_PROVIDER=huggingface \
  -e HF_TOKEN=your_huggingface_token \
  ai-video-agent
```

Then open `http://localhost:8000`. The named volume is required: without persistent storage, the SQLite queue and generated MP4 files can be lost when the container is replaced. Configure the platform to attach a persistent volume at `/data`. Do not place API keys in the image or commit them to Git.

The application code and container are deployable, but actual AI generation requires valid Gemini and image-provider credentials. Hugging Face Inference Providers may charge for image generation; this project does not bypass provider billing or create free GPU capacity.
