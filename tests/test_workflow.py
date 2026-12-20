import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from examples.offline_demo import SKILL, make_demo
from inspect_video import find_tool
from prepare_submission import validate
from subtitle_tools import clean_text
from verify_submission import compare


class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.directory = Path(temp.name) / "test video"
        cls.manifest = make_demo(cls.directory)
        m = cls.manifest
        cls.seen = dict(video="video.mp4", upload_complete=True, title=m["title"],
                        description=m["description"], type="自制", category="软件应用",
                        linked_topic="", tags=m["tags"], scheduled=False, submitted=False,
                        supported_covers=["4:3", "16:9"], cover_preview_ok=True,
                        covers={k: v["sha256"] for k, v in m["covers"].items()},
                        draft_status="saved", editor_open=True)

    def test_review_requires_evidence(self):
        self.assertTrue(compare(self.manifest, self.seen)["review_ready"])
        for change in (dict(upload_complete=False), dict(title="作者改过的标题"),
                       dict(linked_topic="上一期"), dict(draft_status=None),
                       dict(submitted=True), dict(scheduled=True), dict(covers={}),
                       dict(editor_open=False)):
            with self.subTest(change=change):
                self.assertFalse(compare(self.manifest, self.seen | change)["review_ready"])

    def test_wrong_asset_and_unsafe_plan(self):
        for change in (dict(submitted=True), dict(scheduled=True), dict(stop="publish"),
                       dict(video=dict(path="video.mp4", sha256="0" * 64)),
                       dict(covers={"16:9": self.manifest["covers"]["4:3"]}),
                       dict(description="00:05 片长之外的章节")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(self.manifest | change, self.directory)

    def test_topic_and_author_title(self):
        event = dict(name="演示", topic="演示", suffix="【演示】", checked="2026-01-01",
                     url="https://www.bilibili.com/", rules="https://www.bilibili.com/")
        plan = self.manifest | dict(submission_mode="specified_event", event=event,
                                    title_source="author", ai_note="合成配音")
        self.assertFalse(compare(plan, self.seen | dict(linked_topic="演示", ai_checked=True))["review_ready"])
        plan["title"] += event["suffix"]
        seen = self.seen | dict(title=plan["title"], ai_checked=True)
        self.assertFalse(compare(plan, seen)["review_ready"])
        self.assertTrue(compare(plan, seen | dict(linked_topic="演示"))["review_ready"])
        pending = plan | dict(submission_mode="discover_event", event_confirmed=False)
        self.assertFalse(compare(pending, seen | dict(linked_topic="演示"))["review_ready"])

    def test_caption_outputs_and_check_only(self):
        self.assertEqual(clean_text("试试，C#！", ["C#"]), "试试 C#")
        self.assertEqual(clean_text("GPT 6.3 Astra，版本 2.0！"), "GPT 6.3 Astra 版本 2.0")
        src = self.directory / "in.json"
        cues = [{"start": 0, "end": 1.7, "text": "看，GPT-6.3！比例 4:3。"}]
        src.write_text(json.dumps({"cues": cues}), encoding="utf-8")
        cli = [sys.executable, "-X", "utf8", str(SKILL / "scripts/subtitle_tools.py")]
        self.assertEqual(subprocess.run([*cli, src], capture_output=True).returncode, 2)
        out = self.directory / "captions"
        subprocess.run([*cli, src, "--out-dir", out], check=True, capture_output=True)
        self.assertIn("看 GPT 6.3 比例 4 3", (out / "in.srt").read_text(encoding="utf-8-sig"))
        subprocess.run([*cli, out / "in.cues.json", "--compare", out / "in.srt",
                        out / "in.ass", "--duration", "2"], check=True, capture_output=True)

    def test_gain_uses_the_actual_decoded_waveform(self):
        src, out = self.directory / "voice.wav", self.directory / "mix.wav"
        samples = np.array([0, 4096, -8192, 2048] * 1000 + [0] * 4000, dtype="<i2")
        with wave.open(str(src), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", ""))
            f.writeframes(samples.tobytes())
        subprocess.run([sys.executable, "-X", "utf8", SKILL / "scripts/adjust_narration.py",
                        src, out, "--silence", "0.5", "1"], check=True, capture_output=True)
        raw = subprocess.check_output([find_tool("ffmpeg"), "-v", "error", "-i", out,
                                       "-f", "f32le", "pipe:1"])
        np.testing.assert_allclose(np.frombuffer(raw, dtype="<f4"), samples / 32768.0 * 1.1,
                                   atol=1e-7)
