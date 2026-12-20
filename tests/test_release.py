import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_release import build, read_version


class ReleaseTests(unittest.TestCase):
    def test_release_archive_is_complete_and_checksummed(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive_path, checksum_path, notes_path = build(Path(temporary))
            version, _ = read_version()
            expected_checksum = hashlib.sha256(archive_path.read_bytes()).hexdigest()

            self.assertIn(expected_checksum, checksum_path.read_text(encoding="utf-8"))
            self.assertIn(version, archive_path.name)
            self.assertIn(version, notes_path.read_text(encoding="utf-8"))
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
                self.assertIn("ty-bilibili-studio/SKILL.md", names)
                self.assertIn("ty-bilibili-studio/VERSION", names)
                self.assertIn("ty-bilibili-studio/CHANGELOG.md", names)
                self.assertIn("ty-bilibili-studio/scripts/archive_video_project.py", names)
                self.assertIn("ty-bilibili-studio/assets/html-video/stage.html", names)
                self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in names))

    def test_release_requires_matching_changelog_entry(self):
        from tools.build_release import current_changelog_section

        with self.assertRaises(ValueError):
            current_changelog_section("999.0.0")


if __name__ == "__main__":
    unittest.main()
