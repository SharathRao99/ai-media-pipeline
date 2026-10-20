from pathlib import Path

from aimedia.core.manifest import Project, Scene, State
from aimedia.core.runner import Context, Stage, StageResult, run_stage


class Flaky(Stage):
    name = "flaky"

    def __init__(self, fail_times: dict[str, int]):
        self.fail_times = dict(fail_times)
        self.calls: dict[str, int] = {}

    def run_scene(self, ctx, scene):
        self.calls[scene.id] = self.calls.get(scene.id, 0) + 1
        if self.fail_times.get(scene.id, 0) > 0:
            self.fail_times[scene.id] -= 1
            raise RuntimeError("boom")
        rel = f"outputs/{scene.id}.txt"
        (ctx.project.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (ctx.project.root / rel).write_text("x")
        return StageResult(outputs={"f": rel}, usage={"units": 1})


def make_ctx(tmp_path: Path) -> Context:
    project = Project(root=tmp_path, name="t",
                      scenes=[Scene("a", "p"), Scene("b", "p"), Scene("c", "p")])
    return Context(project, State.load(project))


def quiet(_):
    pass


def test_retry_then_success(tmp_path):
    ctx = make_ctx(tmp_path)
    stage = Flaky({"a": 2})
    counts = run_stage(ctx, stage, sleep=lambda s: None, log=quiet)
    assert counts == {"done": 3, "skipped": 0, "failed": 0}
    assert stage.calls["a"] == 3


def test_failure_recorded_and_resume_only_reruns_failed(tmp_path):
    ctx = make_ctx(tmp_path)
    stage = Flaky({"b": 99})
    counts = run_stage(ctx, stage, retries=2, sleep=lambda s: None, log=quiet)
    assert counts == {"done": 2, "skipped": 0, "failed": 1}
    assert ctx.state.get("b", "flaky")["status"] == "failed"

    stage.fail_times["b"] = 0
    ctx2 = Context(ctx.project, State.load(ctx.project))  # reload from disk
    counts = run_stage(ctx2, stage, sleep=lambda s: None, log=quiet)
    assert counts == {"done": 1, "skipped": 2, "failed": 0}
    assert stage.calls["a"] == 1  # finished scenes were not redone


def test_missing_output_triggers_regeneration(tmp_path):
    ctx = make_ctx(tmp_path)
    stage = Flaky({})
    run_stage(ctx, stage, sleep=lambda s: None, log=quiet)
    (tmp_path / "outputs" / "a.txt").unlink()
    counts = run_stage(ctx, stage, sleep=lambda s: None, log=quiet)
    assert counts["done"] == 1 and counts["skipped"] == 2


def test_only_and_force(tmp_path):
    ctx = make_ctx(tmp_path)
    stage = Flaky({})
    run_stage(ctx, stage, only=["a"], sleep=lambda s: None, log=quiet)
    assert set(stage.calls) == {"a"}
    run_stage(ctx, stage, only=["a"], force=True, sleep=lambda s: None, log=quiet)
    assert stage.calls["a"] == 2
    assert ctx.state.usage_totals() == {"units": 1}
