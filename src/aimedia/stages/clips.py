from __future__ import annotations

from ..core import media
from ..core.manifest import Scene
from ..core.runner import Context, Stage, StageResult
from ..providers import get_provider


class ClipsStage(Stage):
    name = "clips"

    def run_scene(self, ctx: Context, scene: Scene) -> StageResult:
        p = ctx.project
        kf = ctx.state.get(scene.id, "keyframes")
        if kf.get("status") != "done":
            raise RuntimeError("keyframe not ready; run the keyframes stage first")
        image = p.root / kf["outputs"]["image"]

        # Never cut narration short: clip is at least as long as the audio.
        duration = scene.duration
        audio = ctx.state.get(scene.id, "audio").get("outputs", {}).get("audio")
        if audio and (p.root / audio).exists():
            duration = max(duration, media.duration(p.root / audio) + 0.3)

        provider = get_provider("video", p.providers.get("video", "kenburns"))
        rel = f"outputs/clips/{scene.id}.mp4"
        usage = provider.generate(image, p.full_prompt(scene), p.root / rel, duration,
                                  **p.settings.get("video", {}))
        return StageResult(outputs={"video": rel}, usage=usage)
