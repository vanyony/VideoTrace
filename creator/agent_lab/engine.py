"""Revision controller. Each run has one immutable input and an append-only version history."""
import hashlib
import shutil
from contextlib import contextmanager

from . import agents
from .job import FPS, check, fingerprint, load, reopen, save, sha
from .media import Material, prepare, uniform
from .model import Budget, Client, usage
from .render import RenderError, analyze, render
from .report import publish
from .timeline import signature as semantic_signature


def rank(record):
    # Technical failures precede semantic severity. Never accept a newly broken check.
    return (sum(not ok for ok in record["checks"].values()),
            sum(i["severity"] == "major" for i in record["review"]["issues"]),
            len(record["review"]["issues"]), -record["review"]["score"])


def choose(previous, candidate):
    if "error" in candidate:
        return False, "render failed"
    if previous is None:
        return True, "first rendered draft"
    broken = [k for k, ok in previous["checks"].items() if ok and not candidate["checks"].get(k)]
    if broken:
        return False, "regression: "+", ".join(broken)
    if rank(candidate)[1] > rank(previous)[1]:
        return False, "more major issues"
    if rank(candidate) < rank(previous):
        return True, "improved"
    return False, "no measured improvement"


def candidate(client, material, data, folder, code):
    job = material.job
    record = {"id": folder.name, "code": hashlib.sha256(code.encode()).hexdigest()}
    folder.mkdir(exist_ok=True)
    path = folder/"scene.py.txt"
    if path.exists():
        check(path.read_text("utf8") == code, "Candidate changed")
    else:
        path.write_text(code, "utf8", newline="\n")
    try:
        if not (folder/"preview.jpg").exists():
            render(material, folder, code, data["lines"], uniform(round(job["duration"]*FPS), 9))
        movie = folder/"movie.mp4"
        if (folder/"render.json").exists():
            saved = load(folder/"render.json")
            check(saved == {"movie": sha(movie), "trace": sha(folder/"trace.json")}, "Render changed")
            trace = {int(k): v for k, v in load(folder/"trace.json")["trace"].items()}
        else:
            print("Rendering", folder.name, flush=True)
            trace = render(material, folder, code, data["lines"])
            save(folder/"render.json", {"movie": sha(movie), "trace": sha(folder/"trace.json")})
        metrics = analyze(material, folder, trace)
    except RenderError as exc:
        record["error"] = str(exc)
        return record
    pictures = material.evidence(folder, trace, metrics, job["mode"] == "evidence")
    review = agents.review(client, job, folder, data, metrics, pictures, code)
    record.update(movie=sha(movie), checks=metrics["checks"], review=review,
                  evidence=[p.name for p in pictures])
    return record


def feedback(folder, record, mode):
    if "error" in record:
        return {"runtime": record["error"]}, []
    data = {"review": record["review"]}
    if mode == "evidence":
        data["measurements"] = load(folder/"measurements.json")
    return data, [folder/name for name in record["evidence"]]


def progress(run, state, stop):
    state["status"] = stop
    state["usage"] = usage(run)
    save(run/"state.json", state)
    publish(run, state)
    return state


def fork(origin, version, target, mode):
    """Freeze a rendered baseline, not its review, for a controlled comparison."""
    job = reopen(origin)
    folder = origin/f"v{version:03d}"
    entry = load(folder/"record.json")
    check(entry.get("movie") and mode in ("self", "review", "evidence"), "Expected rendered version")
    code = (folder/"scene.py.txt").read_text("utf8")
    check(hashlib.sha256(code.encode()).hexdigest() == entry["code"], "Scene changed")
    check(sha(folder/"movie.mp4") == entry["movie"], "Movie changed")
    check(sha(folder/"trace.json") == load(folder/"render.json")["trace"], "Trace changed")
    target.mkdir(parents=True, exist_ok=False)
    job["mode"] = mode
    save(target/"job.json", job)
    dest = target/"v001"
    dest.mkdir()
    for name in ("movie.mp4", "trace.json", "scene.py.txt", "preview.jpg", "render.json"):
        shutil.copyfile(folder/name, dest/name)
    for name in ("proxy.mp4", "proxy.json", "transcript.json", "plan.json"):
        if (origin/name).exists():
            shutil.copyfile(origin/name, target/name)
    save(target/"inputs.json", {"files":fingerprint(job), "job":sha(target/"job.json"),
                               "baseline":entry["movie"], "code":entry["code"],
                               "plan":sha(target/"plan.json")})


