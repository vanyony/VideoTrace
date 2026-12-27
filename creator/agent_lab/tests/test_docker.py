"""Opt-in integration test. No internet or model account required."""
import os
import tempfile
import unittest
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image

from ..job import save, initialize
from ..media import Material, prepare, images
from ..render import render, analyze, RenderError


@unittest.skipUnless(os.getenv("LAB_DOCKER_TEST") == "1", "opt-in Docker test")
class DockerTest(unittest.TestCase):
    def test_review_probe(self):
        from ..probes import probe
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"frame-12.jpg"
            Image.new("RGB", (30, 20)).save(path)
            self.assertEqual(probe("print(times, frames[0].size, len(source))", [path], "abc").strip(),
                             "[0.5] (30, 20) 3")
            self.assertIn("ZeroDivisionError", probe("print(1/0)", [], ""))

    def test_offline_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            writer = ff.write_frames(str(root/"source.mp4"), (320, 240), fps=24, codec="libx264")
            writer.send(None)
            for i in range(96):
                writer.send(Image.new("RGB",(320,240),(30+i*2,80,100)).tobytes())
            writer.close()
            save(root/"job.json",dict(brief="exercise", source="source.mp4", window=[1,3],
                                      composition="direct",inserts=[1,1,1],duration=2,subtitles=[[0,2,"字幕"]]))
            run = root/"run"
            job = initialize(root/"job.json",run)
            mat = Material(job,run,prepare(job,run))
            code = """
from PIL import Image,ImageDraw
def frame(t):
    im=Image.new("RGB",(1280,720),"#192a3a")
    if .5<=t<1.5:
        im.paste(source_frame(t+.5),(0,0))
    ImageDraw.Draw(im).line((0,650,900,650),fill="red",width=5)
    return im
"""
            render(mat,run,code,job["subtitles"],[0,12,25])
            self.assertTrue((run/"preview.jpg").exists())
            trace = render(mat,run,code,job["subtitles"])
            self.assertEqual(trace,{i:i-12 for i in range(12,36)})
            report = analyze(mat,run,trace)
            self.assertTrue(all(report["checks"].values()))
            self.assertEqual(report["source"][0]["start"],1)
            self.assertTrue(report["subtitleEdgeRanges"])
            cinema = images(run/"movie.mp4",[12,35],(1280,720))
            src = mat.source([0,23])
            for i in cinema:
                self.assertLess(abs(cinema[i].getpixel((120,100))[0]-src[i-12].getpixel((120,100))[0]),6)
            self.assertGreaterEqual(len(mat.evidence(run,trace,report,True)),2)
            with self.assertRaises(RenderError):
                render(mat,run,"def frame(t): return source_frame(5)",job["subtitles"],[0])
            mat.job["composition"] = "timeline"
            code = """
from PIL import Image
CUTS=[[.5,1.5,1,[0,0,320,240],None]]
def frame(t): return Image.new('RGB',(1280,720),'#29445b')
"""
            self.assertEqual(render(mat,run,code,job["subtitles"]),trace)
            self.assertEqual(analyze(mat,run,trace)["subtitleEdgeRanges"],[])
            with self.assertRaisesRegex(RenderError, "Copy cached images"):
                render(mat,run,code+"""
canvas = Image.new("RGB",(1280,720))
def frame(t):
    canvas.putpixel((int(t*24),0),(255,0,0))
    return canvas
""",job["subtitles"],[0,24])
