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
| image | `gemini`     | `generate_content` with `gemini-2.5-flash-image` by default; set `"api": "interactions"` to use `gemini-nano-banana-2.1`; aspect_ratio via `settings.image` |
| tts   | `openai`     | default; voice/model via `settings.tts` |
| tts   | `macos_say`  | free, macOS only (e.g. `"voice": "Samantha"`); check Apple's voice licence before commercial use |
| tts   | `gemini`     | `gemini-3.8-flash-tts`; `voice` (e.g. Kore, Puck) and optional `style` via `settings.tts` |
| tts   | `mock`       | offline test tone |
| video | `kenburns`   | free zoom-on-still via ffmpeg (placeholder until a real video model is added) |
| video | `gemini`     | image-to-video with `gemini-omni-1.1-flash`; resolution / aspect_ratio via `settings.video` |

### Using Gemini

```bash
pip install -e '.[gemini]' && export GEMINI_API_KEY=...
```
Set `"providers": {"image": "gemini", "tts": "gemini", "video": "gemini"}` in `project.json`.
Notes:
- The API needs a **paid Gemini API project**. A consumer Google AI Pro subscription is billed separately, so check whether your plan includes API access/credits. Video was listed at roughly $0.10 per second of 720p when this was written, so a 10s clip is about $1: review keyframes first and test with 2-3 scenes.
- Clip length is chosen by the model (no documented duration parameter), so the requested length goes in the prompt as a hint. The assemble stage holds the last frame if narration runs longer than the clip.
- Generated clip audio is dropped; the pipeline's narration is used. Gemini calls were written from the docs and verified only with a fake client, so expect to adjust model names or options on first live run.

Add a provider by implementing the one-method interface in `providers/base.py` and calling `register(kind, name, factory)`.

## Tests

```bash
pytest
```
