"""Gemini providers: registered placeholders.

Same interfaces as the OpenAI providers. Fill in generate()/synthesize() with the
google-genai SDK (GEMINI_API_KEY) when you want to switch; no other code changes
are needed because projects select providers by name in project.json.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import Usage, register

_MSG = ("Gemini provider is not implemented yet. Implement it in "
        "aimedia/providers/gemini.py using the google-genai SDK.")


class GeminiImage:
    def generate(self, prompt: str, out: Path, **opts: Any) -> Usage:
        raise NotImplementedError(_MSG)


class GeminiTTS:
    def synthesize(self, text: str, out: Path, **opts: Any) -> Usage:
        raise NotImplementedError(_MSG)


class GeminiVideo:
    def generate(self, image: Path, prompt: str, out: Path, duration: float, **opts: Any) -> Usage:
        raise NotImplementedError(_MSG)


register("image", "gemini", GeminiImage)
register("tts", "gemini", GeminiTTS)
register("video", "gemini", GeminiVideo)
