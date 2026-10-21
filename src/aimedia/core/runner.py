"""Stage runner: skip finished work, retry failures, record usage."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .manifest import PROJECT_KEY, Project, Scene, State


@dataclass
class StageResult:
    outputs: dict[str, str] = field(default_factory=dict)  # name -> path relative to project root
    usage: dict[str, float] = field(default_factory=dict)  # e.g. {"images": 1, "tts_chars": 120}


@dataclass
class Context:
    project: Project
    state: State


class Stage:
    """Subclass and implement run_scene (per_scene=True) or run_project."""

    name: str = "stage"
    per_scene: bool = True

    def run_scene(self, ctx: Context, scene: Scene) -> StageResult:
        raise NotImplementedError

    def run_project(self, ctx: Context) -> StageResult:
        raise NotImplementedError


def _outputs_exist(project: Project, record: dict) -> bool:
    return all((project.root / p).exists() for p in record.get("outputs", {}).values())


def _attempt(fn: Callable[[], StageResult], retries: int, backoff: float,
             sleep: Callable[[float], None], label: str = "",
             log: Callable[[str], None] = print) -> tuple[StageResult | None, str, int]:
    last_err = ""
    for attempt in range(1, retries + 1):
        stop = threading.Event()
        started = time.monotonic()

        def beat() -> None:  # heartbeat so a slow provider call doesn't look like a hang
            while not stop.wait(15):
                log(f"{label} still working... {time.monotonic() - started:.0f}s")

        threading.Thread(target=beat, daemon=True).start()
        try:
            return fn(), "", attempt
        except Exception as e:  # noqa: BLE001 - provider errors are arbitrary
            last_err = f"{type(e).__name__}: {e}"
            log(f"{label} attempt {attempt}/{retries} failed: {last_err}")
            if attempt < retries:
                sleep(backoff * 2 ** (attempt - 1))
        finally:
            stop.set()
    return None, last_err, retries


def run_stage(
    ctx: Context,
    stage: Stage,
    *,
    only: Iterable[str] | None = None,
    force: bool = False,
    retries: int = 3,
    backoff: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> dict[str, int]:
    """Run one stage. Returns counts: done, skipped, failed."""
    counts = {"done": 0, "skipped": 0, "failed": 0}
    only_set = set(only) if only else None

    targets: list[tuple[str, Callable[[], StageResult]]] = []
    if stage.per_scene:
        for scene in ctx.project.scenes:
            if only_set and scene.id not in only_set:
                continue
            targets.append((scene.id, lambda s=scene: stage.run_scene(ctx, s)))
    else:
        targets.append((PROJECT_KEY, lambda: stage.run_project(ctx)))

    for key, fn in targets:
        rec = ctx.state.get(key, stage.name)
        if rec.get("status") == "done" and not force and _outputs_exist(ctx.project, rec):
            counts["skipped"] += 1
            continue
        label = f"[{stage.name}] {key}"
        log(f"{label} started")
        result, err, attempts = _attempt(fn, retries, backoff, sleep, label, log)
        if result is None:
            ctx.state.set(key, stage.name, {"status": "failed", "attempts": attempts, "error": err})
            log(f"[{stage.name}] {key} FAILED after {attempts} tries: {err}")
            counts["failed"] += 1
        else:
            ctx.state.set(key, stage.name, {
                "status": "done", "attempts": attempts,
                "outputs": result.outputs, "usage": result.usage,
            })
            log(f"[{stage.name}] {key} done")
            counts["done"] += 1
    return counts
