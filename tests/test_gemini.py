"""Lock the request/response shapes of the Gemini providers against a fake client (no network)."""
import base64
import subprocess
from types import SimpleNamespace as NS

import pytest

from aimedia.providers import gemini

ffmpeg = pytest.mark.skipif(
    subprocess.run(["which", "ffmpeg"], capture_output=True).returncode != 0, reason="needs ffmpeg"
)


class FakeInteractions:
    def __init__(self, result):
        self.result, self.calls = result, []

    def create(self, **kw):
        self.calls.append(kw)
        return self.result


def patch_client(monkeypatch, client):
    monkeypatch.setattr(gemini, "_client", lambda: client)


def test_image_interactions_api(monkeypatch, tmp_path):
    inter = FakeInteractions(NS(output_image=NS(data=base64.b64encode(b"PNGDATA").decode())))
    patch_client(monkeypatch, NS(interactions=inter))
    out = tmp_path / "a.png"
    assert gemini.GeminiImage().generate("a hill", out, api="interactions", image_size="2K") == {"images": 1}
    assert out.read_bytes() == b"PNGDATA"
    call = inter.calls[0]
    assert call["model"] == "gemini-nano-banana-2.1"
    assert call["response_format"] == {"type": "image", "aspect_ratio": "16:9", "image_size": "2K"}


def test_image_generate_content_default(monkeypatch, tmp_path):
    calls = []

    def generate_content(**kw):
        calls.append(kw)
        part = NS(inline_data=NS(data=b"IMGBYTES"), text=None)
        return NS(candidates=[NS(content=NS(parts=[part]))])

    patch_client(monkeypatch, NS(models=NS(generate_content=generate_content)))
    out = tmp_path / "b.png"
    assert gemini.GeminiImage().generate("a hill", out, image_size="1K") == {"images": 1}
    assert out.read_bytes() == b"IMGBYTES"
    assert calls[0]["model"] == "gemini-2.5-flash-image"
    cfg = calls[0]["config"]
    assert list(cfg.response_modalities) == ["IMAGE"] and cfg.image_config.aspect_ratio == "16:9"
    assert cfg.image_config.image_size is None  # fixed-size model: image_size not sent


def test_image_generate_content_no_image_reports_text(monkeypatch, tmp_path):
    def generate_content(**kw):
        return NS(candidates=[NS(content=NS(parts=[NS(inline_data=None, text="I cannot draw that")]))])

    patch_client(monkeypatch, NS(models=NS(generate_content=generate_content)))
    with pytest.raises(RuntimeError, match="cannot draw"):
        gemini.GeminiImage().generate("x", tmp_path / "c.png")


@ffmpeg
def test_tts_converts_wav_to_target_ext(monkeypatch, tmp_path):
    wav = tmp_path / "t.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=duration=1", str(wav)],
                   capture_output=True, check=True)
    inter = FakeInteractions(NS(output_audio=NS(data=base64.b64encode(wav.read_bytes()).decode())))
    patch_client(monkeypatch, NS(interactions=inter))
    out = tmp_path / "a.mp3"
    assert gemini.GeminiTTS().synthesize("hello", out, voice="Puck", style="calm") == {"tts_chars": 5}
    assert out.stat().st_size > 0 and out.read_bytes()[:4] != b"RIFF"
    call = inter.calls[0]
    assert call["generation_config"] == {"speech_config": [{"voice": "Puck"}]}
    assert call["input"][0]["content"][0]["annotations"][0]["style"] == "calm"


@ffmpeg
def test_video_polls_then_downloads(monkeypatch, tmp_path):
    img = tmp_path / "k.png"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x64", "-frames:v", "1", str(img)],
                   capture_output=True, check=True)
    states = iter(["PROCESSING", "ACTIVE"])
    downloaded = {}

    def download(file, destination):
        downloaded["file"] = file
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=2",
                        "-pix_fmt", "yuv420p", destination], capture_output=True, check=True)

    files = NS(get=lambda name: NS(state=NS(name=next(states))), download=download)
    inter = FakeInteractions(NS(output_video=NS(uri="https://x/files/abc123")))
    patch_client(monkeypatch, NS(interactions=inter, files=files))
    out = tmp_path / "c.mp4"
    usage = gemini.GeminiVideo().generate(img, "pan left", out, 6, poll_seconds=0)
    assert usage["gemini_video_requests"] == 1 and usage["video_seconds"] > 1
    assert downloaded["file"] == "https://x/files/abc123"
    call = inter.calls[0]
    assert call["response_format"]["delivery"] == "uri"
    assert call["input"][0]["type"] == "image" and "about 6 seconds" in call["input"][1]["text"]


def test_video_failure_raises(monkeypatch, tmp_path):
    img = tmp_path / "k.png"
    img.write_bytes(b"x")
    files = NS(get=lambda name: NS(state=NS(name="FAILED")))
    inter = FakeInteractions(NS(output_video=NS(uri="https://x/files/abc")))
    patch_client(monkeypatch, NS(interactions=inter, files=files))
    with pytest.raises(RuntimeError):
        gemini.GeminiVideo().generate(img, "p", tmp_path / "o.mp4", 5, poll_seconds=0)


def test_client_is_cached(monkeypatch):
    import sys
    import types

    created = []
    genai = types.ModuleType("google.genai")
    genai.Client = lambda **kw: created.append(kw) or object()
    genai_types = types.ModuleType("google.genai.types")
    genai_types.HttpOptions = lambda **kw: kw
    genai.types = genai_types
    google = types.ModuleType("google")
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", genai_types)
    monkeypatch.setattr(gemini, "_CLIENT", None)

    assert gemini._client() is gemini._client()
    assert len(created) == 1
    assert created[0]["http_options"] == {"timeout": gemini.REQUEST_TIMEOUT * 1000}


def test_deadline_gives_up_on_hung_call():
    import threading
    import time

    gate = threading.Event()
    t0 = time.monotonic()
    with pytest.raises(TimeoutError):
        gemini._with_deadline(lambda: gate.wait(30), 0.3, "image request")
    assert time.monotonic() - t0 < 5
    gate.set()
