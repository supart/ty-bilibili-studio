"""方汤圆第二期漫画字。字贴：PIL RGBA；动画：直接绘制到 1920×1080 BGR 或 BGRA。"""
import argparse
import hashlib
import math
import os
from functools import lru_cache
from pathlib import Path
from runpy import run_path
from typing import NamedTuple

import cv2 as cv
import numpy as np
from PIL import Image

_comic = run_path(str(Path(__file__).with_name("comic_lettering.py")))
_lettering, pop = _comic["lettering"], _comic["pop"]
FONT = Path(os.environ.get("BILI_COMIC_FONT", "C:/Windows/Fonts/msyhbd.ttc"))
FONT_SHA256 = "4508821B3DFFE01F0EF5E5326A3E60DF705A44633858811F67B6982DCE3F6EE6"


@lru_cache(maxsize=1)
def _font():
    if not FONT.is_file() or hashlib.sha256(FONT.read_bytes()).hexdigest().upper() != FONT_SHA256:
        raise RuntimeError(f"锁定字体缺失或版本改变：{FONT}，请用 BILI_COMIC_FONT 指定同一版本的字体。")
    return FONT


class Style(NamedTuple):
    sample: str
    size: int
    fill: str
    stroke: int
    depth: int
    width: int  # 字贴含透明边距的等比缩小上限
    x: int
    y: int
    angle: float
    subtitle: bool = False


STYLES = {
    "hero": Style("主角", 310, "#ffdf3b", 20, 21, 820, 539, 561, 5),
    "shout": Style("你走开", 145, "#ffda40", 12, 12, 1000, 914, 908, -5),
    "laugh": Style("哈", 108, "#ffdf42", 9, 8, 210, 628, 251, 14),
    "subtitle": Style("今天的主角是", 66, "#fffef9", 7, 3, 1640, 960, 972, 0, True),
    "poster": Style("抓空了", 102, "#ffdf3b", 8, 8, 490, 282, 217, 6),
    "toy_name": Style("方汤圆", 178, "#ffdf3b", 15, 14, 825, 536, 362, 4),
    "toy_game": Style("制作的 Toy 小游戏", 99, "#fffdf4", 8, 8, 985, 581, 505, -2),
    "toy_challenge": Style("比比看谁先绷不住", 76, "#94ffed", 6, 6, 855, 684, 562, 2),
    "thanks": Style("感谢你的", 91, "#fffdf4", 8, 7, 790, 502, 146, 4),
    "triple": Style("一键三连", 145, "#ffdf3b", 12, 11, 934, 577, 323, 4),
    "plus": Style("加", 85, "#fffdf4", 7, 7, 157, 593, 843, -2),
    "follow": Style("关注！", 124, "#ff9abb", 10, 10, 470, 845, 843, -2),
}


@lru_cache(maxsize=40)
def _layer(text, style, width):
    if width <= 0:
        raise ValueError("max_width 必须为正像素数")
    im = _lettering(text, _font(), style.size, fill=style.fill, stroke=style.stroke,
                    depth=style.depth, subtitle=style.subtitle)
    if im.width > width:
        im = im.resize((width, max(1, round(im.height * width / im.width))), Image.Resampling.LANCZOS)
    return im


def layer(text, style="hero", *, max_width=None):
    """返回原始静态贴纸副本；等比缩小包括描边、硬阴影和四边留白。"""
    spec = STYLES[style]
    return _layer(text, spec, spec.width if max_width is None else max_width).copy()


@lru_cache(maxsize=40)
def _pic(text, spec, width):
    return cv.cvtColor(np.asarray(_layer(text, spec, width)), cv.COLOR_RGBA2BGRA)


def _ramp(x, a, b):
    u = min(max((x-a)/(b-a), 0), 1)
    return u*u*(3-2*u)


