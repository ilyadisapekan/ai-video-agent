import json
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings


class Scene(BaseModel):
    scene_number: int = Field(ge=1)
    duration_seconds: int = Field(ge=1, le=120)
    narration: str
    visual_prompt: str
    on_screen_text: str = ""
    transition: str = "cut"


class ProductionPlan(BaseModel):
    title: str
    logline: str
    target_audience: str
    tone: str
    visual_style: str
    visual_bible: str = ""
    music_direction: str
    scenes: list[Scene] = Field(min_length=1, max_length=60)


class GeminiPlanner:
    """Creates a structured storyboard using the Gemini generateContent API."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def create_plan(self, job: dict[str, Any]) -> dict[str, Any]:
        if not self.settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY belum dikonfigurasi.")

        prompt = f"""
You are an experienced video director and storyboard writer.
Create a production-ready storyboard for this video request.
Return JSON only, matching this exact shape:
{{
  "title": "string",
  "logline": "string",
  "target_audience": "string",
  "tone": "string",
  "visual_style": "string",
  "visual_bible": "string",
  "music_direction": "string",
  "scenes": [
    {{
      "scene_number": 1,
      "duration_seconds": 5,
      "narration": "spoken narration",
      "visual_prompt": "specific visual direction for image/video generation",
      "on_screen_text": "short readable overlay",
      "transition": "cut"
    }}
  ]
}}
Requirements:
- Write all narration and on-screen text in language code: {job["language"]}.
- Video format: {job["video_format"]}; aspect ratio: {job["aspect_ratio"]}.
- Target duration: {job["target_duration_seconds"]} seconds.
- Style: {job["style"]}.
- User brief: {job["prompt"]}
- Divide the timeline into coherent scenes whose durations add up to approximately the target duration.
- The visual_bible must define persistent visual continuity: recurring character identity, age range, face, hair, clothing, accessories, color palette, environment design, and rendering style. If there is no recurring character, define stable environment and visual motifs instead.
- Repeat exact distinctive character traits in every relevant scene visual_prompt; do not redesign the character between scenes.
- Visual prompts must describe subject, action, environment, composition, lighting, and camera movement.
- Avoid copyrighted characters, brands, and imitation of living artists.
- Keep on-screen text concise and readable.
"""
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0)) as client:
            response = await client.post(
                url,
                params={"key": self.settings.gemini_api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.7,
                    },
                },
            )
            response.raise_for_status()
        payload = response.json()
        try:
            raw = payload["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw)
            plan = ProductionPlan.model_validate(parsed)
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
            raise RuntimeError("Gemini mengembalikan storyboard dengan format tidak valid.") from exc
        return plan.model_dump()
