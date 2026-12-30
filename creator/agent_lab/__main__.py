"""Run with python -m creator.agent_lab from repository root."""
import argparse
import json
from pathlib import Path

from .engine import execute, fork
from .job import FPS, check, initialize, load, reopen
from .media import Material, prepare
from .render import analyze, render
from .report import publish


def main():
    parser = argparse.ArgumentParser(description="Standalone DeepSeek video lab")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "prepare", "resume", "inspect", "preview", "report"):
        cmd = commands.add_parser(action)
        if action in ("run", "prepare"):
            cmd.add_argument("job", type=Path, help="Job JSON, media relative to its directory")
            cmd.add_argument("--mode", choices=("self", "review", "evidence"))
        cmd.add_argument("run", type=Path, help="Local run directory")
        if action == "inspect":
            cmd.add_argument("--query")
            cmd.add_argument("--times", type=float, nargs="+")
            cmd.add_argument("--crop", type=int, nargs=4)
        if action == "preview":
            cmd.add_argument("version", type=int)
            cmd.add_argument("times", type=float, nargs="+")
    cmd = commands.add_parser("render-scene", help="Render a saved scene with fixed subtitles in offline Docker")
    cmd.add_argument("job", type=Path)
    cmd.add_argument("scene", type=Path)
    cmd.add_argument("run", type=Path)
    cmd = commands.add_parser("fork", help="Re-evaluate exactly the same draft in a new mode")
    cmd.add_argument("origin", type=Path)
    cmd.add_argument("version", type=int)
    cmd.add_argument("run", type=Path)
    cmd.add_argument("--mode", choices=("self","review","evidence"), required=True)
    args = parser.parse_args()
    run = args.run.resolve()
    if args.action == "render-scene":
        code = args.scene.read_text("utf-8-sig")
        job = initialize(args.job, run)
        check("subtitles" in job, "Supply fixed subtitles to render a saved scene")
        material = Material(job,run,prepare(job,run))
        (run/"scene.py.txt").write_text(code,"utf8",newline="\n")
        trace = render(material,run,code,job["subtitles"])
        checks = analyze(material,run,trace)["checks"]
        print(run/"movie.mp4",checks)
        if not all(checks.values()):
            raise SystemExit(2)
        return
    if args.action in ("run", "prepare"):
        initialize(args.job, run, args.mode)
    if args.action == "fork":
        fork(args.origin.resolve(), args.version, run, args.mode)
    if args.action in ("run", "resume", "fork"):
        state = execute(run)
        print(json.dumps({k: state[k] for k in ("status","selected","usage")}))
        print(run/"index.html")
        if not state["selected"]:
            raise SystemExit(2)
        return
    if args.action == "report":
        publish(run, load(run/"state.json"))
        return
    job = reopen(run)
    material = Material(job, run, prepare(job, run))
    if args.action == "prepare":
        print(material.overview())
    elif args.action == "inspect":
        check(material.info, "Source required")
        if args.query:
            print(json.dumps(material.search(args.query), ensure_ascii=False))
        if args.times:
            material.inspect(args.times, run/"inspect.jpg", args.crop)
            print(run/"inspect.jpg")
    elif args.action == "preview":
        folder = run/f"v{args.version:03d}"
        record = load(folder/"record.json")
        code = (folder/"scene.py.txt").read_text("utf8")
        import hashlib
        check(hashlib.sha256(code.encode()).hexdigest() == record["code"], "Scene changed")
        target = run/"inspection"
        target.mkdir(exist_ok=True)
        render(material, target, code, load(run/"plan.json")["lines"], [round(t*FPS) for t in args.times])
        print(target/"preview.jpg")


if __name__ == "__main__":
    main()