def drive(client, material, data, code, overview):
    run, job = material.run, material.job
    state = {"mode": job["mode"], "versions": [], "selected": None}
    seen, best, stale = set(), None, 0
    while True:
        signature = hashlib.sha256(code.encode()).hexdigest()
        semantic = semantic_signature(code)
        if semantic in seen:
            return progress(run, state, "unchanged")
        seen.add(semantic)
        tag = f"v{len(seen):03d}"
        folder = run/tag
        receipt = folder/"record.json"
        try:
            if receipt.exists():
                entry = load(receipt)
                check(signature == entry["code"], "Version history diverged")
                if "movie" in entry:
                    check(sha(folder/"movie.mp4") == entry["movie"], "Saved movie changed")
            else:
                entry = candidate(client, material, data, folder, code)
                save(receipt, entry)
        except Budget:
            return progress(run, state, "budget")
        promote, reason = choose(best, entry)
        state["versions"].append(dict(entry, decision=reason))
        if promote:
            best = entry
            stale = 0
            state["selected"] = tag
        elif "error" not in entry:
            stale += 1
        print(tag, reason, flush=True)
        if best and rank(best)[:3] == (0, 0, 0):
            return progress(run, state, "passed")
        if stale >= job["budget"]["stale"]:
            return progress(run, state, "plateau")
        progress(run, state, "working")
        context, pictures = feedback(folder, entry, job["mode"])
        if best and not promote:
            context["rejected"] = reason
        # A failed draft is still useful input to its author. Selection remains independent.
        if "error" not in entry and job["mode"] == "evidence":
            pictures = pictures + overview
        try:
            code = agents.repair(client, tag, data, code, context, pictures)
        except Budget:
            return progress(run, state, "budget")


@contextmanager
def exclusive(run):
    # OS locks are released on process death, unlike an existence-only lock file.
    with (run/".lock").open("a+b") as f:
        f.seek(0)
        try:
            import fcntl
        except ImportError:
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def execute(run):
    with exclusive(run):
        job = reopen(run)
        state_path = run/"state.json"
        if state_path.exists():
            state = load(state_path)
            if state["status"] not in ("working", "interrupted"):
                publish(run, state)
                return state
        client = Client(run, job["budget"])
        try:
            material = Material(job, run, prepare(job, run))
            inputs = load(run/"inputs.json")
            if "baseline" in inputs:
                check(sha(run/"plan.json") == inputs["plan"] and
                      sha(run/"v001/movie.mp4") == inputs["baseline"], "Baseline changed")
                data = load(run/"plan.json")
                code = (run/"v001/scene.py.txt").read_text("utf8")
                check(hashlib.sha256(code.encode()).hexdigest() == inputs["code"], "Code changed")
                pictures = material.overview() if job["mode"] == "evidence" else []
            else:
                data, pictures = agents.plan(client, material)
                code = agents.write(client, data, pictures)
            return drive(client, material, data, code, pictures)
        except (Exception, KeyboardInterrupt) as exc:
            state = load(state_path) if state_path.exists() else dict(
                mode=job["mode"], versions=[], selected=None)
            if isinstance(exc, Budget):
                return progress(run, state, "budget")
            state["failure"] = type(exc).__name__
            progress(run, state, "interrupted")
            raise
