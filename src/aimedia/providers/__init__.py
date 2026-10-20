"""Provider registry. Importing this package registers all built-in providers."""
from .base import get_provider, register  # noqa: F401
from . import ffmpeg_local, gemini, macos_say, openai_provider  # noqa: F401
