import json
from pathlib import Path
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "ty-bilibili-studio"
sys.path.insert(0, str(SKILL / "scripts"))
from prepare_ops_brief import build_brief
from validate_ops_brief import validate


class OpsBriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "厨房 Toy"
        self.project.mkdir()
        (self.project / "toy.yaml").write_text("name: kitchen\n", encoding="utf8")
        (self.project / "PROJECT_CONTEXT.md").write_text("试玩结果来自正式版本。\n", encoding="utf8")
        self.kb = self.root / "Toy发布知识库"
        (self.kb / "knowledge").mkdir(parents=True)
        (self.kb / "knowledge" / "白皮书结构化规则.json").write_text(
            json.dumps(
                {
                    "source": {"title": "test whitepaper", "accessed": "2026-12-31"},
                    "publish": {"visibility": "public", "toyUrlMustEndWith": "/index.html"},
                    "distribution": {
                        "videoBindingPath": "发布记录 → Toy → 视频绑定",
                        "relativeToyPv": [{"format": "横屏", "reportedMultiplier": 8.6}],
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
        (self.kb / "knowledge" / "白皮书运营方法.md").write_text("历史资料\n", encoding="utf8")
        self.live = self.root / "live.json"
        self.live.write_text(
            json.dumps(
                {
                    "title": "当前活动",
                    "url": "https://www.bilibili.com/",
                    "checked_at": "2026-12-31T00:00:00+08:00",
                    "status": "verified",
                    "summary": "测试来源",
                    "claims": ["仍在投稿期"],
                },
                ensure_ascii=False,
            ),
            encoding="utf8",
        )

    def test_toy_mode_joins_fixed_and_live_sources(self):
        brief = build_brief(
            self.project,
            {},
            None,
            "增加有效试玩和复玩",
            self.kb,
            [self.live],
        )
        self.assertEqual(brief["mode"], "toy")
        self.assertEqual(brief["submission"]["mode"], "toy")
        self.assertEqual(len(brief["sources"]["fixed"]), 2)
        self.assertEqual(brief["sources"]["live"][0]["status"], "verified")
        self.assertEqual(validate(brief), [])

    def test_general_mode_does_not_emit_toy_fields(self):
        project = self.root / "普通软件演示"
        project.mkdir()
        (project / "PROJECT_CONTEXT.md").write_text("普通视频\n", encoding="utf8")
        brief = build_brief(project, {"mode": "general"}, None, "", self.kb, [])
        self.assertEqual(brief["mode"], "general")
        self.assertEqual(brief["submission"]["mode"], "normal")
        self.assertNotIn("toy_fields", brief["submission"])
        self.assertEqual(validate(brief), [])
