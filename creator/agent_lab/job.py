"""Job contracts, immutable inputs and atomic run records."""
import hashlib
import json
import math
import os
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
FPS = 24
SIZE = (1280, 720)
MARGIN = 90


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


def save(path, value):
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), "utf8")
    tmp.replace(path)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def timeline(lines, duration):
    check(isinstance(lines, list) and lines, "Expected nonempty subtitle timeline")
    end = 0
    for row in lines:
        check(isinstance(row, list) and len(row) == 3, "Expected [start,end,text]")
        a, b, text = row
        check(number(a) and number(b) and end <= a < b <= duration, "Invalid/overlapping cue")
        check(isinstance(text, str) and text.strip() and len(text) <= 100, "Invalid cue text")
        end = b
    return lines


def job_from(path, mode=None):
    path = path.resolve()
    job = load(path)
    allowed = {"brief", "duration", "subtitles", "source", "window", "transcript",
               "inserts", "font", "mode", "budget", "credit", "composition", "cue_windows"}
    check(isinstance(job, dict) and not set(job)-allowed, "Unknown job field")
    check(isinstance(job.get("brief"), str) and job["brief"].strip(), "Missing brief")
    duration = job["duration"]
    check(number(duration) and duration > 0 and duration*FPS == int(duration*FPS),
          "Duration must be a positive whole number of frames")
    job["mode"] = mode or job.get("mode", "evidence")
    check(job["mode"] in ("self", "review", "evidence"), "Unknown mode")
    budget = job.get("budget", {})
    defaults = {"calls": 14, "tokens": 160000, "stale": 2, "timeout": 900}
    check(isinstance(budget, dict) and not set(budget)-set(defaults), "Unknown budget field")
    job["budget"] = defaults | budget
    check(all(type(x) is int and x > 0 for x in job["budget"].values()), "Invalid budget")
    job.setdefault("font", os.getenv("LAB_FONT") or "C:/Windows/Fonts/msyh.ttc")
    for key in ("font", "source", "transcript"):
        if key in job:
            p = (path.parent/job[key]).resolve()
            check(p.is_file(), f"Missing {key}: {p}")
            job[key] = str(p)
    if "subtitles" in job:
        lines = job["subtitles"]
        if isinstance(lines, str):
            lines = load(path.parent/lines)
        job["subtitles"] = timeline(lines, duration)
    if "source" in job:
        job.setdefault("composition", "timeline")
        check(job["composition"] in ("timeline", "direct"), "Unknown composition")
        start, end = job["window"]
        check(number(start) and number(end) and 0 <= start < end and
              (end-start)*FPS >= 1, "Expected source window [start,end] in seconds")
        amount, low, high = job.get("inserts", [1, 1/FPS, duration])
        check(type(amount) is int and amount > 0 and number(low) and number(high)
              and 0 < low <= high <= duration and amount*2 <= high*FPS,
              "Invalid [clip count, minimum total seconds, maximum total seconds]")
        job["inserts"] = [amount, low, high]
        if "cue_windows" in job:
            windows = job["cue_windows"]
            check(job["composition"] == "timeline" and isinstance(windows, list)
                  and len(windows) == amount, "Expected one timeline window per insert")
            previous = total = 0
            for left, right in windows:
                check(number(left) and number(right) and previous <= left < right <= duration,
                      "Invalid output window")
                total += right-left
                previous = right
            check(total+1e-7 >= low, "Output windows too short for inserts")
    else:
        check(not {"window", "inserts", "transcript", "composition", "cue_windows"}.intersection(job),
              "Source required")
    return job


def fingerprint(job):
    return {key: sha(Path(job[key])) for key in ("font", "source", "transcript") if key in job}


def initialize(path, run, mode=None):
    job = job_from(path, mode)
    signature = fingerprint(job)
    run.mkdir(parents=True, exist_ok=False)
    save(run/"job.json", job)
    save(run/"inputs.json", {"files": signature, "job": sha(run/"job.json")})
    return job


def reopen(run):
    job = load(run/"job.json")
    stored = load(run/"inputs.json")
    check(sha(run/"job.json") == stored["job"] and fingerprint(job) == stored["files"],
          "Inputs changed. Start a new run.")
    return job
