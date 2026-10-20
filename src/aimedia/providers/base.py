"""Provider interfaces and registry.

Each provider kind has one method and returns a usage dict (e.g. {"images": 1})
so the pipeline can total consumption without hard-coding prices.

    image: generate(prompt, out, **opts) -> usage
    video: generate(image, prompt, out, duration, **opts) -> usage
    tts:   synthesize(text, out, **opts) -> usage
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Protocol

Usage = dict[str, float]


class ImageProvider(Protocol):
    def generate(self, prompt: str, out: Path, **opts: Any) -> Usage: ...


class VideoProvider(Protocol):
    def generate(self, image: Path, prompt: str, out: Path, duration: float, **opts: Any) -> Usage: ...


class TTSProvider(Protocol):
    def synthesize(self, text: str, out: Path, **opts: Any) -> Usage: ...


KINDS = ("image", "video", "tts")
_REGISTRY: dict[tuple[str, str], Callable[[], Any]] = {}


def register(kind: str, name: str, factory: Callable[[], Any]) -> None:
    if kind not in KINDS:
        raise ValueError(f"Unknown provider kind: {kind}")
    _REGISTRY[(kind, name)] = factory


def get_provider(kind: str, name: str) -> Any:
    try:
        factory = _REGISTRY[(kind, name)]
    except KeyError:
        available = sorted(n for k, n in _REGISTRY if k == kind)
        raise KeyError(f"No {kind} provider '{name}'. Available: {available}") from None
    return factory()
