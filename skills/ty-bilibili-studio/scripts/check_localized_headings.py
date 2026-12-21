#!/usr/bin/env python3
"""Check translated heading coverage and rendered ASS timeline alignment."""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path
from typing import Any

ASS_TIME = re.compile(r"^(\d+):(\d{2}):(\d{2})\.(\d{2})$")
OVERRIDE = re.compile(r"\{[^}]*\}")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def to_seconds(value: str) -> float:
    match = ASS_TIME.fullmatch(value.strip())
    if not match:
        raise ValueError(f"Unsupported ASS timestamp: {value}")
    hours, minutes, seconds, centiseconds = map(int, match.groups())
    return hours * 3600 + minutes * 60 + seconds + centiseconds / 100


def parse_ass(path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    section = ""
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].casefold()
            continue
        if section != "events" or not stripped.casefold().startswith("dialogue:"):
            continue
        fields = stripped.partition(":")[2].lstrip().split(",", 9)
        if len(fields) != 10:
            continue
        _, start, end, style, _, _, _, _, _, text = fields
        kind = "small" if "small" in style.casefold() else "large" if "large" in style.casefold() else ""
        if not kind:
            continue
        visible = OVERRIDE.sub("", text).replace(r"\N", "\n").replace(r"\n", "\n")
        entries.append(
            {
                "line": line_number,
                "kind": kind,
                "start": to_seconds(start),
                "end": to_seconds(end),
                "text": visible.strip(),
            }
        )
    return entries


def validate(
    source_data: dict[str, Any],
    pack_data: dict[str, Any],
    timeline_data: dict[str, Any],
    ass_entries: list[dict[str, Any]],
    offset_seconds: float,
    frame_tolerance: float,
) -> list[str]:
    errors: list[str] = []
    source_items = source_data.get("headings")
    translations = pack_data.get("heading_translations", pack_data.get("headings"))
    timeline = timeline_data.get("headingTranslations", timeline_data.get("heading_translations"))
    if not isinstance(source_items, list) or not source_items:
        return ["Source title manifest must contain a non-empty headings array"]
    if not isinstance(translations, list):
        return ["Language package must contain heading_translations"]
    if not isinstance(timeline, list):
        return ["Final timeline must contain headingTranslations"]

    sources: dict[str, dict[str, Any]] = {}
    packs: dict[str, dict[str, Any]] = {}
    resolved: dict[str, dict[str, Any]] = {}
    for label, rows, destination in (
        ("source manifest", source_items, sources),
        ("language package", translations, packs),
        ("final timeline", timeline, resolved),
    ):
        for row in rows:
            identifier = str(row.get("id", "")).strip()
            if not identifier:
                errors.append(f"{label}: entry is missing id")
            elif identifier in destination:
                errors.append(f"{label}: duplicate heading id {identifier}")
            else:
                destination[identifier] = row

    expected_ids = set(sources)
    for label, items in (("language package", packs), ("final timeline", resolved)):
        if set(items) != expected_ids:
            missing = sorted(expected_ids - set(items))
            extra = sorted(set(items) - expected_ids)
            if missing:
                errors.append(f"{label}: missing heading ids {', '.join(missing)}")
            if extra:
                errors.append(f"{label}: unexpected heading ids {', '.join(extra)}")

    expected_events: list[dict[str, Any]] = []
    for identifier in sorted(expected_ids):
        source = sources[identifier]
        pack = packs.get(identifier)
        output = resolved.get(identifier)
        if pack is None or output is None:
            continue
        for kind in ("small", "large"):
            source_key = f"{kind}_source"
            target_key = f"{kind}_target"
            if not str(source.get(kind, "")).strip():
                errors.append(f"{identifier}: source {kind} text is empty")
            if str(pack.get(source_key, "")).strip() != str(source.get(kind, "")).strip():
                errors.append(f"{identifier}: {source_key} does not match the source manifest")
            target = str(pack.get(target_key, "")).strip()
            if not target:
                errors.append(f"{identifier}: {target_key} is empty")
            if str(output.get(source_key, "")).strip() != str(source.get(kind, "")).strip():
                errors.append(f"{identifier}: final timeline {source_key} does not match source")
            if str(output.get(target_key, "")).strip() != target:
                errors.append(f"{identifier}: final timeline {target_key} does not match language pack")

            try:
                base_start = float(source["start"])
                base_end = float(source["end"])
                actual_start = float(output["start"])
                actual_end = float(output["end"])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{identifier}: missing or invalid timeline bounds")
                continue
            expected_start = base_start + offset_seconds
            expected_end = base_end + offset_seconds
            if abs(actual_start - expected_start) > frame_tolerance:
                errors.append(
                    f"{identifier}: timeline start differs by {actual_start - expected_start:.4f}s"
                )
            if abs(actual_end - expected_end) > frame_tolerance:
                errors.append(
                    f"{identifier}: timeline end differs by {actual_end - expected_end:.4f}s"
                )
            expected_events.append(
                {
                    "id": identifier,
                    "kind": kind,
                    "start": actual_start,
                    "end": actual_end,
                    "text": target,
                }
            )

    duplicates = collections.Counter(
        (
            item["kind"],
            round(item["start"], 4),
            round(item["end"], 4),
            item["text"],
        )
        for item in ass_entries
    )
    for event, count in duplicates.items():
        if count > 1:
            errors.append(
                f"ASS: duplicated {event[0]} overlay {event[3]!r} at "
                f"{event[1]:.2f}-{event[2]:.2f}s ({count} times)"
            )

    unmatched = list(ass_entries)
    for expected in expected_events:
        match_index = next(
            (
                index
                for index, actual in enumerate(unmatched)
                if actual["kind"] == expected["kind"]
                and actual["text"] == expected["text"]
                and abs(actual["start"] - expected["start"]) <= frame_tolerance
                and abs(actual["end"] - expected["end"]) <= frame_tolerance
            ),
            None,
        )
        if match_index is None:
            errors.append(
                f"ASS: missing/misaligned {expected['id']} {expected['kind']} "
                f"overlay {expected['start']:.2f}-{expected['end']:.2f}s"
            )
        else:
            unmatched.pop(match_index)
    for item in unmatched:
        errors.append(
            f"ASS: unexpected {item['kind']} overlay {item['text']!r} "
            f"at {item['start']:.2f}-{item['end']:.2f}s"
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="JSON with a headings array")
    parser.add_argument("--language-pack", required=True, type=Path)
    parser.add_argument("--timeline", required=True, type=Path)
    parser.add_argument("--ass", required=True, type=Path)
    parser.add_argument("--offset-seconds", type=float, default=0.0)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error("--fps must be positive")

    source_count = 0
    ass_count = 0
    try:
        source_data = read_json(args.source)
        entries = parse_ass(args.ass)
        source_count = len(source_data.get("headings", []))
        ass_count = len(entries)
        errors = validate(
            source_data,
            read_json(args.language_pack),
            read_json(args.timeline),
            entries,
            args.offset_seconds,
            1.0 / args.fps + 1e-6,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        errors = [str(exc)]

    report = {
        "ok": not errors,
        "language": str(args.language_pack),
        "source_headings": str(args.source),
        "final_timeline": str(args.timeline),
        "ass_overlay": str(args.ass),
        "offset_seconds": args.offset_seconds,
        "frame_tolerance_seconds": round(1.0 / args.fps, 6),
        "checked_heading_events": source_count * 2,
        "ass_events": ass_count,
        "errors": errors,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
