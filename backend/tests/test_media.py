from app.media import PexelsImageProvider


def test_pexels_photo_is_mapped_with_attribution() -> None:
    asset = PexelsImageProvider._asset_from_photo(
        2,
        {
            "id": 123,
            "photographer": "A Photographer",
            "url": "https://www.pexels.com/photo/example-123/",
            "width": 1080,
            "height": 1920,
            "alt": "Tropical coastline",
            "src": {
                "large": "https://images.pexels.com/photos/example-large.jpeg",
                "large2x": "https://images.pexels.com/photos/example-large2x.jpeg",
            },
        },
    )

    assert asset["scene_number"] == 2
    assert asset["provider"] == "pexels"
    assert asset["photographer"] == "A Photographer"
    assert asset["image_url"].endswith("example-large2x.jpeg")
    assert asset["license_url"] == "https://www.pexels.com/license/"
