"""Free, offline providers built on ffmpeg.

- video "kenburns": slow zoom on the keyframe (cheap placeholder until you plug in a real video model)
- image "mock" / tts "mock": synthetic assets for testing the pipeline with no API calls
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core import media
from .base import Usage, register

FPS = 25


class KenBurnsVideo:
    def generate(self, image: Path, prompt: str, out: Path, duration: float, *,
                 width: int = 1280, height: int = 720, zoom_to: float = 1.25, **_: Any) -> Usage:
        media.require_ffmpeg()
        out.parent.mkdir(parents=True, exist_ok=True)
        frames = max(1, int(duration * FPS))
        step = (zoom_to - 1.0) / frames
        vf = (
            f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},"
            f"zoompan=z='min(zoom+{step:.6f},{zoom_to})':d={frames}"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={FPS},"
            "format=yuv420p"
        )
        media.run(["ffmpeg", "-y", "-loop", "1", "-i", str(image), "-vf", vf,
                   "-t", f"{duration:.2f}", "-c:v", "libx264", str(out)])
        return {"video_seconds": duration}


class MockImage:
    def generate(self, prompt: str, out: Path, *, width: int = 1280, height: int = 720, **_: Any) -> Usage:
        media.require_ffmpeg()
        out.parent.mkdir(parents=True, exist_ok=True)
        hue = sum(map(ord, prompt)) % 360
        media.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x3a6ea5:s={width}x{height}",
                   "-vf", f"hue=h={hue}", "-frames:v", "1", str(out)])
        return {}


class MockTTS:
    def synthesize(self, text: str, out: Path, **_: Any) -> Usage:
        media.require_ffmpeg()
        out.parent.mkdir(parents=True, exist_ok=True)
        secs = max(1.0, len(text) / 15)  # ~15 chars/sec
        media.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=330:duration={secs:.2f}", str(out)])
        return {"tts_chars": len(text)}


register("video", "kenburns", KenBurnsVideo)
register("image", "mock", MockImage)
register("tts", "mock", MockTTS)
