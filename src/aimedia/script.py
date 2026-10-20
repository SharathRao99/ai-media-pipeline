"""Optional: expand a one-line idea into a scene list with an LLM (OpenAI)."""
from __future__ import annotations

import json
from pathlib import Path

SYSTEM = (
    "You write shot lists for short AI-generated videos. Return JSON: "
    '{"style": str, "scenes": [{"id": "s01", "prompt": str, "narration": str, "duration": number}]}. '
    "'style' is one reusable visual style sentence applied to every scene. Each scene 'prompt' "
    "describes one still-image-friendly shot (no camera cuts inside a scene). 'narration' is 1-2 "
    "short spoken sentences. Durations are 4-8 seconds. Ids are s01, s02, ..."
)


def generate_scenes(idea: str, count: int, model: str = "gpt-4.1-mini") -> dict:
    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError("Install the OpenAI extra: pip install -e '.[openai]'") from e
    resp = OpenAI().chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Idea: {idea}\nNumber of scenes: {count}"},
        ],
    )
    data = json.loads(resp.choices[0].message.content)
    if not data.get("scenes"):
        raise RuntimeError("Model returned no scenes")
    return data


def write_project(root: Path, name: str, data: dict, providers: dict | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "name": name,
        "style": data.get("style", ""),
        "providers": providers or {"image": "openai", "tts": "openai", "video": "kenburns"},
        "settings": {},
        "scenes": data["scenes"],
    }
    path = root / "project.json"
    path.write_text(json.dumps(manifest, indent=2))
    return path
