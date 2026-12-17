import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools.install import install


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.script = install(self.base / "skills") / "scripts/archive_video_project.py"
        self.root = self.base / "多版本 工程"
        self.final = "V2_当前/09_成片与封面/主片.mp4"
        self.files = [
            self.final, "V2_当前/records/修订前/成片/主片.mp4", "V2.1/成片/新版.mp4",
            "V2_当前/素材/录屏.mp4", "V2_当前/一键渲染.cmd", "V2_当前/分镜.md",
            "V2_当前/旁白.wav", "V2_当前/封面.jpg", "V2_当前/字幕.srt",
            "V2_当前/records/验收.md", "README.md", "PROJECT_CONTEXT.md",
            "授权待查/配乐.wav", "排除/私有素材.mp4", ".env", "runtime/bin.exe",
            "model.safetensors", "storageState.json",
        ]
        for name in self.files:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name + " FFmpeg C:/Tools/ffmpeg.exe", encoding="utf8")

    def archive(self, *options, code=0):
        before = set(self.root.rglob("归档报告.json"))
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(self.script), str(self.root),
             "--current-version", "V2", "--exclude", "排除", "--note", "在副本中重剪", *options],
            capture_output=True, encoding="utf8")
        self.assertEqual(result.returncode, code, result.stderr)
        report, = set(self.root.rglob("归档报告.json")) - before
        return report.parent, json.loads(report.read_text("utf8"))

    def test_archive_and_portable_handoff(self):
        original = {name: (self.root / name).read_bytes() for name in self.files}
        first, report = self.archive()
        self.assertEqual(report["current_finals"], [self.final])
        self.assertFalse(list(first.glob("*.zip")))
        handoff = (first / "新窗口交接.md").read_text("utf8")
        for text in [self.final, "一键渲染.cmd", "在副本中重剪", "修订前", "验收.md"]:
            self.assertIn(text, handoff)
        self.assertIn("ffmpeg.exe", (first / "外部依赖与待确认.md").read_text("utf8"))
        out, second = self.archive("--package", "--no-pack", "授权待查", "--final", self.final)
        self.assertEqual(report["files_hashed"], second["files_hashed"])
        self.assertEqual((first / "新窗口交接.md").read_text("utf8"), handoff)
        restored = self.base / "搬迁后"
        with zipfile.ZipFile(second["package"]["path"]) as archive:
            archive.extractall(restored)
        docs = restored / out.relative_to(self.root)
        self.assertTrue((docs / "新窗口交接.md").is_file())
        self.assertTrue((docs / "TY_Skill快照/SKILL.md").is_file())
        entries = json.loads((docs / "项目文件清单.json").read_text("utf8"))
        self.assertEqual({e["path"] for e in entries}, set(self.files[:13]))
        for e in entries:
            path = restored / e["path"]
            if e["path"] in second["package_exclusions"]:
                self.assertFalse(path.exists())
            else:
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), e["sha256"])
        for name, data in original.items():
            self.assertEqual((self.root / name).read_bytes(), data)
        for name in self.files[12:]:
            self.assertFalse((restored / name).exists())

    def test_missing_final_blocks_package(self):
        out, report = self.archive("--final", "成片/缺失.mp4", "--package", code=2)
        self.assertIn("成片/缺失.mp4", report["review_items"])
        self.assertFalse(list(out.glob("*.zip")))
