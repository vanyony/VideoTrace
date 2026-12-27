"""Passed to the sandbox interpreter via -c. Never import scene code on the host."""
import base64
import contextlib
import functools
import io
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def run():
    job = json.load(sys.stdin)
    info, fps = job["proxy"], job["fps"]
    Path("/tmp/font.ttc").write_bytes(base64.b64decode(job.pop("font")))
    if info:
        Path("/tmp/input.mp4").write_bytes(base64.b64decode(job.pop("movie")))
    trace = {}
    subtitle_risk = []
    current = None

    @functools.lru_cache(maxsize=4)
    def chunk(second):
        return subprocess.check_output([
            ff.get_ffmpeg_exe(), "-v", "error", "-threads", "1", "-ss", str(second),
            "-i", "/tmp/input.mp4", "-frames:v", str(fps), "-threads", "1", "-f",
            "rawvideo", "-pix_fmt", "rgb24", "-"])

    def source_frame(seconds):
        if not info or current is None:
            raise ValueError("Use source_frame only inside frame(t) with an available source")
        index = round((seconds-info["start"])*fps)
        if not 0 <= index < info["frames"]:
            raise ValueError(f"Source time outside supplied window: {seconds}")
        if current in trace:
            raise ValueError("Only one source frame per output frame")
        trace[current] = index
        w, h = info["width"], info["height"]
        pos = index % fps * w*h*3
        return Image.frombytes("RGB", (w, h), chunk(index//fps)[pos:pos+w*h*3])

    ns = {"__name__": "scene"}
    if not job["cuts"]:
        ns["source_frame"] = source_frame
    exec(compile(job["code"], "scene.py", "exec"), ns)
    fonts = [ImageFont.truetype("/tmp/font.ttc", n) for n in (30, 27, 24, 21)]

    def paint(i):
        nonlocal current
        current = i
        t = i/fps
        image = ns["frame"](t).convert("RGB")
        if image.size != tuple(job["size"]):
            raise ValueError(f"frame({t}) returned {image.size}, expected {job['size']}")
        for cut in job["cuts"] or []:
            if cut["first"] <= i < cut["stop"]:
                src = source_frame(info["start"]+(cut["index"]+i-cut["first"])/fps)
                if cut["crop"]:
                    src = src.crop(cut["crop"])
                l, top, r, b = cut["place"]
                scale = min((r-l)/src.width, (b-top)/src.height)
                src = src.resize((max(1,round(src.width*scale)), max(1,round(src.height*scale))),
                                 Image.Resampling.LANCZOS)
                image.paste(src, ((l+r-src.width)//2, (top+b-src.height)//2))
                break
        strip = image.crop((0, image.height-job["margin"], image.width, image.height))
        edge = strip.convert("L").filter(ImageFilter.FIND_EDGES).crop((2, 2, strip.width-2, strip.height-2))
        if sum(edge.histogram()[70:]) > 35:
            subtitle_risk.append(i)
        draw = ImageDraw.Draw(image)
        for a, b, text in job["lines"]:
            if a <= t < b:
                for font in fonts:
                    if draw.textlength(text, font=font) <= image.width-64:
                        break
                else:
                    raise ValueError("Subtitle exceeds width, split the cue")
                draw.text((image.width//2, image.height-45), text, font=font,
                          anchor="mm", fill="white", stroke_width=2, stroke_fill="#081021")
                break
        return image

    if job["samples"]:
        samples = job["samples"]
        page = Image.new("RGB", (1440, 300*((len(samples)+2)//3)), "#101820")
        for j, i in enumerate(samples):
            x, y = j%3*480, j//3*300
            pic = paint(i)
            if j == 0:
                first_pixels = pic.tobytes()
            page.paste(pic.resize((480, 270)), (x, y+30))
            ImageDraw.Draw(page).text((x+5, y+2), f"{i/fps:.3f}s", font=fonts[-1], fill="white")
        # Revisit the same moment after other scenes. Mutable backgrounds and
        # unseeded randomness otherwise make previews diverge from exports.
        trace.pop(samples[0], None)
        if paint(samples[0]).tobytes() != first_pixels:
            raise ValueError("frame(t) changes when revisiting the same time. Copy cached images "
                             "before drawing, reset scene state and seed any randomness by frame.")
        buf = io.BytesIO()
        page.save(buf, format="JPEG", quality=93)
        raw = buf.getvalue()
    else:
        writer = ff.write_frames("/tmp/movie.mp4", tuple(job["size"]), fps=fps,
                                 macro_block_size=1, codec="libx264",
                                 output_params=["-crf", "16", "-threads", "2", "-movflags", "+faststart"])
        writer.send(None)
        try:
            for i in range(job["count"]):
                writer.send(paint(i).tobytes())
        finally:
            writer.close()
        raw = Path("/tmp/movie.mp4").read_bytes()
    return json.dumps(dict(trace=trace, risk=subtitle_risk)).encode()+b"\n"+raw


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        payload = run()
    sys.stdout.buffer.write(payload)