def _place(dst, pic, x, y, scale, angle, op=1, origin=None):
    if op < .008 or scale < .01:
        return
    h, w = pic.shape[:2]
    ox, oy = origin or (w*.5, h*.5)
    m = cv.getRotationMatrix2D((ox, oy), angle, scale)
    m[:, 2] += [x-ox, y-oy]
    q = m @ np.array([[0,w,0,w], [0,0,h,h], [1,1,1,1]])
    x0, y0 = np.maximum(0, np.floor(q.min(1)).astype(int))
    x1, y1 = np.minimum(dst.shape[1::-1], np.ceil(q.max(1)).astype(int))
    if x0 >= x1 or y0 >= y1:
        return
    m[:, 2] -= [x0, y0]
    obj = cv.warpAffine(pic, m, (x1-x0, y1-y0), flags=cv.INTER_LINEAR)
    d = dst[y0:y1, x0:x1]
    if dst.shape[2] == 3:  # R10 直接合成路径
        alpha = obj[:, :, 3].astype("float32")*(op/255.)
        cv.blendLinear(obj[:, :, :3], d, alpha, 1-alpha, dst=d)
    else:
        if op != 1:
            obj[:, :, 3] = np.rint(obj[:, :, 3]*op).astype(np.uint8)
        d[:] = np.asarray(Image.alpha_composite(Image.fromarray(d), Image.fromarray(obj)))


def _spark(dst, x, y, size, ink=(240,254,255), angle=0):
    pts = np.array([[0,-1],[.16,-.2],[.72,0],[.16,.15],[0,1],[-.16,.2],[-.72,0],[-.16,-.2]])*size
    pts = pts @ cv.getRotationMatrix2D((0,0), angle, 1)[:, :2]+[x,y]
    cv.fillPoly(dst, [np.int32(pts)], ink if dst.shape[2] == 3 else (*ink, 255), cv.LINE_AA)


def _stars(dst, f, start, spots, hero=False):
    for k, (x, y) in enumerate(spots):
        q = (f-start-3*k)/12
        if 0 < q < 1:
            _spark(dst, x, y, math.sin(q*math.pi)*(59 if hero else 47),
                   (250 if hero else 241,255,255), -19 if hero else -16)


def poster(dst, t, lo, hi, text, x, y, size=102, angle=5, fill="#ffdf3b", stars=False, *, max_width=None):
    """R11 技术段，沿用原片绝对秒时轴与参数顺序。"""
    if not lo < t < hi:
        return
    spec = STYLES["poster"]._replace(size=size, fill=fill, stroke=max(1,round(size*.083)),
                                     depth=max(1,round(size*.078)))
    width = int(min(x,1920-x)*1.82) if max_width is None else max_width
    pic = _pic(text, spec, width)
    z = pop((t-lo)/.17)*(1-.04*_ramp(t,hi-.09,hi))
    op = 1-_ramp(t,hi-.07,hi)
    _place(dst, pic, x, y+9*(1-z), z, angle*(1+.55*(1-z)), op)
    if stars:
        for k in (-1,1):
            _spark(dst, x+k*z*(pic.shape[1]*.47), y-k*size*.57, (19+5*k)*op*z, angle=12)


