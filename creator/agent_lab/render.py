"""Docker-only execution; no bind mounts, credentials or network in the worker."""
import base64
import json
import os
import subprocess
import threading
from pathlib import Path
from uuid import uuid4

import imageio_ffmpeg as ff
import numpy as np

from .job import FPS, SIZE, MARGIN, check, load, save
from .measure import WIDTH, HEIGHT, scan_frames, source_spans, runs
from .timeline import from_code

WORKER = Path(__file__).with_name("sandbox")/"worker.py"


class RenderError(Exception):
    pass


def docker_command(name, tmp_mb):
    return ["docker", "run", "--rm", "--pull=never", "--name", name, "-i", "--network=none",
            "--read-only", "--user=65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=64", "--cpus=3", "--memory=2048m",
            f"--tmpfs=/tmp:rw,noexec,nosuid,size={tmp_mb}m", "-e", "OPENBLAS_NUM_THREADS=1",
            os.getenv("LAB_IMAGE", "videotrace-lab:local"), "python", "-IB", "-c",
            WORKER.read_text("utf8")]


def invoke(payload, timeout, tmp_mb, *, worker=WORKER, output_limit=192 << 20):
    name = "vt-lab-"+uuid4().hex
    command = docker_command(name, tmp_mb)
    command[-1] = worker.read_text("utf8")
    proc = subprocess.Popen(command, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = bytearray(), bytearray()
    overflow = threading.Event()

    def read(pipe, buffer, cap):
        with pipe:
            while chunk := pipe.read(65536):
                if len(buffer)+len(chunk) > cap:
                    overflow.set()
                    proc.kill()
                    break
                buffer.extend(chunk)

    def send():
        try:
            with proc.stdin:
                proc.stdin.write(payload)
        except (BrokenPipeError, OSError):
            pass

    threads = [threading.Thread(target=read, args=(proc.stdout, out, output_limit)),
               threading.Thread(target=read, args=(proc.stderr, err, 1 << 20)),
               threading.Thread(target=send)]
    for worker in threads:
        worker.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.wait()
        raise RenderError("Render timeout. Simplify frame generation.") from exc
    finally:
        for worker in threads:
            worker.join()
        if proc.returncode:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)
    if overflow.is_set():
        raise RenderError("Worker output exceeded limit")
    if proc.returncode:
        if proc.returncode == 125:
            raise RuntimeError("Docker could not start the isolated worker. Check LAB_IMAGE.")
        raise RenderError(err.decode(errors="replace")[-1800:])
    return bytes(out)


def render(material, folder, code, lines, samples=()):
    job, info = material.job, material.info
    count = round(job["duration"]*FPS)
    try:
        cuts = from_code(code, job, info)
    except (SyntaxError, ValueError, TypeError, RecursionError) as exc:
        raise RenderError(f"Invalid CUTS / scene: {exc}") from exc
    if cuts:
        save(folder/"cuts.json", cuts)
    check(len(samples) <= 12 and all(0 <= i < count for i in samples), "Invalid preview range")
    request = dict(proxy=info, fps=FPS, count=count, size=SIZE, margin=MARGIN, code=code, lines=lines, cuts=cuts,
                   samples=list(samples), font=base64.b64encode(Path(job["font"]).read_bytes()).decode())
    proxy = material.run/"proxy.mp4"
    if info:
        if proxy.stat().st_size > 220 << 20:
            raise ValueError("Use a shorter source window (proxy > 220 MiB)")
        request["movie"] = base64.b64encode(proxy.read_bytes()).decode()
    data = invoke(json.dumps(request).encode(), job["budget"]["timeout"], 512)
    header, _, raw = data.partition(b"\n")
    if len(header) > 2_000_000 or not raw:
        raise RenderError("Invalid worker response")
    if samples:
        if not raw.startswith(b"\xff\xd8"):
            raise RenderError("Expected JPEG preview")
        (folder/"preview.jpg").write_bytes(raw)
        return
    if raw[4:8] != b"ftyp":
        raise RenderError("Expected MP4")
    metadata = json.loads(header)
    trace = {int(k): v for k, v in metadata["trace"].items()}
    if not all(info and type(v) is int and 0 <= v < info["frames"] and 0 <= k < count
               for k, v in trace.items()):
        raise RenderError("Invalid source trace")
    save(folder/"trace.json", metadata)
    (folder/"movie.mp4").write_bytes(raw)
    return trace


def analyze(material, folder, trace):
    count = round(material.job["duration"]*FPS)
    reader = ff.read_frames(str(folder/"movie.mp4"), pix_fmt="gray", bpp=1,
                            output_params=["-vf", f"scale={WIDTH}:{HEIGHT}"])
    try:
        meta = next(reader)
        check(meta["fps"] == FPS and meta["source_size"] == SIZE, "Unexpected output format")
        stream = (np.frombuffer(data, np.uint8).reshape(HEIGHT, WIDTH) for data in reader)
        report = scan_frames(stream, FPS, count)
    finally:
        reader.close()
    report.pop("changes")
    risk = set(load(folder/"trace.json")["risk"])
    report["subtitleEdgeRanges"] = list(runs((i in risk for i in range(count)), 3))
    checks = {"visible": not report["dark"]}
    if material.info:
        info = material.info
        spans = source_spans(sorted(trace.items()), count, info["frames"])
        for s in spans:
            s["start"] = info["start"]+s["sourceFirst"]/FPS
            s["end"] = info["start"]+(s["sourceLast"]+1)/FPS
        amount, low, high = material.job["inserts"]
        checks.update(clip_count=len(spans) == amount, seconds=low <= len(trace)/FPS <= high,
                      distinct=len(set(trace.values())) == len(trace),
                      normal_speed=bool(spans) and all(trace[k]-trace[k-1] == 1
                                                       for k in trace if k-1 in trace))
        report.update(source=spans, seconds=len(trace)/FPS)
        if (folder/"cuts.json").exists():
            cuts = load(folder/"cuts.json")
            report["compositing"] = [{"outputFrames":[c["first"],c["stop"]],
                                      "fullSource":c["crop"] is None,
                                      "outputBox":c["place"]} for c in cuts]
            if (material.run/"mapping.json").exists():
                mapping = load(material.run/"mapping.json")
                checks["selected_ranges"] = (len(cuts)==len(mapping) and all(
                    c["first"]==round(m["outputSec"]*FPS) and c["index"]==m["reelFrame"]
                    and c["stop"]-c["first"]==m["frames"] and c["crop"] is None
                    for c,m in zip(cuts,mapping)))
    report["checks"] = checks
    save(folder/"measurements.json", report)
    return report
