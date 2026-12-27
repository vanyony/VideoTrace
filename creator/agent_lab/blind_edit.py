"""Apply a frozen blind review in isolation, leaving the original intact."""
import argparse
from pathlib import Path

from . import agents
from .engine import candidate, feedback
from .job import check, load, reopen, save, sha
from .media import Material, prepare
from .model import Client, usage


def edit(root, version, arm):
    job = reopen(root)
    material = Material(job, root, prepare(job, root))
    data = load(root/"plan.json")
    folder = root/version
    original = (folder/"scene.py.txt").read_text("utf8")
    record = load(folder/"record.json")
    result = load(arm/"result.json")
    check(sha(folder/"movie.mp4") == result["movie"] == record["movie"], "Movie mismatch")
    record["review"] = result["review"]
    advice, pics = feedback(folder, record, "evidence")
    run = arm/"revision"
    run.mkdir(exist_ok=True)
    client = Client(run, job["budget"])
    code = agents.repair(client, "blind", data, original, advice, pics)
    if code == original:
        report = {"status": "unchanged"}
    else:
        report = candidate(client, material, data, run/"edited", code)
    report["usage"] = usage(run)
    save(run/"result.json", report)
    print(report.get("status"), report.get("checks"), report.get("error"), report["usage"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("version")
    parser.add_argument("arm", type=Path)
    edit(**vars(parser.parse_args()))
