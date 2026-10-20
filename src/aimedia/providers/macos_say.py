"""Free local TTS using macOS's built-in `say` (e.g. the Samantha voice). macOS only."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

from ..core import media
from .base import Usage, register


class MacSay:
    def synthesize(self, text: str, out: Path, *, voice: str = "Samantha",
                   rate: int | None = None, **_: Any) -> Usage:
        if sys.platform != "darwin":
            raise RuntimeError("macos_say only works on macOS. Use another tts provider here.")
        media.require_ffmpeg()
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            aiff = Path(tmp) / "say.aiff"
            cmd = ["say", "-v", voice, "-o", str(aiff)]
            if rate:
                cmd += ["-r", str(rate)]
            media.run(cmd + ["--", text])
            media.run(["ffmpeg", "-y", "-i", str(aiff), str(out)])  # aiff -> mp3/wav by extension
        return {"tts_chars": len(text)}


register("tts", "macos_say", MacSay)
