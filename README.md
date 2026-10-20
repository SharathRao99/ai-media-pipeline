# ai-media-pipeline

A generic, resumable pipeline for AI video and audio generation. Long outputs are built from
small chunks (scenes), so any piece can be retried, regenerated or reviewed on its own.

```
project.json  ->  keyframes  ->  audio  ->  clips  ->  assemble  ->  outputs/final.mp4
 (scenes)         (image)       (tts)     (video)      (ffmpeg)
```

## Design

- **Manifest-driven:** a project is a folder with `project.json` (style, providers, scenes). New video type = new folder, no code changes.
- **Resumable:** progress is saved to `state.json` after every scene. Re-running skips finished work and retries only failures.
- **Retries with backoff** per scene; a failed scene never blocks the record of the others.
- **Provider-agnostic:** image / video / tts providers are selected by name in `project.json`. Usage (images, TTS chars, video seconds) is totalled instead of hard-coding prices.
- **Pluggable stages:** add a `Stage` subclass in `src/aimedia/stages/`.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[openai,dev]'
cp .env.example .env   # then: export OPENAI_API_KEY=...
```

Requires `ffmpeg` and `ffprobe` on your PATH.

## Usage

```bash
aimedia script projects/my-video "Western Ghats monsoon travel film" --scenes 10   # optional: LLM drafts scenes
aimedia run projects/westernghat-demo                    # all stages, resumes automatically
aimedia run projects/westernghat-demo --stages keyframes --only s03 --force   # redo one scene's image
aimedia status projects/westernghat-demo
```

Review keyframes before spending on video: run `--stages keyframes`, look at `outputs/keyframes/`,
regenerate bad ones with `--only ... --force`, then run the rest.

If you regenerate a keyframe or audio, also re-run `clips` (and `assemble`) for that scene with `--force`.

## Providers

| kind  | name         | notes |
|-------|--------------|-------|
| image | `openai`     | default; model/size via `settings.image` |
| image | `mock`       | offline test image |
| image | `gemini`     | placeholder, not implemented yet |
| tts   | `openai`     | default; voice/model via `settings.tts` |
| tts   | `macos_say`  | free, macOS only (e.g. `"voice": "Samantha"`); check Apple's voice licence before commercial use |
| tts   | `mock`       | offline test tone |
| video | `kenburns`   | free zoom-on-still via ffmpeg (placeholder until a real video model is added) |
| video | `gemini`     | placeholder, not implemented yet |

Add a provider by implementing the one-method interface in `providers/base.py` and calling `register(kind, name, factory)`.

## Tests

```bash
pytest
```
