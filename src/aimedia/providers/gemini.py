"""Gemini providers (image, tts, video) via the google-genai Interactions API.

Needs `pip install -e '.[gemini]'` and GEMINI_API_KEY (or GOOGLE_API_KEY) from a *paid* Gemini API
project. Note: a consumer Google AI Pro subscription is billed separately from the API.

Defaults (override in project.json settings.image / settings.tts / settings.video):
  image: gemini-nano-banana-2.1      tts: gemini-3.8-flash-tts      video: gemini-omni-1.1-flash
Model names change often; check https://ai.google.dev/gemini-api/docs/models if a call is rejected.
"""
from __future__ import annotations

import base64
import mimetypes
import concurrent.futures
import tempfile
import time
from pathlib import Path
from typing import Any

from ..core import media
from .base import Usage, register


_CLIENT = None
REQUEST_TIMEOUT = 180  # seconds; a stuck call fails (and retries) instead of hanging


def _client():
    """One long-lived client. A temporary Client gets garbage-collected and closes its
    HTTP connection mid-request ("client has been closed")."""
    global _CLIENT
    if _CLIENT is None:
        try:
            from google import genai
        except ImportError as e:
            raise RuntimeError("Install the Gemini extra: pip install -e '.[gemini]'") from e
        from google.genai import types
        _CLIENT = genai.Client(http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT * 1000))  # ms; key from env
    return _CLIENT


def _with_deadline(fn, seconds: float, what: str):
    """Run fn() but give up after `seconds`, even if the SDK ignores its own timeout.
    The abandoned worker thread is a daemon, so it cannot keep the process alive."""
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="gemini")
    future = pool.submit(fn)
    try:
        return future.result(timeout=seconds)
    except concurrent.futures.TimeoutError:
        raise TimeoutError(f"Gemini {what} got no response within {seconds:.0f}s") from None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


class GeminiImage:
    """api="generate_content" (default): the long-established call, works with gemini-2.5-flash-image
    and the other *-image models. api="interactions": the newer Interactions API
    (e.g. model="gemini-nano-banana-2.1")."""

    def generate(self, prompt: str, out: Path, *, api: str = "generate_content",
                 model: str | None = None, aspect_ratio: str = "16:9",
                 image_size: str | None = None, **_: Any) -> Usage:
        client = _client()
        out.parent.mkdir(parents=True, exist_ok=True)

        if api == "interactions":
            model = model or "gemini-nano-banana-2.1"
            fmt = {"type": "image", "aspect_ratio": aspect_ratio, "image_size": image_size or "1K"}
            interaction = _with_deadline(lambda: client.interactions.create(
                model=model, input=prompt, response_format=fmt, timeout=REQUEST_TIMEOUT,
            ), REQUEST_TIMEOUT, "image request")
            out.write_bytes(base64.b64decode(interaction.output_image.data))
            return {"images": 1}

        from google.genai import types

        model = model or "gemini-2.5-flash-image"
        img_cfg: dict[str, Any] = {"aspect_ratio": aspect_ratio}
        if image_size and model != "gemini-2.5-flash-image":  # 2.5 flash image has a fixed size
            img_cfg["image_size"] = image_size
        config = types.GenerateContentConfig(
            response_modalities=["IMAGE"], image_config=types.ImageConfig(**img_cfg),
        )
        response = _with_deadline(lambda: client.models.generate_content(
            model=model, contents=prompt, config=config,
        ), REQUEST_TIMEOUT, "image request")
        texts = []
        for cand in response.candidates or []:
            for part in (cand.content.parts if cand.content else None) or []:
                if part.inline_data and part.inline_data.data:
                    out.write_bytes(part.inline_data.data)
                    return {"images": 1}
                if part.text:
                    texts.append(part.text)
        raise RuntimeError(f"Gemini returned no image. {' '.join(texts)[:300]}".strip())


class GeminiTTS:
    def synthesize(self, text: str, out: Path, *, model: str = "gemini-3.8-flash-tts",
                   voice: str = "Kore", style: str | None = None, **_: Any) -> Usage:
        part: dict[str, Any] = {"type": "text", "text": text}
        if style:  # optional delivery hint, e.g. "calm travel documentary narrator"
            part["annotations"] = [{"type": "speech_metadata", "style": style}]
        client = _client()
        interaction = _with_deadline(lambda: client.interactions.create(
            model=model,
            input=[{"type": "user_input", "content": [part]}],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice}]},
            timeout=REQUEST_TIMEOUT,
        ), REQUEST_TIMEOUT, "speech request")
        wav = base64.b64decode(interaction.output_audio.data)  # 24 kHz mono 16-bit WAV
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "speech.wav"
            src.write_bytes(wav)
            media.run(["ffmpeg", "-y", "-i", str(src), str(out)])  # convert to out's extension
        return {"tts_chars": len(text)}


class GeminiVideo:
    """Image-to-video. Clip length is chosen by the model (not a documented parameter), so the
    requested duration is passed as a prompt hint and the assemble stage pads/trims to fit."""

    def generate(self, image: Path, prompt: str, out: Path, duration: float, *,
                 model: str = "gemini-omni-1.1-flash", aspect_ratio: str = "16:9",
                 resolution: str = "720p", duration_hint: bool = True,
                 no_speech_or_music: bool = True, poll_seconds: float = 5.0,
                 timeout_seconds: float = 900.0, **_: Any) -> Usage:
        client = _client()
        text = prompt
        if duration_hint:
            text += f" Shot length about {duration:.0f} seconds."
        if no_speech_or_music:  # narration and music are added later by the pipeline
            text += " Ambient natural sound only, no speech, no music."
        mime = mimetypes.guess_type(image.name)[0] or "image/png"
        image_b64 = base64.b64encode(image.read_bytes()).decode()
        interaction = _with_deadline(lambda: client.interactions.create(
            model=model,
            input=[
                {"type": "image", "data": image_b64, "mime_type": mime},
                {"type": "text", "text": text},
            ],
            response_format={"type": "video", "aspect_ratio": aspect_ratio,
                             "resolution": resolution, "delivery": "uri"},
            timeout=timeout_seconds,
        ), timeout_seconds, "video request")
        uri = interaction.output_video.uri
        name = f"files/{uri.split('/')[-1]}"
        deadline = time.monotonic() + timeout_seconds
        while True:
            state = client.files.get(name=name).state.name
            if state == "ACTIVE":
                break
            if state == "FAILED":
                raise RuntimeError("Gemini video generation failed")
            if time.monotonic() > deadline:
                raise TimeoutError(f"Gemini video not ready after {timeout_seconds:.0f}s")
            time.sleep(poll_seconds)
        out.parent.mkdir(parents=True, exist_ok=True)
        client.files.download(file=uri, destination=str(out))
        return {"video_seconds": media.duration(out), "gemini_video_requests": 1}


register("image", "gemini", GeminiImage)
register("tts", "gemini", GeminiTTS)
register("video", "gemini", GeminiVideo)
