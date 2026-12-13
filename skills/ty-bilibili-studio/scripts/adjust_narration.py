"""Apply non-cumulative gain to a voice WAV and measure peak/silence windows."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from inspect_video import find_tool


DEFAULTS = json.loads((Path(__file__).resolve().parent.parent / "defaults.json").read_text(encoding="utf-8"))


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def decode(path, ffmpeg):
    probe = find_tool("ffprobe")
    metadata = json.loads(subprocess.check_output([
        probe, "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=sample_rate,channels", "-of", "json", str(path),
    ], timeout=60))
    stream = metadata["streams"][0]
    rate, channels = int(stream["sample_rate"]), int(stream["channels"])
    raw = subprocess.check_output([
        ffmpeg, "-v", "error", "-i", str(path), "-map", "0:a:0",
        "-f", "f32le", "-acodec", "pcm_f32le", "-",
    ], timeout=300)
    audio = np.frombuffer(raw, dtype="<f4")
    if not channels or audio.size % channels:
        raise ValueError("音频采样数据长度与声道数不一致")
    return audio.reshape(-1, channels), rate


def window_peak(audio, sample_rate, start, end):
    left, right = round(start * sample_rate), round(end * sample_rate)
    if left < 0 or right <= left or right > len(audio):
        raise ValueError(f"静音检查区间超出音频范围：{start:g}–{end:g} 秒")
    return float(np.max(np.abs(audio[left:right])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--gain", type=float, default=float(DEFAULTS["narration_gain"]))
    parser.add_argument("--silence", nargs=2, type=float, action="append", default=[], metavar=("START", "END"))
    parser.add_argument("--silence-threshold-db", type=float, default=-60)
    parser.add_argument("--peak-limit", type=float, default=0.999)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    source = args.input.resolve(strict=True)
    output = args.output.resolve()
    if source == output:
        raise ValueError("输出文件必须与原始人声分开，避免重复叠加增益")
    if output.exists():
        raise FileExistsError(f"为保护已有录音，不覆盖输出文件：{output}")
    if args.report and args.report.resolve() in {source, output}:
        raise ValueError("报告路径必须与输入和输出音频分开")
    if not all(math.isfinite(v) and v > 0 for v in (args.gain, args.peak_limit)):
        raise ValueError("gain 和 peak-limit 必须是大于 0 的有限数")

    ffmpeg = find_tool("ffmpeg")
    audio, sample_rate = decode(source, ffmpeg)
    if audio.size == 0 or not np.isfinite(audio).all():
        raise ValueError("输入音频为空或包含非有限采样值")
    voice = audio * args.gain
    peak = float(np.max(np.abs(voice)))
    silence_limit = 10 ** (args.silence_threshold_db / 20)
    silence_peaks = [
        {"start": start, "end": end, "peak": window_peak(voice, sample_rate, start, end)}
        for start, end in args.silence
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    # A 32-bit PCM header would make players interpret float samples as integers.
    subprocess.run([
        ffmpeg, "-v", "error", "-n", "-f", "f32le", "-ar", str(sample_rate),
        "-ac", str(voice.shape[1]), "-i", "pipe:0", "-c:a", "pcm_f32le",
        "-f", "wav", str(output),
    ], input=np.asarray(voice, dtype="<f4").tobytes(), check=True, timeout=300)

    errors = []
    if peak > args.peak_limit:
        errors.append(f"增益后峰值 {peak:.6f} 超过限制 {args.peak_limit:.6f}")
    for item in silence_peaks:
        if item["peak"] > silence_limit:
            errors.append(
                f"{item['start']:g}–{item['end']:g} 秒静音区峰值 {item['peak']:.6f} "
                f"高于 {args.silence_threshold_db:g} dBFS"
            )
    report = {
        "ok": not errors,
        "input": str(source),
        "input_sha256": digest(source),
        "output": str(output),
        "output_sha256": digest(output),
        "gain": args.gain,
        "gain_db": round(20 * np.log10(args.gain), 4),
        "sample_rate": sample_rate,
        "channels": int(voice.shape[1]),
        "seconds": round(len(voice) / sample_rate, 6),
        "input_peak": float(np.max(np.abs(audio))),
        "output_peak": peak,
        "output_rms": float(np.sqrt(np.mean(np.square(voice, dtype=np.float64)))),
        "silence_windows": silence_peaks,
        "errors": errors,
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
