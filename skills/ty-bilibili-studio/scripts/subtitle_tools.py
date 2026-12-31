"""Clean and validate SRT, ASS, or shared JSON caption cues."""
import argparse
import json
import re
import unicodedata
from pathlib import Path


SRT_BLOCK = re.compile(
    r"(?m)^\s*(?P<index>\d+)\s*\n(?P<start>\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*"
    r"(?P<end>\d{2}:\d{2}:\d{2}[,.]\d{3})[^\n]*\n(?P<text>.*?)(?=\n\s*\n|\Z)",
    re.S,
)
ASS_TIME = re.compile(r"^(\d+):(\d{2}):(\d{2})\.(\d{2})$")


def timestamp_seconds(value):
    match = ASS_TIME.fullmatch(value.strip())
    if match:
        h, m, s, cs = map(int, match.groups())
        return h * 3600 + m * 60 + s + cs / 100
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})", value.strip())
    if not match:
        raise ValueError(f"无法识别字幕时间码：{value}")
    h, m, s, ms = map(int, match.groups())
    return h * 3600 + m * 60 + s + ms / 1000


def srt_timestamp(seconds):
    ticks = round(seconds * 1000)
    h, ticks = divmod(ticks, 3_600_000)
    m, ticks = divmod(ticks, 60_000)
    s, ms = divmod(ticks, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def ass_timestamp(seconds):
    ticks = round(seconds * 100)
    h, ticks = divmod(ticks, 360_000)
    m, ticks = divmod(ticks, 6_000)
    s, cs = divmod(ticks, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def clean_text(text, terms=()):
    literals = sorted({term for term in terms if term}, key=len, reverse=True)

    def clean_line(line):
        parts = []
        index = 0
        while index < len(line):
            literal = next((term for term in literals if line.startswith(term, index)), None)
            if literal:
                parts.append(literal)
                index += len(literal)
                continue
            char = line[index]
            # Preserve decimal points inside numeric version values such as 6.3.
            if char == "." and index > 0 and index + 1 < len(line):
                if line[index - 1].isdigit() and line[index + 1].isdigit():
                    parts.append(char)
                    index += 1
                    continue
            # Preserve technical ratios such as 4:3.
            if char == ":" and index > 0 and index + 1 < len(line):
                if line[index - 1].isdigit() and line[index + 1].isdigit():
                    parts.append(char)
                    index += 1
                    continue
            # Preserve model/version separators such as GPT-6.3.
            if char == "-" and index > 0 and index + 1 < len(line):
                if line[index - 1].isalnum() and line[index + 1].isalnum():
                    parts.append(char)
                    index += 1
                    continue
            parts.append(" " if unicodedata.category(char)[0] in {"P", "S"} else char)
            index += 1
        return " ".join("".join(parts).split())

    lines = [clean_line(line) for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(line for line in lines if line)


def parse_srt(text):
    cues = []
    for match in SRT_BLOCK.finditer(text.strip()):
        cues.append({
            "start": timestamp_seconds(match.group("start")),
            "end": timestamp_seconds(match.group("end")),
            "text": match.group("text").replace("\r", ""),
        })
    return cues


def parse_ass(text):
    default_fields = [
        "layer", "start", "end", "style", "name",
        "marginl", "marginr", "marginv", "effect", "text",
    ]
    section = None
    fields = None
    cues = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip().casefold()
            fields = None
        elif section == "events" and stripped.lower().startswith("format:"):
            fields = [field.strip().casefold() for field in stripped.partition(":")[2].split(",")]
        elif section == "events" and stripped.lower().startswith("dialogue:"):
            keys = fields or default_fields
            if "text" not in keys or "start" not in keys or "end" not in keys:
                raise ValueError("ASS [Events] Format 必须包含 Start、End 和 Text 字段")
            values = stripped.partition(":")[2].lstrip().split(",", len(keys) - 1)
            if len(values) != len(keys):
                raise ValueError("ASS Dialogue 字段数与 [Events] Format 不一致")
            row = dict(zip(keys, values))
            text_value = re.sub(r"(?<!\\)\{[^}]*}", "", row.get("text", ""))
            text_value = text_value.replace(r"\N", "\n").replace(r"\n", "\n")
            text_value = text_value.replace(r"\{", "{").replace(r"\}", "}").replace(r"\\", "\\")
            cues.append({
                "start": timestamp_seconds(row["start"]),
                "end": timestamp_seconds(row["end"]),
                "text": text_value,
            })
    return cues


def read_cues(path):
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8-sig")
    if suffix == ".srt":
        return parse_srt(text)
    if suffix == ".ass":
        return parse_ass(text)
    if suffix == ".json":
        data = json.loads(text)
        cues = data.get("cues", data.get("lines"))
        if not isinstance(cues, list):
            raise ValueError("字幕 JSON 必须包含 cues 或 lines 数组")
        return [{"start": float(c["start"]), "end": float(c["end"]), "text": str(c["text"])} for c in cues]
    raise ValueError("输入格式必须是 SRT、ASS 或字幕 JSON")


def write_srt(cues):
    blocks = []
    for index, cue in enumerate(cues, 1):
        blocks.append(
            f"{index}\n{srt_timestamp(cue['start'])} --> {srt_timestamp(cue['end'])}\n{cue['text']}"
        )
    return "\n\n".join(blocks) + "\n"


def write_ass(cues):
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Main,Noto Sans SC,60,&H00FFFAFF,&H000000FF,&H00190D1D,&H99000000,-1,0,0,0,100,100,0,0,1,3,1,2,80,80,52,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for cue in cues:
        text = cue["text"].replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")
        lines.append(
            f"Dialogue: 0,{ass_timestamp(cue['start'])},{ass_timestamp(cue['end'])},Main,,0,0,0,,{text}"
        )
    return "\n".join(lines) + "\n"


def validate_cues(cues, duration, terms):
    errors = []
    previous_end = -1.0
    for index, cue in enumerate(cues, 1):
        text = cue["text"]
        if not text.strip():
            errors.append(f"第 {index} 条字幕为空")
        if clean_text(text, terms) != text:
            errors.append(f"第 {index} 条字幕仍含需清洗的标点或多余空格")
        if cue["start"] < 0 or cue["end"] <= cue["start"]:
            errors.append(f"第 {index} 条字幕时长无效")
        if cue["start"] < previous_end - 0.001:
            errors.append(f"第 {index} 条字幕与上一条重叠")
        if duration is not None and cue["end"] > duration + 0.001:
            errors.append(f"第 {index} 条字幕超出成片时长")
        previous_end = cue["end"]
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--stem")
    parser.add_argument("--duration", type=float)
    parser.add_argument("--term", action="append", default=[])
    parser.add_argument("--compare", nargs="+", type=Path, default=[])
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    cues = read_cues(args.input)
    if not cues:
        raise ValueError("没有解析到字幕")
    cleaned = [{**cue, "text": clean_text(cue["text"], args.term)} for cue in cues]
    errors = validate_cues(cleaned if args.out_dir else cues, args.duration, args.term)
    for other in args.compare:
        actual = read_cues(other)
        if len(actual) != len(cleaned):
            errors.append(f"{other.name} 字幕条数与共用时间轴不一致")
            continue
        for index, (expected, found) in enumerate(zip(cleaned, actual), 1):
            if found["text"] != expected["text"]:
                errors.append(f"{other.name} 第 {index} 条文字不同")
            if abs(found["start"] - expected["start"]) > 0.011 or abs(found["end"] - expected["end"]) > 0.011:
                errors.append(f"{other.name} 第 {index} 条时间码不同")
    if args.reference:
        reference = read_cues(args.reference) if args.reference.suffix.lower() in {".srt", ".ass", ".json"} else None
        reference_text = " ".join(cue["text"] for cue in reference) if reference else args.reference.read_text(encoding="utf-8-sig")
        actual_text = " ".join(cue["text"] for cue in cleaned)
        normalize = lambda value: " ".join(value.split())
        if normalize(reference_text) != normalize(actual_text):
            errors.append("字幕文字与参考文案不一致")
    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        stem = args.stem or args.input.stem
        targets = [args.out_dir / f"{stem}{ext}" for ext in (".cues.json", ".srt", ".ass")]
        if any(p.resolve() == args.input.resolve() for p in targets):
            parser.error("请选择不同的输出目录或 --stem，以保留输入字幕")
        (args.out_dir / f"{stem}.cues.json").write_text(
            json.dumps({"cues": cleaned}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (args.out_dir / f"{stem}.srt").write_text(write_srt(cleaned), encoding="utf-8-sig")
        (args.out_dir / f"{stem}.ass").write_text(write_ass(cleaned), encoding="utf-8-sig")
    result = {"ok": not errors, "count": len(cleaned), "duration": args.duration, "errors": errors}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
