"""从指定的单人干声生成游戏和逐帧视频共用的台词包，离线运行。"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import numpy as np


RATE = 48000


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dry_audio(path):
    cmd = [os.environ.get("BILI_FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-xerror",
           "-i", str(path.resolve(strict=True)), "-map", "0:a:0", "-ac", "1",
           "-ar", str(RATE), "-f", "f32le", "pipe:1"]
    pcm = np.frombuffer(subprocess.check_output(cmd), "<f4").astype(np.float64)
    if not len(pcm) or not np.all(np.isfinite(pcm)):
        raise ValueError(f"无有效音频：{path.name}")
    return pcm


def envelope(pcm, fps=30, profile="adaptive"):
    """对齐到每帧左边界，0.007 秒前瞻和后延保留弱起音；离线计算，不收集麦克风。"""
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("fps 应为 1 到 120 的整数")
    count = math.ceil(len(pcm)*fps/RATE)
    bounds = [round(i*RATE/fps) for i in range(count+1)]
    energy = np.array([np.std(pcm[max(0, a-340):b+410]) for a, b in zip(bounds, bounds[1:])])
    if profile == "adaptive":
        # 长静音不应把分母拖成零。完全静音及过弱的分句需要先核对干声。
        floor, gamma, kernel = .008, .64, [.18, .70, .12]
        level = np.quantile(energy, .95)
        if level <= floor and energy.max() > floor:
            level = np.quantile(energy[energy > floor], .95)
    elif profile == "fixed":
        floor, level, gamma, kernel = .009, .24, .61, [.17, .72, .11]
    else:
        raise ValueError("profile 应为 adaptive 或 fixed")
    if energy.max() <= floor:
        raise ValueError("干声低于底噪门限，请检查选段或先校准人声电平")
    raw = np.clip((energy-floor)/level, 0, 1)**gamma
    # 补零后 valid 避免一两帧短音被卷积扩展到三帧。
    return np.convolve(np.pad(raw, 1), kernel, "valid")


def source(base, row):
    """只取用户指定的那一句。TY 的目录可能有废弃试音，整目录不能自动打包。"""
    if ("audio" in row) == ("ty" in row):
        raise ValueError("每句指定 audio 或 ty + index，两者选一")
    if "audio" in row:
        return base / row["audio"], row.get("text"), None
    folder, index = base / row["ty"], row["index"]
    if type(index) is not int or index < 1:
        raise ValueError("TY index 从 1 开始")
    report = load(folder / "时间对齐报告.json")
    if report.get("conflicts") or report.get("status") == "needs_timing" or report.get("ok") is False:
        raise ValueError(f"{folder.name} 存在未解决的配音冲突")
    matches = [r for r in report["lines"] if r["index"] == index]
    if len(matches) != 1 or matches[0].get("speed", 1) != 1:
        raise ValueError(f"无法定位原速 TY 分句 {index}")
    info = matches[0]
    start, end, raw = info["start"], info["end"], info["raw_seconds"]
    if not (0 <= start < end and math.isclose(end-start, raw, rel_tol=0, abs_tol=.001)):
        raise ValueError(f"TY 第 {index} 句报告时码与原速时长不符")
    path = (folder / info["file"].replace("\\", "/")).resolve(strict=True)
    if not path.is_relative_to(folder.resolve()):
        raise ValueError("分句路径指向 TY 输出目录以外")
    if "text" in row:
        return path, row["text"], raw
    script = load(folder / "配音导演稿.json")["lines"]
    if index > len(script):
        raise ValueError("TY 导演稿和时间报告不一致")
    return path, script[index-1]["text"], raw


def check_cues(cues, duration):
    for key, points in cues.items():
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", key) or key == "open":
            raise ValueError(f"表演通道名无效或保留：{key}")
        prev = -1
        for t, value in points:
            if not (0 <= t <= duration and prev < t and 0 <= value <= 1):
                raise ValueError(f"{key} 必须使用句内严格递增的秒数及 0–1 数值")
            prev = t


def build(manifest, out):
    spec = load(manifest)
    fps = spec.get("fps", 30)
    if out.exists() or not spec["lines"]:
        raise ValueError("需要新输出目录及非空 lines")
    out.parent.mkdir(parents=True, exist_ok=True)
    result = {"schema": "npc-dialogue/1", "lines": []}
    used = set()
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage = Path(work) / "pack"
        stage.mkdir()
        for row in spec["lines"]:
            ident, actor = row["id"], row["actor"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", ident) or ident.lower() in used:
                raise ValueError(f"重复或非法的台词 id：{ident}")
            used.add(ident.lower())
            path, text, expected = source(manifest.parent, row)
            if not isinstance(text, str) or not text.strip() or not isinstance(actor, str) or not actor.strip():
                raise ValueError(f"{ident} 缺少角色或字幕")
            ext = path.suffix.lower()
            if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".opus"):
                raise ValueError(f"{ident} 需要独立音频文件")
            target = stage / (ident + ext)
            shutil.copyfile(path, target)
            pcm = dry_audio(target)
            duration = len(pcm)/RATE
            if expected is not None and not math.isclose(expected, duration, rel_tol=0, abs_tol=.001):
                raise ValueError(f"{ident} TY 报告与分句实长不符")
            cues = row.get("cues", {})
            check_cues(cues, duration)
            profile = row.get("profile", "adaptive")
            values = envelope(pcm, fps, profile)
            result["lines"].append(dict(id=ident, actor=actor, text=text, audio=target.name,
                                        duration=duration, fps=fps, profile=profile, open=values.tolist(),
                                        cues=cues, sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
        (stage / "dialogue.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                                             encoding="utf-8")
        stage.rename(out)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="台词清单 JSON")
    parser.add_argument("--out", type=Path, required=True, help="新目录，仅包含入选音频和 dialogue.json")
    args = parser.parse_args()
    rows = build(args.manifest, args.out)["lines"]
    print(json.dumps({"lines": len(rows), "frames": sum(len(r["open"]) for r in rows),
                      "output": str(args.out / "dialogue.json")}, ensure_ascii=False))
