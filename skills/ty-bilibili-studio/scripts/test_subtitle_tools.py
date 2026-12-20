import unittest

from subtitle_tools import clean_text, parse_ass, parse_srt, validate_cues, write_ass, write_srt


class SubtitleLineBreakTests(unittest.TestCase):
    def test_clean_text_preserves_manual_breaks_and_protected_term(self):
        text = "  先看   GPT 6.3 Astra，\r\n\r\n 再看  建筑模型。 "
        self.assertEqual(
            clean_text(text, ["6.3"]),
            "先看 GPT 6.3 Astra\n再看 建筑模型",
        )

    def test_srt_and_ass_round_trip_manual_lines(self):
        cues = [{"start": 1.25, "end": 3.5, "text": "先看平面\n再看剖面"}]
        self.assertEqual(parse_srt(write_srt(cues)), cues)
        self.assertEqual(parse_ass(write_ass(cues)), cues)

    def test_validation_accepts_line_break_but_rejects_bad_spacing(self):
        valid = [{"start": 0.0, "end": 2.0, "text": "第一行\n第二行"}]
        self.assertEqual(validate_cues(valid, 2.0, []), [])
        invalid = [{"start": 0.0, "end": 2.0, "text": "第一行  第二行"}]
        self.assertEqual(len(validate_cues(invalid, 2.0, [])), 1)


if __name__ == "__main__":
    unittest.main()
