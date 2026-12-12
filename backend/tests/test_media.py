import json

from app.config import Settings
from app.media import ComfyUIImageProvider, build_scene_prompt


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


def test_missing_workflow_has_actionable_error(tmp_path) -> None:
    provider = ComfyUIImageProvider(
        Settings(comfyui_workflow_path=str(tmp_path / "missing.json"))
    )

    try:
        provider.build_workflow("test", "16:9", 1)
    except RuntimeError as exc:
        assert "Workflow ComfyUI" in str(exc)
    else:
        raise AssertionError("Expected missing workflow to fail clearly")
