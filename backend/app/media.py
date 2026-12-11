from typing import Any

import httpx

from app.config import Settings


class PexelsImageProvider:
    """Finds licensed stock-photo candidates for storyboard scenes."""

    endpoint = "https://api.pexels.com/v1/search"
    license_url = "https://www.pexels.com/license/"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.pexels_api_key

    @staticmethod
    def _asset_from_photo(scene_number: int, photo: dict[str, Any]) -> dict[str, Any]:
        sources = photo.get("src") or {}
        image_url = sources.get("large2x") or sources.get("large") or sources.get("original")
        if not image_url:
            raise ValueError("Pexels photo did not include a usable image URL.")
        return {
            "scene_number": scene_number,
            "provider": "pexels",
            "provider_asset_id": str(photo.get("id", "")),
            "photographer": photo.get("photographer", "Unknown"),
            "source_url": photo.get("url", ""),
            "image_url": image_url,
            "width": photo.get("width"),
            "height": photo.get("height"),
            "alt": photo.get("alt") or "",
            "license_url": PexelsImageProvider.license_url,
        }

    async def search_scene_image(
        self, scene_number: int, query: str, aspect_ratio: str
    ) -> dict[str, Any] | None:
        if not self.api_key:
            raise RuntimeError("PEXELS_API_KEY belum dikonfigurasi.")
        orientation = "portrait" if aspect_ratio == "9:16" else "landscape"
        if aspect_ratio == "1:1":
            orientation = "square"

        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
            response = await client.get(
                self.endpoint,
                headers={"Authorization": self.api_key},
                params={
                    "query": query[:240],
                    "orientation": orientation,
                    "per_page": 1,
                    "page": 1,
                },
            )
            response.raise_for_status()
        photos = response.json().get("photos", [])
        if not photos:
            return None
        return self._asset_from_photo(scene_number, photos[0])

    async def create_scene_assets(
        self, plan: dict[str, Any], aspect_ratio: str
    ) -> list[dict[str, Any]]:
        assets: list[dict[str, Any]] = []
        for scene in plan.get("scenes", []):
            asset = await self.search_scene_image(
                int(scene["scene_number"]),
                str(scene["visual_prompt"]),
                aspect_ratio,
            )
            if asset:
                assets.append(asset)
        return assets
