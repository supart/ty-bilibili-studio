#!/usr/bin/env python3
"""Inspect an actual font's cmap before rendering text with it."""
import argparse
import hashlib
import json
from pathlib import Path


def inspect_font(filename, text):
    from fontTools.ttLib import TTFont

    path = Path(filename).resolve()
    font = TTFont(str(path), fontNumber=0)
    try:
        cmap = font.getBestCmap() or {}
        needed = sorted({ord(c) for c in text if not c.isspace()})
        missing = [n for n in needed if n not in cmap]
        names = font["name"].names
        families = sorted({n.toUnicode() for n in names if n.nameID in (1, 16)})
        return {
            "path": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "families": families,
            "checkedCharacters": len(needed),
            "missing": [{"character": chr(n), "codepoint": f"U+{n:04X}"} for n in missing],
            "ok": not missing,
        }
    finally:
        font.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--text-file")
    parser.add_argument("--report")
    args = parser.parse_args()
    text = args.text if args.text is not None else Path(args.text_file).read_text(encoding="utf-8")
    try:
        result = inspect_font(args.font, text)
    except ImportError:
        parser.exit(2, "Install fonttools with python3 -m pip install fonttools\n")
    if args.report:
        target = Path(args.report)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["ok"] else 2)


if __name__ == "__main__":
    main()