def draw(dst, text, style="hero", *, elapsed, center=None, max_width=None, duration=None, leave=0):
    """elapsed 为距该字入场的秒数；center 平移整组，laugh 的 x 为角色原点。"""
    if elapsed < 0 or (duration is not None and elapsed >= duration):
        return
    spec = STYLES[style]
    x, y = center if center is not None else (spec.x, spec.y)
    width = spec.width if max_width is None else max_width
    f = round(30*elapsed, 8)
    if style == "poster":
        poster(dst, elapsed, 0, 1.4 if duration is None else duration, text, x, y,
               spec.size, spec.angle, spec.fill, max_width=width)
        return
    pic = _pic(text, spec, width)

    def stars(start, spots):
        _stars(dst, f, start, [(a+x-spec.x,b+y-spec.y) for a,b in spots], style == "hero")

    if style == "hero":
        b = pop(f/7)
        _place(dst, pic, x, y, b*.987, -1+6*b)
        stars(2, [(162,520),(850,323),(882,669)])
    elif style == "shout":
        _place(dst, pic, x, y, pop((f+1)/5), -5, 1-_ramp(f,19,24))
    elif style == "subtitle":
        end = 49 if duration is None else duration*30
        _place(dst, pic, x, y+15*(1-_ramp(f,0,3)), 1, 0, _ramp(f,-1,3)*(1-_ramp(f,end-4,end)))
    elif style == "laugh" and f < 58:
        i = f+69
        if center is None:
            face = _ramp(i,103,113)*(1-_ramp(i,124,131))
            x += 11*math.sin(i/46)-52*_ramp(i,73,97)-38*face-(17 if i == 126 else 0)
        for k, (dx,dy,ang) in enumerate([(-144,0,14),(-257,-71,10),(-386,-132,22)]):
            t = f-5*k
            if t >= 0:
                _place(dst, pic, x+dx+4*math.sin(t*.3), y+dy+9*math.sin(t*.49),
                       pop(t/5)*(.82+.1*k+.06*math.sin(t*.49)), ang)
    elif style == "toy_name":
        up = _ramp(f,12,35)
        _place(dst, pic, x, y-173*up-430*leave, pop(f/6)*(1-.12*up), 4, 1-leave)
        if not leave:
            stars(4, [(224,245),(883,323),(778,154)])
    elif style == "toy_game":
        _place(dst, pic, x, y-126*_ramp(f,-5,18)-600*leave, pop(f/7), -2, 1-leave)
    elif style == "toy_challenge":
        _place(dst, pic, x, y-750*leave, pop(f/7), 2, 1-leave)
        if not leave:
            stars(5, [(322,538),(1050,586)])
    elif style in ("thanks","triple","plus","follow"):
        _place(dst, pic, x, y, pop(f/6), spec.angle)
        if style == "follow":
            stars(3, [(725,704),(1076,862),(1012,743)])


def invite(dst, elapsed, *, name="方汤圆", game="制作的 Toy 小游戏", challenge="比比看谁先绷不住", leave=0):
    """R13 首行起点为原邀玩第 138 帧。leave=0..1 对应转场上移。"""
    for key, text, offset in [("toy_name",name,0), ("toy_game",game,17), ("toy_challenge",challenge,56)]:
        draw(dst, text, key, elapsed=elapsed-offset/30, leave=leave)


def end_titles(dst, elapsed, *, thanks="感谢你的", triple="一键三连", plus="加", follow="关注！", dx=0):
    """致谢字组。完整三连由 comic_outro.draw_outro 调用此函数。"""
    for key, text, offset in [("thanks",thanks,5), ("triple",triple,19), ("plus",plus,40), ("follow",follow,45)]:
        spec = STYLES[key]
        draw(dst, text, key, elapsed=elapsed-offset/30, center=(spec.x+dx,spec.y))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--style", choices=STYLES, default="hero")
    p.add_argument("--text", help="单行文字，省略时使用原片样例")
    p.add_argument("--frame", type=int, help="距该字入场的 30fps 帧号；省略则导出原始未旋转字贴")
    p.add_argument("--max-width", type=int, help="字贴含留白的宽度上限，只等比缩小")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    text = STYLES[args.style].sample if args.text is None else args.text
    if args.output.suffix.lower() != ".png":
        p.error("需要透明 PNG 输出路径")
    if args.frame is None:
        image = layer(text, args.style, max_width=args.max_width)
    else:
        frame = np.zeros((1080,1920,4), dtype=np.uint8)
        draw(frame, text, args.style, elapsed=args.frame/30, max_width=args.max_width)
        image = Image.fromarray(cv.cvtColor(frame, cv.COLOR_BGRA2RGBA))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        image.save(stream, format="PNG")


if __name__ == "__main__":
    main()
