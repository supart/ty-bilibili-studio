#!/usr/bin/env python3
"""Validate a generated operations brief without contacting Bilibili."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def validate(value: dict) -> list[str]:
    errors: list[str] = []
    if value.get("schema_version") != "1.0.0":
        errors.append("schema_version 必须为 1.0.0")
    if value.get("mode") not in {"toy", "general"}:
        errors.append("mode 必须为 toy 或 general")
    detection = value.get("mode_detection")
    if not isinstance(detection, dict):
        errors.append("缺少 mode_detection")
    elif not isinstance(detection.get("confidence"), (int, float)):
        errors.append("mode_detection.confidence 必须是数字")
    sources = value.get("sources")
    if not isinstance(sources, dict):
        errors.append("缺少 sources")
    else:
        for key in ("project", "fixed", "live"):
            if not isinstance(sources.get(key), list):
                errors.append(f"sources.{key} 必须是列表")
    if not isinstance(value.get("strategy"), dict):
        errors.append("缺少 strategy")
    submission = value.get("submission")
    if not isinstance(submission, dict):
        errors.append("缺少 submission")
    elif submission.get("mode") not in {"toy", "normal"}:
        errors.append("submission.mode 必须为 toy 或 normal")
    if value.get("mode") == "toy" and submission.get("mode") != "toy":
        errors.append("Toy 模式必须使用 toy 投稿模式")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    args = parser.parse_args(argv)
    value = json.loads(args.brief.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        parser.error("运营简报必须是 JSON 对象")
    errors = validate(value)
    result = {"ok": not errors, "errors": errors, "path": str(args.brief.resolve())}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
