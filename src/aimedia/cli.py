"""aimedia CLI: script | run | status"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core.manifest import PROJECT_KEY, Project, State
from .core.runner import Context, run_stage
from .stages import ORDER, STAGES


def cmd_run(args: argparse.Namespace) -> int:
    project = Project.load(args.project)
    ctx = Context(project, State.load(project))
    stages = args.stages.split(",") if args.stages else ORDER
    unknown = [s for s in stages if s not in STAGES]
    if unknown:
        print(f"Unknown stage(s): {unknown}. Available: {ORDER}")
        return 2
    only = args.only.split(",") if args.only else None
    failed = 0
    for name in stages:
        counts = run_stage(ctx, STAGES[name], only=only, force=args.force, retries=args.retries)
        print(f"== {name}: {counts}")
        failed += counts["failed"]
        if counts["failed"]:
            print(f"Stopping: fix or re-run '{name}' (resumes where it left off).")
            break
    print("usage:", ctx.state.usage_totals())
    return 1 if failed else 0


def cmd_status(args: argparse.Namespace) -> int:
    project = Project.load(args.project)
    state = State.load(project)
    keys = [s.id for s in project.scenes] + [PROJECT_KEY]
    print(f"{project.name}: {len(project.scenes)} scenes")
    for key in keys:
        parts = []
        for name in ORDER:
            rec = state.get(key, name)
            if key == PROJECT_KEY and STAGES[name].per_scene:
                continue
            if key != PROJECT_KEY and not STAGES[name].per_scene:
                continue
            parts.append(f"{name}={rec['status']}")
        print(f"  {key}: " + " ".join(parts))
    print("usage:", state.usage_totals())
    return 0


def cmd_script(args: argparse.Namespace) -> int:
    from .script import generate_scenes, write_project

    data = generate_scenes(args.idea, args.scenes, model=args.model)
    root = Path(args.project)
    path = write_project(root, root.name, data)
    print(f"Wrote {path} with {len(data['scenes'])} scenes. Review/edit it, then: aimedia run {root}")
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    from .providers.gemini import _client

    words = tuple(w.lower() for w in args.filter.split(","))
    names = sorted(m.name for m in _client().models.list())
    shown = [n for n in names if any(w in n.lower() for w in words)]
    print(f"{len(names)} models visible to this key; matching {words}:")
    for n in shown:
        print("  ", n)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="aimedia")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run stages (resumes; skips finished work)")
    r.add_argument("project")
    r.add_argument("--stages", help=f"comma list, default all: {','.join(ORDER)}")
    r.add_argument("--only", help="comma list of scene ids")
    r.add_argument("--force", action="store_true", help="regenerate even if done")
    r.add_argument("--retries", type=int, default=3)
    r.set_defaults(fn=cmd_run)

    s = sub.add_parser("status", help="show per-scene stage status")
    s.add_argument("project")
    s.set_defaults(fn=cmd_status)

    g = sub.add_parser("script", help="LLM: expand an idea into project.json scenes")
    g.add_argument("project", help="project directory to create")
    g.add_argument("idea")
    g.add_argument("--scenes", type=int, default=10)
    g.add_argument("--model", default="gpt-4.1-mini")
    g.set_defaults(fn=cmd_script)

    m = sub.add_parser("models", help="list Gemini models your API key can see")
    m.add_argument("--filter", default="image,banana,veo,omni,tts,video")
    m.set_defaults(fn=cmd_models)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
