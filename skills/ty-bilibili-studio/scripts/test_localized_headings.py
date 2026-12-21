import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_localized_headings import parse_ass, validate


def heading(identifier="heading_001", start=0.0, end=4.0):
    source = {"id": identifier, "start": start, "end": end, "small": "REAL 2D", "large": "建筑图纸"}
    translated = {
        "id": identifier,
        "small_source": "REAL 2D",
        "large_source": "建筑图纸",
        "small_target": "REAL 2D",
        "large_target": "แบบเขียนสองมิติ",
    }
    return source, translated


def fixtures(offset=0.0):
    source, translated = heading()
    final = {
        **translated,
        "start": offset,
        "end": offset + 4.0,
    }
    ass = [
        {"kind": "small", "start": offset, "end": offset + 4.0, "text": translated["small_target"]},
        {"kind": "large", "start": offset, "end": offset + 4.0, "text": translated["large_target"]},
    ]
    return {"headings": [source]}, {"heading_translations": [translated]}, {"headingTranslations": [final]}, ass


class LocalizedHeadingTests(unittest.TestCase):
    def errors(self, source, pack, timeline, ass, offset=0.0):
        return validate(source, pack, timeline, ass, offset, 1 / 30 + 1e-6)

    def test_complete_thai_overlay_passes(self):
        self.assertEqual(self.errors(*fixtures()), [])

    def test_complete_english_overlay_passes(self):
        source, translated, timeline, ass = fixtures()
        translated["heading_translations"][0]["large_target"] = "A Complete Set of Building Plans"
        timeline["headingTranslations"][0]["large_target"] = "A Complete Set of Building Plans"
        ass[1]["text"] = "A Complete Set of Building Plans"
        self.assertEqual(self.errors(source, translated, timeline, ass), [])

    def test_reports_missing_heading(self):
        source, pack, timeline, ass = fixtures()
        source["headings"].append({"id": "heading_002", "start": 5, "end": 8, "small": "INPUT", "large": "二维输入"})
        self.assertTrue(any("missing heading ids heading_002" in error for error in self.errors(source, pack, timeline, ass)))

    def test_reports_empty_translation(self):
        source, pack, timeline, ass = fixtures()
        pack["heading_translations"][0]["large_target"] = ""
        timeline["headingTranslations"][0]["large_target"] = ""
        self.assertTrue(any("large_target is empty" in error for error in self.errors(source, pack, timeline, ass)))

    def test_reports_duplicate_ass_overlay(self):
        values = fixtures()
        values[3].append(dict(values[3][0]))
        errors = self.errors(*values)
        self.assertTrue(any("duplicated small overlay" in error for error in errors))
        self.assertTrue(any("unexpected small overlay" in error for error in errors))

    def test_accepts_explicit_global_offset(self):
        self.assertEqual(self.errors(*fixtures(offset=5.5), offset=5.5), [])

    def test_rejects_timeline_offset_over_one_frame(self):
        source, pack, timeline, ass = fixtures(offset=0.05)
        errors = self.errors(source, pack, timeline, ass)
        self.assertTrue(any("timeline start differs" in error for error in errors))

    def test_repeated_text_at_different_times_is_allowed(self):
        first, pack_1 = heading("heading_001", 0, 4)
        second, pack_2 = heading("heading_002", 5, 9)
        source = {"headings": [first, second]}
        pack = {"heading_translations": [pack_1, {**pack_2, "small_target": pack_1["small_target"]}]}
        timeline = {
            "headingTranslations": [
                {**pack_1, "start": 0, "end": 4},
                {**pack_2, "start": 5, "end": 9, "small_target": pack_1["small_target"]},
            ]
        }
        ass = [
            {"kind": "small", "start": 0, "end": 4, "text": pack_1["small_target"]},
            {"kind": "large", "start": 0, "end": 4, "text": pack_1["large_target"]},
            {"kind": "small", "start": 5, "end": 9, "text": pack_1["small_target"]},
            {"kind": "large", "start": 5, "end": 9, "text": pack_2["large_target"]},
        ]
        self.assertEqual(self.errors(source, pack, timeline, ass), [])

    def test_parse_ass_ignores_intro_and_finds_heading_roles(self):
        content = """[Script Info]
Title: test
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:03.00,Intro,,0,0,0,,Introduction
Dialogue: 1,0:00:01.00,0:00:04.00,HeadingSmall,,0,0,0,,{\\an7\\pos(82,150)}แบบเขียนสองมิติ
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "overlays.ass"
            path.write_text(content, encoding="utf-8")
            entries = parse_ass(path)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["kind"], "small")
        self.assertEqual(entries[0]["text"], "แบบเขียนสองมิติ")


if __name__ == "__main__":
    unittest.main()
