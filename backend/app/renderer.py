from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Any
from uuid import UUID

import edge_tts

from app.config import Settings


class FFmpegRenderer:
    """Turns generated scene stills into a subtitled MP4 with camera motion and transitions."""

    TRANSITION_SECONDS = 0.35

    def __init__(self, settings: Settings) -> None:
        self.output_dir = Path(settings.media_output_dir).expanduser()
        self.ffmpeg_bin = settings.ffmpeg_binary
        self.voice = settings.tts_voice
        self.width, self.height = self.dimensions_for(settings.default_render_aspect_ratio)
        self.fps = 25

    @staticmethod
    def dimensions_for(aspect_ratio: str) -> tuple[int, int]:
        if aspect_ratio == "9:16":
            return 1080, 1920
        if aspect_ratio == "1:1":
            return 1080, 1080
        return 1920, 1080

    @staticmethod
    def _timestamp(seconds: float) -> str:
        milliseconds = round(seconds * 1000)
        hours, remainder = divmod(milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        whole_seconds, millis = divmod(remainder, 1000)
        return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"

    @classmethod
    def build_srt(cls, scenes: list[dict[str, Any]], durations: list[float]) -> str:
        entries: list[str] = []
        cursor = 0.0
        for index, (scene, duration) in enumerate(zip(scenes, durations, strict=True), start=1):
            caption = str(scene.get("narration") or scene.get("on_screen_text") or "").strip()
            if caption:
                entries.extend(
                    [
                        str(index),
                        f"{cls._timestamp(cursor)} --> {cls._timestamp(cursor + duration)}",
                        caption.replace("-->", "—>"),
                        "",
                    ]
                )
            cursor += duration
        return "\n".join(entries)

    @classmethod
    def scene_timing(
        cls, raw_durations: list[int], target_seconds: int
    ) -> tuple[list[float], list[float], float]:
        """Return source clip lengths, subtitle display lengths, and overlap duration."""
        if not raw_durations:
            raise ValueError("Minimal satu adegan diperlukan untuk menghitung durasi.")
        total_raw = sum(max(1, value) for value in raw_durations)
        base = [target_seconds * max(1, value) / total_raw for value in raw_durations]
        if len(base) == 1:
            return [float(target_seconds)], [float(target_seconds)], 0.0
        overlap = min(cls.TRANSITION_SECONDS, min(base) * 0.4)
        extended_total = target_seconds + overlap * (len(base) - 1)
        source_durations = [extended_total * value / target_seconds for value in base]
        source_durations[-1] = extended_total - sum(source_durations[:-1])
        display_durations = [
            source_durations[index] - (overlap if index < len(base) - 1 else 0.0)
            for index in range(len(base))
        ]
        display_durations[-1] = target_seconds - sum(display_durations[:-1])
        return source_durations, display_durations, overlap

    @staticmethod
    def camera_motion(index: int, frames: int) -> tuple[str, str, str]:
        """Cycle through restrained zoom and pan patterns over the actual frame count."""
        progress = f"on/{max(1, frames - 1)}"
        motions = [
            (
                f"min(1+0.12*({progress}),1.12)",
                "iw/2-(iw/zoom/2)",
                "ih/2-(ih/zoom/2)",
            ),
            (
                "if(eq(on,0),1.12,max(1.0,zoom-0.0007))",
                f"(iw-iw/zoom)*({progress})",
                "ih/2-(ih/zoom/2)",
            ),
            (
                f"min(1+0.10*({progress}),1.10)",
                f"(iw-iw/zoom)*(1-({progress}))",
                f"(ih-ih/zoom)*({progress})",
            ),
            (
                f"min(1+0.10*({progress}),1.10)",
                f"(iw-iw/zoom)*({progress})",
                f"(ih-ih/zoom)*(1-({progress}))",
            ),
        ]
        return motions[index % len(motions)]

    @staticmethod
    def _run(command: list[str]) -> None:
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except FileNotFoundError as exc:
            raise RuntimeError(
                "FFmpeg tidak ditemukan. Instal FFmpeg dan pastikan executable tersedia di PATH."
            ) from exc
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or "FFmpeg gagal tanpa detail.")[-2500:]
            raise RuntimeError(f"Proses FFmpeg gagal: {detail}") from exc

    async def _create_narration(
        self, scenes: list[dict[str, Any]], job_dir: Path
    ) -> Path | None:
        audio_files: list[Path] = []
        for index, scene in enumerate(scenes, start=1):
            narration = str(scene.get("narration") or "").strip()
            if not narration:
                continue
            audio_path = job_dir / f"narration_{index:03d}.mp3"
            try:
                communicate = edge_tts.Communicate(narration, self.voice)
                await communicate.save(str(audio_path))
            except Exception as exc:
                raise RuntimeError(
                    "Gagal membuat narasi TTS. Periksa koneksi internet atau ubah TTS_VOICE."
                ) from exc
            audio_files.append(audio_path)

        if not audio_files:
            return None

        concat_file = job_dir / "narration_concat.txt"
        concat_file.write_text(
            "".join(f"file '{path.name}'\n" for path in audio_files),
            encoding="utf-8",
        )
        combined_audio = job_dir / "narration.mp3"
        self._run(
            [
                self.ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-c:a",
                "libmp3lame",
                str(combined_audio),
            ]
        )
        return combined_audio

    async def render(
        self,
        job_id: UUID,
        job: dict[str, Any],
    ) -> dict[str, Any]:
        plan = job.get("plan") or {}
        scenes = plan.get("scenes") or []
        assets = job.get("assets") or []
        if not scenes or not assets:
            raise RuntimeError("Storyboard dan gambar AI harus tersedia sebelum rendering.")

        asset_by_scene = {int(asset["scene_number"]): asset for asset in assets}
        ordered_scenes = sorted(scenes, key=lambda item: int(item["scene_number"]))
        missing = [
            int(scene["scene_number"])
            for scene in ordered_scenes
            if int(scene["scene_number"]) not in asset_by_scene
        ]
        if missing:
            raise RuntimeError(f"Gambar untuk adegan berikut belum tersedia: {missing}")

        job_dir = self.output_dir / str(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)
        width, height = self.dimensions_for(str(job.get("aspect_ratio", "16:9")))
        target = max(1, int(job.get("target_duration_seconds") or 45))
        raw_durations = [
            max(1, int(scene.get("duration_seconds", 1))) for scene in ordered_scenes
        ]
        source_durations, subtitle_durations, overlap = self.scene_timing(
            raw_durations, target
        )

        image_paths: list[Path] = []
        for scene in ordered_scenes:
            scene_number = int(scene["scene_number"])
            asset = asset_by_scene[scene_number]
            filename = Path(str(asset.get("image_url", ""))).name
            if not filename or filename in {".", ".."}:
                raise RuntimeError(f"Lokasi gambar adegan {scene_number} tidak valid.")
            image_path = (job_dir / filename).resolve()
            if image_path.parent != job_dir.resolve() or not image_path.is_file():
                raise RuntimeError(f"File gambar adegan {scene_number} tidak ditemukan di server.")
            image_paths.append(image_path)

        subtitle_path = job_dir / "subtitles.srt"
        subtitle_path.write_text(
            self.build_srt(ordered_scenes, subtitle_durations),
            encoding="utf-8",
        )
        audio_path = await self._create_narration(ordered_scenes, job_dir)

        command = [self.ffmpeg_bin, "-y"]
        for image_path in image_paths:
            # A single still frame is expanded by zoompan's d=frames setting below.
            # Looping the input here would multiply the requested frame count.
            command.extend(["-i", str(image_path)])

        filters: list[str] = []
        for index, duration in enumerate(source_durations):
            frames = max(2, round(duration * self.fps))
            zoom, pan_x, pan_y = self.camera_motion(index, frames)
            filters.append(
                f"[{index}:v]scale={width * 2}:{height * 2}:"
                f"force_original_aspect_ratio=increase,"
                f"crop={width * 2}:{height * 2},"
                f"zoompan=z='{zoom}':x='{pan_x}':y='{pan_y}':"
                f"d={frames}:s={width}x{height}:fps={self.fps},"
                f"trim=duration={duration:.3f},settb=AVTB,setpts=PTS-STARTPTS"
                f"[v{index}]"
            )

        current_label = "v0"
        elapsed = source_durations[0]
        for index in range(1, len(source_durations)):
            next_label = f"xf{index}"
            offset = elapsed - overlap
            filters.append(
                f"[{current_label}][v{index}]xfade=transition=fade:"
                f"duration={overlap:.3f}:offset={offset:.3f}[{next_label}]"
            )
            current_label = next_label
            elapsed += source_durations[index] - overlap

        filters.append(
            f"[{current_label}]subtitles=filename='{subtitle_path.as_posix()}':"
            "force_style='FontName=DejaVu Sans,FontSize=24,Outline=2,"
            "Shadow=1,Alignment=2,MarginV=55'[vout]"
        )
        command.extend(
            [
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[vout]",
                "-an",
                "-r",
                str(self.fps),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "22",
                "-pix_fmt",
                "yuv420p",
                "-t",
                str(target),
                "-movflags",
                "+faststart",
                str(job_dir / "silent.mp4"),
            ]
        )
        await asyncio.to_thread(self._run, command)

        silent_video = job_dir / "silent.mp4"
        final_video = job_dir / "final.mp4"
        if audio_path:
            await asyncio.to_thread(
                self._run,
                [
                    self.ffmpeg_bin,
                    "-y",
                    "-i",
                    str(silent_video),
                    "-i",
                    str(audio_path),
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "160k",
                    "-af",
                    "apad",
                    "-t",
                    str(target),
                    "-movflags",
                    "+faststart",
                    str(final_video),
                ],
            )
        else:
            await asyncio.to_thread(
                self._run,
                [
                    self.ffmpeg_bin,
                    "-y",
                    "-i",
                    str(silent_video),
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(final_video),
                ],
            )

        return {
            "provider": "ffmpeg",
            "video_url": f"/media/{job_id}/final.mp4",
            "subtitle_url": f"/media/{job_id}/subtitles.srt",
            "narration_enabled": audio_path is not None,
            "duration_seconds": target,
            "width": width,
            "height": height,
            "fps": self.fps,
            "transition": "crossfade",
            "camera_motion": "varied_pan_zoom",
        }
