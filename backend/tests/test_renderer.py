from app.renderer import FFmpegRenderer


def test_render_dimensions_follow_aspect_ratio() -> None:
    assert FFmpegRenderer.dimensions_for("9:16") == (1080, 1920)
    assert FFmpegRenderer.dimensions_for("16:9") == (1920, 1080)
    assert FFmpegRenderer.dimensions_for("1:1") == (1080, 1080)


def test_subtitles_are_timed_sequentially() -> None:
    scenes = [
        {"narration": "Halo semuanya"},
        {"narration": "Selamat datang kembali"},
    ]

    result = FFmpegRenderer.build_srt(scenes, [2.5, 3.0])

    assert "00:00:00,000 --> 00:00:02,500" in result
    assert "Halo semuanya" in result
    assert "00:00:02,500 --> 00:00:05,500" in result
    assert "Selamat datang kembali" in result


def test_subtitle_text_escapes_srt_arrow() -> None:
    result = FFmpegRenderer.build_srt([{"narration": "A --> B"}], [4.0])
    assert "A —> B" in result
