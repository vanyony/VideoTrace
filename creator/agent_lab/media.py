"""Offline, time-addressed observation tools shared by the two roles."""
import math
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont

from .job import FPS, SIZE, check, load, number, save, sha


def transcript(path, window):
    def seconds(t):
        value = 0
        for field in t.replace(",", ".").split(":"):
            value = value*60 + float(field)
        return value

    data = path.read_text("utf-8-sig")
    rows = []
    for block in re.split(r"\n\s*\n", data):
        times = re.search(r"([\d:.,]+)\s+-->\s+([\d:.,]+)[^\n]*\n(.+)", block, re.S)
        if times:
            a, b = map(seconds, times.group(1, 2))
            if a < window[1] and b > window[0]:
                rows.append([a, b, re.sub("<[^>]+>", "", " ".join(times[3].split()))])
    return rows


def probe(path):
    reader = ff.read_frames(str(path))
    try:
        return next(reader)
    finally:
        reader.close()


def prepare(job, run):
    if "source" not in job:
        return None
    movie = run/"proxy.mp4"
    record = run/"proxy.json"
    if record.exists():
        info = load(record)
        check(sha(movie) == info["hash"], "Source proxy changed")
        return info
    a, b = job["window"]
    size = probe(job["source"])["size"]
    ratio = min(1, 854/size[0], 480/size[1])
    w, h = [max(2, round(v*ratio/2)*2) for v in size]
    count = round((b-a)*FPS)
    tmp = run/"proxy.tmp.mp4"
    subprocess.run([ff.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror", "-y",
                    "-ss", str(a), "-i", job["source"], "-an", "-frames:v", str(count),
                    "-vf", f"fps={FPS},scale={w}:{h}", "-g", str(FPS), "-preset", "veryfast",
                    "-c:v", "libx264", "-crf", "16", str(tmp)], check=True)
    check(ff.count_frames_and_secs(str(tmp))[0] == count, "Source window extends beyond media")
    tmp.replace(movie)
    info = dict(start=a, frames=count, width=w, height=h, hash=sha(movie))
    save(record, info)
    if "transcript" in job:
        save(run/"transcript.json", transcript(Path(job["transcript"]), job["window"]))
    return info


def images(movie, keys, size):
    """Decode sparse frames once in timeline order. Return by exact frame number."""
    wanted = set(keys)
    check(wanted and min(wanted) >= 0, "Invalid frame request")
    reader = ff.read_frames(str(movie))
    try:
        meta = next(reader)
        check(tuple(meta["size"]) == tuple(size) and meta["fps"] == FPS, "Unexpected media")
        result = {}
        for i, raw in enumerate(reader):
            if i in wanted:
                result[i] = Image.frombytes("RGB", size, raw)
                if len(result) == len(wanted):
                    return result
    finally:
        reader.close()
    raise ValueError("Missing requested frame")


def sheet(pairs, dest, columns=3, width=400):
    height = max(1, round(width*pairs[0][1].height/pairs[0][1].width))
    cols = min(len(pairs), columns)
    canvas = Image.new("RGB", (width*cols, (height+26)*math.ceil(len(pairs)/cols)), "#101821")
    draw = ImageDraw.Draw(canvas)
    for i, (label, image) in enumerate(pairs):
        x, y = i%cols*width, (i//cols)*(height+26)
        draw.text((x+6, y+3), label, fill="white", font=ImageFont.load_default(size=17))
        canvas.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, y+26))
    canvas.save(dest, quality=93)


def uniform(count, samples):
    n = min(count, samples)
    return [int((i+.5)*count/n) for i in range(n)]


