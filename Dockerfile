FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/ai_video_agent.db \
    MEDIA_OUTPUT_DIR=/data/generated \
    FFMPEG_BINARY=ffmpeg

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fonts-dejavu-core libass9 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/pyproject.toml ./pyproject.toml
COPY backend/README.md ./README.md
COPY backend/app ./app
COPY backend/workflows ./workflows
RUN pip install --no-cache-dir .

RUN mkdir -p /data/generated
EXPOSE 8000
CMD ["sh", "-c", "python -m app.worker & exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
