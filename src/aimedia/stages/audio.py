from __future__ import annotations

from ..core.manifest import Scene
from ..core.runner import Context, Stage, StageResult
from ..providers import get_provider


class AudioStage(Stage):
    name = "audio"

    def run_scene(self, ctx: Context, scene: Scene) -> StageResult:
        if not scene.narration.strip():
            return StageResult()  # silent scene: nothing to generate
        p = ctx.project
        opts = dict(p.settings.get("tts", {}))
        ext = opts.pop("ext", "mp3")
        provider = get_provider("tts", p.providers.get("tts", "openai"))
        rel = f"outputs/audio/{scene.id}.{ext}"
        usage = provider.synthesize(scene.narration, p.root / rel, **opts)
        return StageResult(outputs={"audio": rel}, usage=usage)
