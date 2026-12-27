import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from .. import agents, engine, media, model, render
from ..job import initialize, load, reopen, save, sha, timeline
from ..measure import scan_frames, source_spans
from ..timeline import signature, normalize, from_code


class Lab(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run = self.root/"run"
        self.path = self.root/"task.json"
        (self.root/"font").write_bytes(b"font")
        self.job = dict(brief="test", duration=4, font="font", subtitles=[[0, 2, "a"]])
        save(self.path, self.job)

    def test_inputs(self):
        job = initialize(self.path, self.run)
        self.assertEqual(reopen(self.run), job)
        with self.assertRaises(FileExistsError):
            initialize(self.path, self.run)
        (self.root/"font").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            reopen(self.run)

    def test_invalid(self):
        for bad in [dict(duration=0), dict(mode="other"), dict(budget={"stale": 0}),
                    dict(inserts=[1, 1, 2]), dict(extra=True)]:
            save(self.path, self.job | bad)
            with self.assertRaises(ValueError):
                initialize(self.path, self.run)

    def test_cues(self):
        for lines in [[], [[-1,1,"a"]], [[0,2,"a"],[1,3,"b"]], [[0,5,"c"]]]:
            with self.assertRaises(ValueError):
                timeline(lines, 4)

    def test_subtitle_search(self):
        path = self.root/"test.vtt"
        path.write_text("WEBVTT\n\n00:01.000 --> 00:02.900\nSee <b>Him</b>\n\n"
                        "00:00:05,500 --> 00:00:07,000\nlong\nwave\n", encoding="utf8")
        save(self.root/"transcript.json", media.transcript(path, (3, 8)))
        mat = media.Material({}, self.root, None)
        self.assertEqual(mat.search("WAVE"), [[5.5, 7, "long wave"]])
        self.assertEqual(mat.search("him"), [])

    def test_sparse(self):
        self.assertEqual(media.uniform(2, 9), [0, 1])
        mat = media.Material({}, self.root, dict(start=90, frames=240))
        with self.assertRaises(ValueError):
            mat.inspect([89], self.root/"test.jpg")

    def test_worker_flags(self):
        cmd = render.docker_command("test", 512)
        for flag in ["--network=none","--read-only","--cap-drop=ALL","--user=65534",
                     "--security-opt=no-new-privileges","--pull=never"]:
            self.assertIn(flag, cmd)
        self.assertFalse({"--privileged", "--mount", "-v"}.intersection(cmd))

    def test_detection(self):
        a = np.zeros((270, 480), dtype=np.uint8)
        b = a.copy()
        b[80:85, :300] = 160
        result = scan_frames([a]*12+[b]*12, 24, 24)
        self.assertEqual(result["jumps"][0]["frame"], 12)
        self.assertEqual(result["dark"], [(0, 12)])
        with self.assertRaises(ValueError):
            scan_frames([a], 24, 4)

    def test_trace(self):
        spans = source_spans([(0,0),(1,0),(2,2),(5,3),(6,2)], 7, 4)
        self.assertEqual(spans[0]["longestHold"], 2)
        self.assertEqual(spans[1]["backwards"], 1)
        with self.assertRaises(ValueError):
            source_spans([(0,4)], 2, 4)

    def test_receipts(self):
        job = initialize(self.path, self.run)
        client = model.Client(self.run, job["budget"] | {"calls": 1})
        client.key, client.url = "test-credential", "https://example.invalid"
        with patch.object(model.requests, "post") as post:
            resp = post.return_value.__enter__.return_value
            resp.status_code = 200
            resp.json.return_value = dict(model="deepseek-flash", usage={"total_tokens":20},
                choices=[dict(finish_reason="stop",message={"content":"yes"})])
            self.assertEqual(client.ask("a", "test"), "yes")
            self.assertEqual(client.ask("a", "test"), "yes")
            with self.assertRaises(ValueError):
                client.ask("a", "changed")
            with self.assertRaises(model.Budget):
                client.ask("b", "test")
            self.assertEqual(post.call_count, 1)
        self.assertNotIn(client.key, (self.run/"calls/a.json").read_text())

    def test_unknown_status(self):
        job = initialize(self.path, self.run)
        client = model.Client(self.run, job["budget"])
        (client.folder/"a.pending").touch()
        with patch.object(model.requests, "post") as post, self.assertRaises(RuntimeError):
            client.ask("a", "test")
        post.assert_not_called()

    def test_review(self):
        self.assertEqual(model.parse('```json\n{"ok":true}\n```'), {"ok": True})
        self.assertEqual(model.clean("Python\nx=1"), "x=1")
        with self.assertRaises(ValueError):
            agents.validate_review({"score":101,"issues":[]}, 12)
        with self.assertRaises(ValueError):
            agents.apply_changes("abcabc", {"changes":[{"old":"abc","new":"xy"}]})

    def test_regression(self):
        old = dict(checks=dict(speed=True, visible=False), review=dict(score=40, issues=[]))
        new = dict(checks=dict(speed=False, visible=True), review=dict(score=99, issues=[]))
        self.assertFalse(engine.choose(old, new)[0])

    def test_comments(self):
        self.assertEqual(signature("x=3"), signature("# fixed\nx = 3"))
        self.assertNotEqual(signature("x=3"), signature("x=4"))

    def test_edit_decisions(self):
        job = dict(composition="timeline", inserts=[2,2,3], duration=5)
        info = dict(start=30, frames=120, width=480, height=360)
        a = [0,1,30,[0,0,600,480],None]
        b = [2,3,34,[600,0,1280,630],[100,100,400,300]]
        cuts = from_code("CUTS = "+repr([a,b]),job,info)
        self.assertEqual(cuts[1]["index"],96)
        for bad in ([a], [a,b[:2]+[30.5]+b[3:]], [a,[1,2]+b[2:]],
                    [a,b[:3]+[[0,0,600,640],None]], [a,b[:2]+[34.1]+b[3:]]):
            with self.assertRaises(ValueError):
                normalize(bad,job,info)
        with self.assertRaises(ValueError):
            from_code("CUTS=unknown()",job,info)
        with self.assertRaises(ValueError):
            normalize([a,b],job | {"cue_windows":[[0,1],[3,5]]},info)

    def test_rewrite(self):
        class Client:
            def structured(self,*args):
                raise TypeError("not a patch")
            def ask(self,tag,*args):
                return "Python\nx=3"
        data = dict(context="task",plan="story",lines=[])
        self.assertEqual(agents.repair(Client(),"v001",data,"x=2",{},[]),"x=3")

    def test_drive_recover_and_replay(self):
        job = initialize(self.path, self.run)
        mat = SimpleNamespace(run=self.run, job=job)
        def step(client, material, data, folder, code):
            folder.mkdir()
            entry = {"id":folder.name, "code":engine.hashlib.sha256(code.encode()).hexdigest()}
            if code == "broken":
                return entry | {"error":"bad"}
            (folder/"movie.mp4").write_bytes(code.encode())
            save(folder/"measurements.json", {})
            review = dict(score=90, issues=[])
            return entry | dict(checks=dict(ok=code=="pass"), movie=sha(folder/"movie.mp4"),
                                review=review, evidence=[])
        with patch.object(engine,"candidate",side_effect=step) as make:
            for _ in range(2):
                with patch.object(agents,"repair",side_effect=["draft","pass"]):
                    state = engine.drive(None, mat, {}, "broken", [])
                    self.assertEqual(state["selected"],"v003")
                    self.assertEqual((self.run/"selected.mp4").read_bytes(),b"pass")
            self.assertEqual(make.call_count,3)
        self.assertEqual(load(self.run/"state.json")["status"],"passed")
