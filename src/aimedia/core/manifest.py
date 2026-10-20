"""Project manifest (user-edited) and run state (machine-written)."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MANIFEST_NAME = "project.json"
STATE_NAME = "state.json"
PROJECT_KEY = "_project"  # state key for project-level stages


@dataclass
class Scene:
    id: str
    prompt: str
    narration: str = ""
    duration: float = 5.0
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Project:
    root: Path
    name: str
    style: str = ""
    providers: dict[str, str] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)
    scenes: list[Scene] = field(default_factory=list)

    @property
    def outputs(self) -> Path:
        return self.root / "outputs"

    @classmethod
    def load(cls, root: str | Path) -> "Project":
        root = Path(root)
        data = json.loads((root / MANIFEST_NAME).read_text())
        scenes = [
            Scene(
                id=s["id"],
                prompt=s["prompt"],
                narration=s.get("narration", ""),
                duration=float(s.get("duration", 5.0)),
                extra={k: v for k, v in s.items()
                       if k not in {"id", "prompt", "narration", "duration"}},
            )
            for s in data.get("scenes", [])
        ]
        ids = [s.id for s in scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("Scene ids must be unique")
        return cls(
            root=root,
            name=data.get("name", root.name),
            style=data.get("style", ""),
            providers=data.get("providers", {}),
            settings=data.get("settings", {}),
            scenes=scenes,
        )

    def full_prompt(self, scene: Scene) -> str:
        return f"{self.style}, {scene.prompt}" if self.style else scene.prompt


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


class State:
    """Per-scene, per-stage status. Saved after every change so runs resume."""

    def __init__(self, path: Path, data: dict[str, Any] | None = None):
        self.path = path
        self.data: dict[str, Any] = data or {}

    @classmethod
    def load(cls, project: Project) -> "State":
        path = project.root / STATE_NAME
        data = json.loads(path.read_text()) if path.exists() else {}
        return cls(path, data)

    def get(self, key: str, stage: str) -> dict[str, Any]:
        return self.data.get(key, {}).get(stage, {"status": "pending"})

    def set(self, key: str, stage: str, record: dict[str, Any]) -> None:
        self.data.setdefault(key, {})[stage] = record
        _atomic_write(self.path, json.dumps(self.data, indent=2))

    def usage_totals(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for stages in self.data.values():
            for rec in stages.values():
                for k, v in rec.get("usage", {}).items():
                    totals[k] = totals.get(k, 0) + v
        return totals
