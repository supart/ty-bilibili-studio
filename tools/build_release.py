#!/usr/bin/env python3
"""Build a versioned, directly usable Skill archive and release notes."""

from __future__ import annotations

import argparse
import hashlib
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "ty-bilibili-studio"
SKILL_ROOT = ROOT / "skills" / SKILL_NAME
VERSION_RE = re.compile(r"^V(?P<version>\d+\.\d+\.\d+)$")


def read_version() -> tuple[str, str]:
    raw = (SKILL_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    match = VERSION_RE.fullmatch(raw)
    if not match:
        raise ValueError(f"Invalid VERSION value: {raw!r}; expected VMAJOR.MINOR.PATCH")
    return raw, match.group("version")


def current_changelog_section(version_number: str) -> tuple[str, str]:
    text = (SKILL_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    heading_re = re.compile(rf"^##\s+{re.escape(version_number)}\s+—\s+(.+?)\s*$")
    start = next((i for i, line in enumerate(lines) if heading_re.match(line)), None)
    if start is None:
        raise ValueError(f"CHANGELOG.md has no heading for {version_number}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    section = "\n".join(lines[start + 1 : end]).strip()
    if not section:
        raise ValueError(f"CHANGELOG.md entry for {version_number} is empty")
    date = heading_re.match(lines[start]).group(1)
    return date, section


def skill_files() -> list[Path]:
    files = []
    for path in SKILL_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc" or path.name == ".DS_Store":
            continue
        files.append(path)
    return sorted(files, key=lambda path: path.relative_to(SKILL_ROOT).as_posix())


def build(output_dir: Path) -> tuple[Path, Path, Path]:
    version, number = read_version()
    date, changes = current_changelog_section(number)
    skill_md = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    if "[VERSION](VERSION)" not in skill_md:
        raise ValueError("SKILL.md must point readers to VERSION as the version source")

    output_dir.mkdir(parents=True, exist_ok=True)
    zip_path = output_dir / f"{SKILL_NAME}-{version}.zip"
    checksum_path = zip_path.with_suffix(zip_path.suffix + ".sha256")
    notes_path = output_dir / f"RELEASE_NOTES_{version}.md"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in skill_files():
            relative = path.relative_to(SKILL_ROOT).as_posix()
            archive.write(path, f"{SKILL_NAME}/{relative}")

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    checksum_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
    notes_path.write_text(f"# TY Bilibili Studio {version}\n\n{date}\n\n{changes}\n", encoding="utf-8")
    return zip_path, checksum_path, notes_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        zip_path, checksum_path, notes_path = build(args.output_dir.resolve())
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print(f"Skill archive: {zip_path}")
    print(f"SHA-256:       {checksum_path}")
    print(f"Release notes: {notes_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
