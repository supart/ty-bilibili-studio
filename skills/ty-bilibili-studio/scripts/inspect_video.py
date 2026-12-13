"""Offline upload inspection. No browser, account access or writes."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess
from fractions import Fraction
from pathlib import Path


def fingerprint(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"不是有效文件：{path}")
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha}


def find_tool(name):
    """Respect explicit configuration, then find a sibling binary or use PATH."""
    key = f"BILI_{name.upper()}"
    configured = os.getenv(key)
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            return str(path.resolve())
        raise FileNotFoundError(f"{key} 指定的文件不存在：{path}")
    if name == "ffprobe" and os.getenv("BILI_FFMPEG"):
        sibling = Path(os.environ["BILI_FFMPEG"]).expanduser().with_name(
            "ffprobe.exe" if os.name == "nt" else "ffprobe")
        if sibling.is_file():
            return str(sibling.resolve())
    exe = shutil.which(name)
    if not exe:
        raise FileNotFoundError(f"找不到 {name}。请配置 {key} 或将 {name} 加入 PATH")
    return exe


def inspect_video(path):
    exe = find_tool("ffprobe")
    info = fingerprint(path)
    data = json.loads(subprocess.check_output([
        exe, "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,avg_frame_rate,channels,sample_rate:format=duration",
        "-of", "json", str(path)], timeout=90))
    streams = data["streams"]
    v = next((s for s in streams if s["codec_type"] == "video"), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not v or not a:
        raise ValueError("缺少视频轨或音轨")
    info.update(seconds=float(data["format"]["duration"]), width=v["width"], height=v["height"],
                fps=float(Fraction(v["avg_frame_rate"])), video=v["codec_name"],
                audio=a["codec_name"], audioHz=int(a["sample_rate"]), channels=a["channels"])
    return info


def inspect_cover(path, ratio):
    from PIL import Image
    info = fingerprint(path)
    with Image.open(path) as im:
        width, height = im.size
        im.verify()
    x, y = map(int, ratio.split(":"))
    if abs(width / height - x / y) > 0.002:
        raise ValueError(f"{path} 不是 {ratio}")
    return dict(info, width=width, height=height)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    args = ap.parse_args()
    print(json.dumps(inspect_video(args.video), ensure_ascii=False, indent=2))
