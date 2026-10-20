from __future__ import annotations

from ..core.manifest import Scene
from ..core.runner import Context, Stage, StageResult
from ..providers import get_provider


class KeyframesStage(Stage):
    name = "keyframes"

    def run_scene(self, ctx: Context, scene: Scene) -> StageResult:
        p = ctx.project
        provider = get_provider("image", p.providers.get("image", "openai"))
        rel = f"outputs/keyframes/{scene.id}.png"
        usage = provider.generate(p.full_prompt(scene), p.root / rel, **p.settings.get("image", {}))
        return StageResult(outputs={"image": rel}, usage=usage)
