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


def test_scene_timing_preserves_target_duration_with_crossfades() -> None:
    source, display, overlap = FFmpegRenderer.scene_timing([5, 5, 5], 30)

    assert overlap == FFmpegRenderer.TRANSITION_SECONDS
    assert round(sum(source) - overlap * 2, 6) == 30
    assert round(sum(display), 6) == 30
    assert all(value > overlap for value in source)


def test_scene_timing_handles_single_scene_without_transition() -> None:
    source, display, overlap = FFmpegRenderer.scene_timing([12], 45)

    assert source == [45.0]
    assert display == [45.0]
    assert overlap == 0.0


def test_short_scene_duration_uses_safe_transition_overlap() -> None:
    source, display, overlap = FFmpegRenderer.scene_timing([1, 1, 1, 1, 1], 5)

    assert overlap < min(source)
    assert round(sum(source) - overlap * 4, 6) == 5
    assert round(sum(display), 6) == 5


def test_camera_motion_cycles_through_distinct_patterns() -> None:
    patterns = [FFmpegRenderer.camera_motion(index, 100) for index in range(4)]

    assert len(set(patterns)) == 4
    assert FFmpegRenderer.camera_motion(4, 100) == patterns[0]
    assert 'd-1' not in ' '.join(patterns[0])


def test_camera_motion_scales_to_requested_frame_count() -> None:
    short = FFmpegRenderer.camera_motion(0, 25)[0]
    long = FFmpegRenderer.camera_motion(0, 100)[0]
    assert 'on/24' in short
    assert 'on/99' in long
