from __future__ import annotations

import asyncio
import io
import json
import mimetypes
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from PIL import Image, UnidentifiedImageError
from huggingface_hub import InferenceClient

from app.config import Settings


_PLACEHOLDERS = {
    "{{PROMPT}}": None,
    "{{NEGATIVE_PROMPT}}": "text, watermark, logo, blurry, low quality, malformed anatomy",
    "{{WIDTH}}": 1024,
    "{{HEIGHT}}": 1024,
    "{{SEED}}": 0,
    "{{REFERENCE_IMAGE}}": None,
    "{{REFERENCE_WEIGHT}}": 0.7,
}


def _replace_placeholders(value: Any, replacements: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: _replace_placeholders(item, replacements) for key, item in value.items()}
    if isinstance(value, list):
        return [_replace_placeholders(item, replacements) for item in value]
    if isinstance(value, str) and value in replacements:
        return replacements[value]
    return value


def _contains_placeholder(value: Any, placeholder: str) -> bool:
    if isinstance(value, dict):
        return any(_contains_placeholder(item, placeholder) for item in value.values())
    if isinstance(value, list):
        return any(_contains_placeholder(item, placeholder) for item in value)
    return value == placeholder


def validate_image_bytes(content: bytes) -> tuple[int, int]:
    """Decode and verify a generated or reference image."""
    if not content:
        raise ValueError("ComfyUI mengembalikan gambar kosong.")
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.verify()
        with Image.open(io.BytesIO(content)) as image:
            width, height = image.size
            image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("File gambar kosong, rusak, atau tidak valid.") from exc
    if width < 64 or height < 64:
        raise ValueError(f"Resolusi gambar terlalu kecil: {width}x{height}.")
    return width, height


def build_scene_prompt(plan: dict[str, Any], scene: dict[str, Any]) -> str:
    """Apply the same visual bible and style direction to every scene prompt."""
    shared = [
        str(plan.get("visual_bible", "")).strip(),
        f"Consistent visual style: {plan.get('visual_style', '')}.",
        f"Overall tone: {plan.get('tone', '')}.",
    ]
    scene_prompt = str(scene.get("visual_prompt", "")).strip()
    return "\n".join(part for part in [*shared, scene_prompt] if part and part != "Overall tone: .")