class Material:
    def __init__(self, job, run, info):
        self.job, self.run, self.info = job, run, info
        self.cues = load(run/"transcript.json") if (run/"transcript.json").exists() else []

    def search(self, query):
        check(isinstance(query, str) and query.strip(), "Empty transcript query")
        return [row for row in self.cues if query.casefold() in row[2].casefold()][:15]

    def source(self, keys):
        return images(self.run/"proxy.mp4", keys, (self.info["width"], self.info["height"]))

    def overview(self):
        if not self.info:
            return []
        keys = uniform(self.info["frames"], min(100, max(8, math.ceil(self.info["frames"]/FPS/3))))
        pics = self.source(keys)
        result = []
        for start in range(0, len(keys), 50):
            dest = self.run/f"overview-{start}.jpg"
            sheet([(f"{self.info['start']+k/FPS:.2f}s", pics[k]) for k in keys[start:start+50]],
                  dest, 5, 240)
            result.append(dest)
        return result

    def inspect(self, times, dest, crop=None):
        check(1 <= len(times) <= 9 and all(number(t) for t in times), "Expected 1-9 times")
        keys = [round((t-self.info["start"])*FPS) for t in times]
        check(min(keys) >= 0 and max(keys) < self.info["frames"], "Outside source window")
        pics = self.source(keys)
        if crop is not None:
            l, t, r, b = crop
            check(all(type(x) is int for x in crop) and 0 <= l < r <= self.info["width"]
                  and 0 <= t < b <= self.info["height"], "Crop outside source")
            pics = {k: p.crop(crop) for k, p in pics.items()}
        sheet([(f"{self.info['start']+k/FPS:.2f}s", pics[k]) for k in keys], dest, 3,
              min(500, max(1, round(360*pics[keys[0]].width/pics[keys[0]].height))))

    def evidence(self, folder, trace, report, enhanced):
        count = report["frames"]
        sample = uniform(count, 24)
        pairs = {}
        if enhanced:
            for span in report.get("source", []):
                a, b = span["first"], span["last"]
                for i in uniform(b-a+1, 3):
                    pairs[a+i] = trace[a+i]
        jumps = sorted({k for j in report["jumps"][:2] for k in (j["frame"]-1, j["frame"])})
        risks = sorted(report.get("subtitleEdgeRanges", []), key=lambda x:x[0]-x[1])[:3]
        bottom = [(a+b)//2 for a,b in risks] if enhanced else []
        keys = set(sample) | set(pairs) | set(jumps if enhanced else []) | set(bottom)
        pics = images(folder/"movie.mp4", keys, SIZE)
        result = []
        for i in range(0, len(sample), 12):
            out = folder/f"overview-{i}.jpg"
            sheet([(f"{k/FPS:.3f}s", pics[k]) for k in sample[i:i+12]], out, 3, 480)
            result.append(out)
        if enhanced and jumps:
            out = folder/"changes.jpg"
            sheet([(f"{k/FPS:.3f}s", pics[k]) for k in jumps], out, 2, 640)
            result.append(out)
        if bottom:
            out = folder/"subtitle-zone.jpg"
            rows = []
            for k in bottom:
                pic = pics[k].crop((0, 530, 1280, 720))
                ImageDraw.Draw(pic).line((0, 99, 1279, 99), fill="#ff5252", width=2)
                rows.append((f"{k/FPS:.3f}s  |  below red = subtitles only", pic))
            sheet(rows, out, 1, 1280)
            result.append(out)
        if pairs:
            src = self.source(pairs.values())
            for i in range(0, len(pairs), 3):
                panels = []
                for k in list(pairs)[i:i+3]:
                    s = pairs[k]
                    panel = Image.new("RGB", (1440, 475), "#09141f")
                    left = fit(src[s], 640, 450)
                    panel.paste(left, ((640-left.width)//2, 25+(450-left.height)//2))
                    panel.paste(pics[k].resize((800, 450)), (640, 25))
                    panels.append((f"Source {self.info['start']+s/FPS:.3f}s   |   Output {k/FPS:.3f}s", panel))
                dest = folder/f"match-{i//3}.jpg"
                sheet(panels, dest, 1, 1440)
                result.append(dest)
        return result


def fit(pic, w, h):
    factor = min(w/pic.width, h/pic.height)
    return pic.resize((round(pic.width*factor), round(pic.height*factor)), Image.Resampling.LANCZOS)
