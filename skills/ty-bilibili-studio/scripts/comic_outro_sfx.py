"""方汤圆漫画片尾：赞、币、星、关注四个短响应音。纯 NumPy，时间从片尾第 0 帧起算。"""

import numpy as np


SAMPLE_RATE = 48_000
FPS = 30
FRAMES = 82
_STEP = SAMPLE_RATE // FPS


def synthesize() -> np.ndarray:
    """返回 82 帧的双声道 float32 音效，不含口播、风声或背景音乐。"""
    rng = np.random.default_rng(378)
    output = np.zeros((FRAMES * _STEP, 2), dtype=np.float32)

    def sound(kind, duration, peak, pan):
        t = np.arange(round(duration * SAMPLE_RATE)) / SAMPLE_RATE
        u = t / duration
        noise = rng.normal(size=len(t))
        if kind == "bubble":
            # 快速上扬的气泡，起音与赞图标的轻弹峰值同步。
            phase = 2*np.pi*(820*t - 5.8*(1 - np.exp(-t*82)))
            w = (np.sin(phase) + .15*np.sin(2*phase)) * np.exp(-u*5)
        elif kind in ("coin", "spark"):
            freqs = (1740, 2980, 4125) if kind == "coin" else (2540, 3312, 5154)
            w = sum(vol*np.sin(2*np.pi*t*hz)*np.exp(-u*decay)
                    for hz, vol, decay in zip(freqs, (1, .6, .31), (5, 8, 12)))
            w += .34*noise*np.exp(-t*310)
        elif kind == "pop":
            w = (np.sin(2*np.pi*(250*t + 10*(1 - np.exp(-t*72))))
                 + .08*noise) * np.exp(-u*5.4)
        else:
            raise ValueError(kind)
        w *= np.minimum(1, t/.0015) * np.minimum(1, (duration-t)/.008)
        w *= peak / np.abs(w).max()
        return w[:, None] * np.array([1-pan, 1+pan])

    def cue(frame, kind, duration, peak, pan):
        samples = sound(kind, duration, peak, pan)
        start = frame * _STEP
        output[start:start+len(samples)] += samples * .85

    cue(23, "bubble", .115, .093, -.24)
    cue(29, "coin", .18, .065, -.17)
    cue(36, "spark", .20, .054, -.06)
    cue(49, "pop", .125, .084, -.04)
    return output