class ComfyUIImageProvider:
    """Generates original scene images through a user-hosted ComfyUI API instance."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.comfyui_base_url.rstrip("/")
        self.workflow_path = Path(settings.comfyui_workflow_path).expanduser()
        self.output_dir = Path(settings.media_output_dir).expanduser()
        self.timeout_seconds = settings.comfyui_timeout_seconds
        reference_path = settings.comfyui_character_reference_path.strip()
        self.character_reference_path = Path(reference_path).expanduser() if reference_path else None
        self.character_reference_weight = settings.comfyui_character_reference_weight

    @staticmethod
    def dimensions_for(aspect_ratio: str) -> tuple[int, int]:
        if aspect_ratio == "9:16":
            return 768, 1344
        if aspect_ratio == "16:9":
            return 1344, 768
        return 1024, 1024

    def build_workflow(
        self,
        prompt: str,
        aspect_ratio: str,
        seed: int,
        reference_image: str | None = None,
    ) -> dict[str, Any]:
        if not self.workflow_path.is_file():
            raise RuntimeError(
                f"Workflow ComfyUI tidak ditemukan: {self.workflow_path}. "
                "Atur COMFYUI_WORKFLOW_PATH ke file workflow API."
            )
        try:
            workflow = json.loads(self.workflow_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("File workflow ComfyUI tidak dapat dibaca sebagai JSON.") from exc
        if _contains_placeholder(workflow, "{{REFERENCE_IMAGE}}") and not reference_image:
            raise RuntimeError(
                "Workflow membutuhkan {{REFERENCE_IMAGE}}, tetapi "
                "COMFYUI_CHARACTER_REFERENCE_PATH belum diatur."
            )
        width, height = self.dimensions_for(aspect_ratio)
        replacements = {
            "{{PROMPT}}": prompt,
            "{{NEGATIVE_PROMPT}}": _PLACEHOLDERS["{{NEGATIVE_PROMPT}}"],
            "{{WIDTH}}": width,
            "{{HEIGHT}}": height,
            "{{SEED}}": seed,
            "{{REFERENCE_IMAGE}}": reference_image,
            "{{REFERENCE_WEIGHT}}": self.character_reference_weight,
        }
        return _replace_placeholders(workflow, replacements)

    async def _upload_character_reference(self, client: httpx.AsyncClient) -> str | None:
        if self.character_reference_path is None:
            return None
        path = self.character_reference_path
        if not path.is_file():
            raise RuntimeError(f"Gambar referensi karakter tidak ditemukan: {path}")
        content = path.read_bytes()
        validate_image_bytes(content)
        mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
        response = await client.post(
            f"{self.base_url}/upload/image",
            data={"type": "input", "overwrite": "true"},
            files={"image": (path.name, content, mime_type)},
        )
        response.raise_for_status()
        filename = response.json().get("name")
        if not filename:
            raise RuntimeError("ComfyUI tidak mengembalikan nama file gambar referensi.")
        return str(filename)

    async def _wait_for_image(
        self, client: httpx.AsyncClient, prompt_id: str
    ) -> dict[str, Any]:
        deadline = asyncio.get_running_loop().time() + self.timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            response = await client.get(f"{self.base_url}/history/{prompt_id}")
            response.raise_for_status()
            history = response.json().get(prompt_id, {})
            for node in history.get("outputs", {}).values():
                images = node.get("images") or []
                if images:
                    return images[0]
            await asyncio.sleep(1)
        raise TimeoutError("ComfyUI tidak menyelesaikan generasi gambar sebelum batas waktu.")

    async def create_scene_assets(
        self, job_id: UUID, plan: dict[str, Any], aspect_ratio: str
    ) -> list[dict[str, Any]]:
        if not self.workflow_path.is_file():
            raise RuntimeError(
                "Workflow ComfyUI belum dikonfigurasi. Periksa COMFYUI_WORKFLOW_PATH."
            )
        job_dir = self.output_dir / str(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)
        assets: list[dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0)) as client:
            reference_image = await self._upload_character_reference(client)
            for scene in plan.get("scenes", []):
                scene_number = int(scene["scene_number"])
                prompt = build_scene_prompt(plan, scene)
                workflow = self.build_workflow(
                    prompt,
                    aspect_ratio,
                    seed=scene_number * 104729,
                    reference_image=reference_image,
                )
                queued = await client.post(
                    f"{self.base_url}/prompt", json={"prompt": workflow}
                )
                queued.raise_for_status()
                prompt_id = queued.json().get("prompt_id")
                if not prompt_id:
                    raise RuntimeError("ComfyUI tidak mengembalikan prompt_id.")
                image_info = await self._wait_for_image(client, str(prompt_id))
                filename = Path(str(image_info.get("filename", ""))).name
                subfolder = str(image_info.get("subfolder", ""))
                image_type = str(image_info.get("type", "output"))
                if not filename or filename in {".", ".."}:
                    raise RuntimeError("ComfyUI mengembalikan nama file gambar yang tidak valid.")
                image_response = await client.get(
                    f"{self.base_url}/view",
                    params={
                        "filename": filename,
                        "subfolder": subfolder,
                        "type": image_type,
                    },
                )
                image_response.raise_for_status()
                width, height = validate_image_bytes(image_response.content)
                suffix = Path(filename).suffix.lower()
                if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
                    suffix = ".png"
                local_name = f"scene_{scene_number:03d}{suffix}"
                (job_dir / local_name).write_bytes(image_response.content)
                assets.append(
                    {
                        "scene_number": scene_number,
                        "provider": "comfyui",
                        "provider_asset_id": str(prompt_id),
                        "image_url": f"/media/{job_id}/{local_name}",
                        "prompt": prompt,
                        "width": width,
                        "height": height,
                    }
                )
        return assets


class HuggingFaceImageProvider:
    """Generates original scene images through Hugging Face Inference Providers."""

    def __init__(self, settings: Settings) -> None:
        if not settings.hf_token.strip():
            raise RuntimeError("HF_TOKEN belum diatur untuk provider Hugging Face.")
        self.client = InferenceClient(
            provider="auto",
            api_key=settings.hf_token,
            timeout=settings.comfyui_timeout_seconds,
        )
        self.model = settings.hf_image_model
        self.output_dir = Path(settings.media_output_dir).expanduser()

    async def create_scene_assets(
        self, job_id: UUID, plan: dict[str, Any], aspect_ratio: str
    ) -> list[dict[str, Any]]:
        job_dir = self.output_dir / str(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)
        width, height = ComfyUIImageProvider.dimensions_for(aspect_ratio)
        assets: list[dict[str, Any]] = []
        for scene in plan.get("scenes", []):
            scene_number = int(scene["scene_number"])
            prompt = build_scene_prompt(plan, scene)
            try:
                generated = await asyncio.to_thread(
                    self.client.text_to_image,
                    prompt=prompt,
                    model=self.model,
                    width=width,
                    height=height,
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Hugging Face gagal membuat gambar adegan {scene_number}: {exc}"
                ) from exc
            buffer = io.BytesIO()
            generated.save(buffer, format="PNG")
            content = buffer.getvalue()
            actual_width, actual_height = validate_image_bytes(content)
            local_name = f"scene_{scene_number:03d}.png"
            (job_dir / local_name).write_bytes(content)
            assets.append(
                {
                    "scene_number": scene_number,
                    "provider": "huggingface",
                    "provider_asset_id": f"{self.model}:{scene_number}",
                    "image_url": f"/media/{job_id}/{local_name}",
                    "prompt": prompt,
                    "width": actual_width,
                    "height": actual_height,
                }
            )
        return assets


def get_image_provider(settings: Settings) -> ComfyUIImageProvider | HuggingFaceImageProvider:
    """Select hosted inference when configured; otherwise retain ComfyUI support."""
    provider = settings.image_provider.strip().lower()
    if provider == "huggingface":
        return HuggingFaceImageProvider(settings)
    if provider == "auto":
        if settings.hf_token.strip():
            return HuggingFaceImageProvider(settings)
        raise RuntimeError(
            "IMAGE_PROVIDER=auto tetapi HF_TOKEN kosong. Tambahkan HF_TOKEN "
            "atau pilih IMAGE_PROVIDER=comfyui dengan server ComfyUI yang aktif."
        )
    if provider == "comfyui":
        return ComfyUIImageProvider(settings)
    raise RuntimeError(f"IMAGE_PROVIDER tidak dikenal: {provider}")
