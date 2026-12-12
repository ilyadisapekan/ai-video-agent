import json
from io import BytesIO

import pytest
from PIL import Image

from app.config import Settings
from app.media import (
    ComfyUIImageProvider,
    HuggingFaceImageProvider,
    get_image_provider,
    build_scene_prompt,
    validate_image_bytes,
)


def test_dimensions_follow_video_aspect_ratio(tmp_path) -> None:
    provider = ComfyUIImageProvider(
        Settings(comfyui_workflow_path=str(tmp_path / "workflow.json"))
    )

    assert provider.dimensions_for("9:16") == (768, 1344)
    assert provider.dimensions_for("16:9") == (1344, 768)
    assert provider.dimensions_for("1:1") == (1024, 1024)


def test_workflow_replaces_prompt_and_dimensions(tmp_path) -> None:
    workflow_path = tmp_path / "workflow.json"
    workflow_path.write_text(
        json.dumps(
            {
                "1": {"inputs": {"text": "{{PROMPT}}"}},
                "2": {
                    "inputs": {
                        "width": "{{WIDTH}}",
                        "height": "{{HEIGHT}}",
                        "seed": "{{SEED}}",
                        "negative": "{{NEGATIVE_PROMPT}}",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    provider = ComfyUIImageProvider(
        Settings(comfyui_workflow_path=str(workflow_path))
    )

    workflow = provider.build_workflow("A cinematic ocean scene", "9:16", 42)

    assert workflow["1"]["inputs"]["text"] == "A cinematic ocean scene"
    assert workflow["2"]["inputs"]["width"] == 768
    assert workflow["2"]["inputs"]["height"] == 1344
    assert workflow["2"]["inputs"]["seed"] == 42
    assert "watermark" in workflow["2"]["inputs"]["negative"]


def test_character_reference_placeholders_are_injected(tmp_path) -> None:
    workflow_path = tmp_path / "ipadapter.json"
    workflow_path.write_text(
        json.dumps(
            {
                "reference": {
                    "inputs": {
                        "image": "{{REFERENCE_IMAGE}}",
                        "weight": "{{REFERENCE_WEIGHT}}",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    provider = ComfyUIImageProvider(
        Settings(
            comfyui_workflow_path=str(workflow_path),
            comfyui_character_reference_weight=0.82,
        )
    )

    workflow = provider.build_workflow(
        "A character in a forest", "9:16", 7, reference_image="character_ref.png"
    )

    assert workflow["reference"]["inputs"]["image"] == "character_ref.png"
    assert workflow["reference"]["inputs"]["weight"] == 0.82


def test_reference_workflow_requires_reference_path_value(tmp_path) -> None:
    workflow_path = tmp_path / "ipadapter.json"
    workflow_path.write_text(
        json.dumps({"load": {"inputs": {"image": "{{REFERENCE_IMAGE}}"}}}),
        encoding="utf-8",
    )
    provider = ComfyUIImageProvider(
        Settings(comfyui_workflow_path=str(workflow_path))
    )

    with pytest.raises(RuntimeError, match="COMFYUI_CHARACTER_REFERENCE_PATH"):
        provider.build_workflow("prompt", "9:16", 1)


def test_shared_visual_bible_is_applied_to_every_scene() -> None:
    plan = {
        "visual_bible": "Same young woman, short black hair, red scarf.",
        "visual_style": "stylized 3D animation",
        "tone": "hopeful",
    }
    first = build_scene_prompt(plan, {"visual_prompt": "She walks through a forest."})
    second = build_scene_prompt(plan, {"visual_prompt": "She looks at the sunrise."})

    assert "short black hair, red scarf" in first
    assert "short black hair, red scarf" in second
    assert "stylized 3D animation" in first
    assert "She walks through a forest." in first
    assert "She looks at the sunrise." in second


def test_validate_image_bytes_returns_actual_dimensions() -> None:
    buffer = BytesIO()
    Image.new("RGB", (128, 96)).save(buffer, format="PNG")

    assert validate_image_bytes(buffer.getvalue()) == (128, 96)


@pytest.mark.parametrize("content", [b"", b"not an image"])
def test_validate_image_bytes_rejects_invalid_content(content: bytes) -> None:
    with pytest.raises(ValueError):
        validate_image_bytes(content)


def test_validate_image_bytes_rejects_tiny_images() -> None:
    buffer = BytesIO()
    Image.new("RGB", (16, 16)).save(buffer, format="PNG")

    with pytest.raises(ValueError, match="Resolusi gambar terlalu kecil"):
        validate_image_bytes(buffer.getvalue())


def test_missing_workflow_has_actionable_error(tmp_path) -> None:
    provider = ComfyUIImageProvider(
        Settings(comfyui_workflow_path=str(tmp_path / "missing.json"))
    )

    with pytest.raises(RuntimeError, match="Workflow ComfyUI"):
        provider.build_workflow("test", "16:9", 1)



def test_auto_provider_uses_huggingface_when_token_is_configured() -> None:
    settings = Settings(hf_token="hf_test_token")
    provider = get_image_provider(settings)
    assert isinstance(provider, HuggingFaceImageProvider)


def test_auto_provider_fails_clearly_when_no_hosted_token() -> None:
    settings = Settings(hf_token="")
    with pytest.raises(RuntimeError, match="HF_TOKEN kosong"):
        get_image_provider(settings)


def test_comfyui_provider_must_be_selected_explicitly(tmp_path) -> None:
    settings = Settings(
        image_provider="comfyui",
        comfyui_workflow_path=str(tmp_path / "workflow.json"),
    )
    provider = get_image_provider(settings)
    assert isinstance(provider, ComfyUIImageProvider)


def test_explicit_huggingface_provider_requires_token() -> None:
    settings = Settings(image_provider="huggingface", hf_token="")
    with pytest.raises(RuntimeError, match="HF_TOKEN"):
        get_image_provider(settings)
