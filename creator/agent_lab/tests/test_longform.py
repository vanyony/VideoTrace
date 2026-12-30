import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
import imageio_ffmpeg as ff

from .. import longform as lab
from ..report import cut_details


class LongFormTests(unittest.TestCase):
    def test_schedule_rejects_overruns_and_reflows_remaining_shots(self):
        with tempfile.TemporaryDirectory() as d:
            def answer(tag,prompt,pics,validate=None,limit=None):
                if tag=="direct":
                    return validate({"clips":[{"window":i,"offset":6,"in":a,"out":a+4,
                                                "reason":"past end"} for i,a in enumerate((1,6))]})
                if tag=="slots":
                    return {"clips":[{"window":i,"offset":0,"reason":"test","usable":i!=1}
                                     for i in range(4)]}
                return validate({"plan":"revised","lines":[[0,36,"test"]]})
            windows=[dict(startMs=i*10000,context=[]) for i in range(4)]
            agent=SimpleNamespace(run=Path(d),structured=answer)
            result=lab.direct(agent,"test",windows,36)
            self.assertEqual([(c["window"],c["in"],c["out"]) for c in result["clips"]],
                             [(0,5,8),(2,17,20),(3,29,32)])

    def test_evidence_search_and_cue_overlap(self):
        index = {"scores":{"q":[0,.5,1]}, "segments":["unrelated","second","first"]}
        self.assertEqual(lab.search_video(index,"q"),["first","second"])
        self.assertEqual(lab.read_context([dict(startMs=0,endMs=5,text="a"),
                                          dict(startMs=5,endMs=10,text="b")],5,6),[(5,"b")])

    def test_source_report(self):
        span = dict(first=48,last=119,sourceFirst=72,start=3,end=6,speed=1,unique=72)
        text = cut_details(span,[dict(reelFrame=72,frames=72,startMs=3587200)])
        self.assertIn("3587.20",text)
        self.assertIn("3590.20",text)
        self.assertIn("精选卷",cut_details(span,[dict(reelFrame=73,frames=72,startMs=3587200)]))

    def test_import_asr(self):
        with tempfile.TemporaryDirectory() as d, patch.object(lab,"java",return_value={}) as call:
            src=Path(d)/"asr.json"
            cues=[dict(startMs=0,endMs=6000,text="camera")]
            src.write_text(json.dumps(cues))
            self.assertEqual(lab.index(src,["q"])[1],cues)
            call.assert_called_once_with(dict(cues=cues,queries=["q"]))

    @unittest.skipUnless(os.getenv("LAB_JAVA_TEST")=="1","requires compiled Java and FFmpeg")
    def test_live_java_adapter(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            src=root/"captions.vtt"
            src.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:04.000\n双摄微距\n\n"
                           "00:01:01.000 --> 00:01:04.000\n外壳\n",encoding="utf8")
            idx,_ = lab.index(src,["微距"])
            self.assertEqual([s["startMs"] for s in lab.search_video(idx,"微距")],[0])
            context=root/"context.json"
            idx["segments"][1]["ocrTexts"]=["处理器"]
            context.write_text(json.dumps({"segments":idx["segments"]}))
            idx,_=lab.index(context,["处理器"])
            self.assertEqual(lab.search_video(idx,"处理器")[0]["startMs"],60000)
            video=root/"source.mp4"
            writer=ff.write_frames(str(video),(320,240),fps=24,codec="libx264")
            writer.send(None)
            for i in range(240):
                writer.send(Image.new("RGB",(320,240),(i,90,20)).tobytes())
            writer.close()
            source=lambda start,end:(video,0)
            self.assertEqual(lab.inspect_video_clip(source,1000,9000,root/"sheet.jpg"),
                             [1500,2500,3500,4500,5500,6500,7500,8500])
            client=type("Offline",(),{"run":root})()
            cuts=lab.assemble(client,source,[dict(startMs=1000,endMs=9000)],
                              dict(clips=[{"window":0,"offset":1,"in":2,"out":5,"reason":"color"}],
                                   lines=[[0,6,"color"]]),"test",6,"local")
            self.assertEqual(cuts[0][:3],[2,5,0.0])
            self.assertEqual(lab.load(root/"mapping.json")[0]["startMs"],2000)
