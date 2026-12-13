"""Generate local fixtures and run the real preflight. No account or network."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1] / "skills" / "ty-bilibili-studio"
sys.path.insert(0, str(SKILL / "scripts"))
from inspect_video import find_tool, fingerprint
from prepare_submission import load, preview, validate


def make_demo(folder):
    folder.mkdir(parents=True, exist_ok=False)
    manifest = load(SKILL / "assets" / "submission.example.json")
    video = folder / manifest["video"]["path"]
    subprocess.run([
        find_tool("ffmpeg"), "-v", "error", "-n",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
        "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", str(video),
    ], check=True, timeout=60)
    manifest["video"]["sha256"] = fingerprint(video)["sha256"]
    for ratio, spec in manifest["covers"].items():
        size = (640, 480) if ratio == "4:3" else (640, 360)
        image = Image.new("RGB", size, "#112039")
        draw = ImageDraw.Draw(image)
        center = size[1] // 2
        draw.rounded_rectangle((40, 36, 600, size[1] - 36), 24, fill="#125add")
        draw.polygon([(274, center - 60), (274, center + 60), (382, center)], fill="#6cffe6")
        draw.text((60, 55), f"TY / {ratio}", fill="white")
        path = folder / spec["path"]
        image.save(path, quality=92)
        spec["sha256"] = fingerprint(path)["sha256"]
    target = folder / "submission.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    details = validate(load(target), folder)
    (folder / "preview.md").write_text(preview(manifest, details), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("work/demo"))
    args = parser.parse_args()
    if args.out.exists():
        parser.error("演示目录已存在。请用 --out 指定一个新目录。")
    make_demo(args.out)
    print(f"本地预检通过，未上传。请打开 {args.out / 'preview.md'}")
