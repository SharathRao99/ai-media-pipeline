"""OpenAI image + TTS providers (default). Requires `pip install .[openai]` and OPENAI_API_KEY."""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from .base import Usage, register


def _client():
    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError("Install the OpenAI extra: pip install -e '.[openai]'") from e
    return OpenAI()  # reads OPENAI_API_KEY


class OpenAIImage:
    def generate(self, prompt: str, out: Path, *, model: str = "gpt-image-1",
                 size: str = "1536x1024", **_: Any) -> Usage:
        resp = _client().images.generate(model=model, prompt=prompt, size=size)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(resp.data[0].b64_json))
        return {"images": 1}


class OpenAITTS:
    def synthesize(self, text: str, out: Path, *, model: str = "gpt-4o-mini-tts",
                   voice: str = "alloy", instructions: str | None = None, **_: Any) -> Usage:
        out.parent.mkdir(parents=True, exist_ok=True)
        kwargs: dict[str, Any] = {"model": model, "voice": voice, "input": text}
        if instructions:
            kwargs["instructions"] = instructions
        with _client().audio.speech.with_streaming_response.create(**kwargs) as resp:
            resp.stream_to_file(out)
        return {"tts_chars": len(text)}


register("image", "openai", OpenAIImage)
register("tts", "openai", OpenAITTS)
