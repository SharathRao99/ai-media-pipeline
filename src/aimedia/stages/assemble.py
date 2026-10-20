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
            if audio_rel:
                cmd += ["-i", str(p.root / audio_rel)]
            else:  # silent scene: add silence so every segment has an audio track
                cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            cmd += ["-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest", str(seg)]
            media.run(cmd)
            segments.append(seg)

        listing = seg_dir / "concat.txt"
        listing.write_text("".join(f"file '{s.resolve()}'\n" for s in segments))
        rel = "outputs/final.mp4"
        media.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                   "-c", "copy", str(p.root / rel)])
        return StageResult(outputs={"video": rel})
