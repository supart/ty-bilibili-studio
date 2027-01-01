"""代码生成方汤圆漫画三连。支持本期尾镜头，也可以 --demo 独立预览。"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess as sp
import tempfile

import cv2 as cv
import numpy as np

from comic_outro import draw_outro, FADE_FRAMES, BLACK_FRAMES
from comic_outro_sfx import synthesize, FPS, FRAMES, SAMPLE_RATE

FFMPEG = os.environ.get('BILI_FFMPEG', 'ffmpeg')
FFPROBE = os.environ.get('BILI_FFPROBE', 'ffprobe')
STEP = SAMPLE_RATE // FPS


def probe(shot, n):
    meta = json.loads(sp.check_output([FFPROBE, '-v', 'error', '-show_streams', '-show_format',
                                       '-of', 'json', str(shot)]))
    video = next(i for i in meta['streams'] if i['codec_type'] == 'video')
    if not any(i['codec_type'] == 'audio' for i in meta['streams']):
        raise ValueError('请将本期最后一句口播混入输入镜头。')
    w, h = video['width'], video['height']
    if w*9 != h*16 or w%2 or h%2:
        raise ValueError('请提供宽、高均为偶数的 16:9 动态尾镜头。')
    duration = video.get('duration', meta['format'].get('duration'))
    if duration and float(duration)+.01 < n/FPS:
        raise ValueError(f'需要 {n} 帧，请先延长尾镜头，勿截断台词。')
    return w, h


def frames(shot, n):
    if shot is None:
        # 无外部素材的自测底色，主光缓慢移动，便于看清图标轮廓和落幕。
        y, x = np.mgrid[0:270, 0:480].astype('f')
        top, bottom = np.float32([132, 74, 44]), np.float32([248, 205, 127])
        for i in range(n):
            u = np.clip(.65*y/270 + .35*x/480 + .10*math.sin(i/30), 0, 1)
            yield cv.resize((top+(bottom-top)*u[..., None]).astype('uint8'), (1920, 1080))
        return
    cmd = [FFMPEG, '-v', 'error', '-i', str(shot), '-map', '0:v:0', '-vf',
           f'fps={FPS},scale=1920:1080:flags=lanczos', '-frames:v', str(n),
           '-pix_fmt', 'bgr24', '-f', 'rawvideo', 'pipe:1']
    with sp.Popen(cmd, stdout=sp.PIPE) as reader:
        try:
            for i in range(n):
                frame = np.empty((1080, 1920, 3), dtype='uint8')
                if reader.stdout.readinto(frame) != frame.nbytes:
                    raise ValueError(f'尾镜头只解码到 {i}/{n} 帧。')
                yield frame
        finally:
            reader.stdout.close()
    if reader.returncode:
        raise sp.CalledProcessError(reader.returncode, cmd)


def render(shot, output, spoken_end, position='left', titles=None):
    if not math.isfinite(spoken_end) or spoken_end <= .205:
        raise ValueError('请提供本段最后一字结束的实际秒数。')
    if output.exists() or output.suffix.lower() != '.mp4':
        raise ValueError('请指定新的 MP4 文件名。')
    hold = max(FRAMES, math.ceil(FPS*spoken_end) + 12)
    n = hold + FADE_FRAMES
    w, h = probe(shot, n) if shot else (1920, 1080)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='comic-', dir=output.parent) as directory:
        tmp = Path(directory)
        # 临时 PCM 只负责向 FFmpeg 传递此轮刚合成的波形，退出即清理。
        fx = tmp/'sfx.f32'
        sounds = synthesize()
        if position == 'right':
            sounds = sounds[:, ::-1]
        sounds.astype('<f4', copy=False).tofile(fx)
        args = [FFMPEG, '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1920x1080',
                '-r', str(FPS), '-i', 'pipe:0', '-f', 'f32le', '-ar', str(SAMPLE_RATE), '-ac', '2', '-i', str(fx)]
        mix = '[1:a]'
        if shot:
            args += ['-i', str(shot)]
            mix = (f'[2:a:0]aresample={SAMPLE_RATE},aformat=channel_layouts=stereo,asetpts=N/SR/TB[bed];'
                   '[bed][1:a]amix=inputs=2:normalize=0:duration=longest,')
        mix += (f'apad=whole_len={n*STEP},atrim=end_sample={n*STEP},'
                f'afade=t=out:ss={hold*STEP}:ns={(FADE_FRAMES-BLACK_FRAMES)*STEP}:curve=hsin,'
                'alimiter=limit=.83:level=0:latency=1[a]')
        args += ['-filter_complex', mix, '-map', '0:v:0', '-map', '[a]', '-vf',
                 f'scale={w}:{h}:flags=lanczos:in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
                 '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                 '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '320k',
                 '-movflags', '+faststart', str(tmp/'render.mp4')]
        with sp.Popen(args, stdin=sp.PIPE) as writer:
            for i, frame in enumerate(frames(shot, n)):
                draw_outro(frame, i, fade_start=hold, position=position, titles=titles)
                writer.stdin.write(memoryview(frame))
        if writer.returncode:
            raise sp.CalledProcessError(writer.returncode, args)
        (tmp/'render.mp4').rename(output)
    return dict(frames=n, fps=FPS, fade_start=hold, full_black=n-BLACK_FRAMES, file=str(output))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('shot', type=Path, nargs='?', help='含本期口播的干净尾镜头，未叠三连和音效')
    cli.add_argument('output', type=Path)
    cli.add_argument('--demo', action='store_true', help='仅由代码生成预览，无需输入文件')
    cli.add_argument('--spoken-end', type=float, help='本镜头内最后一字结束时刻，单位秒')
    cli.add_argument('--position', choices=['left', 'right'], default='left')
    for key in ('thanks', 'triple', 'plus', 'follow'):
        cli.add_argument('--'+key, help='替换该行文字，保持样式')
    opts = cli.parse_args()
    if opts.demo != (opts.shot is None) or (not opts.demo and opts.spoken_end is None):
        cli.error('输入镜头和 --spoken-end，或仅用 --demo 指定输出文件。')
    titles = {k: getattr(opts,k) for k in ('thanks','triple','plus','follow') if getattr(opts,k)}
    result = render(opts.shot, opts.output, 1.887417 if opts.spoken_end is None else opts.spoken_end,
                    opts.position, titles)
    print(json.dumps(result, ensure_ascii=False))
