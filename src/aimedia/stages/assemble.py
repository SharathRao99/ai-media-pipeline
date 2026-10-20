"""Mux each clip with its narration, normalise, and concatenate into one video."""
from __future__ import annotations

from ..core import media
from ..core.runner import Context, Stage, StageResult


class AssembleStage(Stage):
    name = "assemble"
    per_scene = False

    def run_project(self, ctx: Context) -> StageResult:
        media.require_ffmpeg()
        p = ctx.project
        seg_dir = p.outputs / "segments"
        seg_dir.mkdir(parents=True, exist_ok=True)
        segments = []

        for scene in p.scenes:
            clip_rec = ctx.state.get(scene.id, "clips")
            if clip_rec.get("status") != "done":
                raise RuntimeError(f"scene {scene.id}: clip not ready")
            clip = p.root / clip_rec["outputs"]["video"]
            audio_rel = ctx.state.get(scene.id, "audio").get("outputs", {}).get("audio")
            seg = seg_dir / f"{scene.id}.mp4"

            cmd = ["ffmpeg", "-y", "-i", str(clip)]
            vf = "format=yuv420p"
            if audio_rel:
                audio = p.root / audio_rel
                cmd += ["-i", str(audio)]
                # Video models choose their own clip length: hold the last frame if narration is longer.
                gap = media.duration(audio) + 0.3 - media.duration(clip)
                if gap > 0:
                    vf = f"tpad=stop_mode=clone:stop_duration={gap:.2f},format=yuv420p"
            else:  # silent scene: add silence so every segment has an audio track
                cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            # Always use the pipeline's audio (clip's own audio, if any, is dropped).
            cmd += ["-map", "0:v:0", "-map", "1:a:0", "-vf", vf, "-c:v", "libx264",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest", str(seg)]
            media.run(cmd)
            segments.append(seg)

        listing = seg_dir / "concat.txt"
        listing.write_text("".join(f"file '{s.resolve()}'\n" for s in segments))
        rel = "outputs/final.mp4"
        media.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                   "-c", "copy", str(p.root / rel)])
        return StageResult(outputs={"video": rel})
