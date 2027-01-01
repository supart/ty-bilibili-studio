"""方汤圆 · 三连动效：按帧在本期镜头上绘制。无需图片、动画文件或旧工程。"""
from functools import lru_cache
import math
from math import sin, cos

import cv2 as cv
import numpy as np

from locked_comic_titles import (_font, _lettering, _place as place, _spark as spark,
                                  end_titles, pop)

# (x, y, 角度, 入场帧)。坐标基于 1920×1080、30 fps，0 为致谢镜头第一帧。
ICONS = ((267, 589, 5, 12), (563, 585, 7, 25), (857, 582, -6, 32))
FADE_FRAMES = 90
BLACK_FRAMES = 6

ink=(52,24,28,255)
white=(255,255,255,255)
gold=(60,221,255,255)
hot=(145,92,255,255)
mint=(210,248,90,255)


@lru_cache(maxsize=3)
def symbol(which):
    """用 3 倍采样绘制赞、币、收藏，BGRA 顺序。硬轮廓、白边与高光分开绘制。"""
    sc=3
    a=np.zeros((sc*320,sc*320,4),np.uint8)
    if which==1:
        for x,y,radius,col in [(167,167,124,white),(159,155,124,white),(167,167,117,ink),
                             (159,155,117,ink),(159,155,106,(38,159,248,255)),(157,149,99,gold),
                             (155,151,84,ink),(155,151,76,(33,164,250,255)),(155,149,71,gold)]:
            cv.circle(a,(sc*x,sc*y),sc*radius,col,-1,cv.LINE_AA)
        cv.ellipse(a,(sc*158,sc*155),(sc*94,sc*94),0,202,266,white,sc*6,cv.LINE_AA)
        d=a[:,:,:3].copy()
        glyph = _lettering('币', _font(), 315)
        place(d, cv.cvtColor(np.asarray(glyph), cv.COLOR_RGBA2BGRA), sc*155, sc*149, .92, 1)
        a[:,:,:3]=d
    else:
        if which==0:
            points=[[44,138],[56,129],[107,129],[137,98],[155,49],[169,40],[186,42],[198,55],[201,74],
                    [190,120],[247,120],[261,126],[270,142],[268,155],[258,170],[263,184],[260,197],[250,207],
                    [250,222],[244,232],[232,237],[227,253],[215,262],[145,262],[111,252],[57,252],[44,243]]
            color=hot
        else:
            points=[[157+sin(j*math.pi/5)*(119 if j%2==0 else 60),158-cos(j*math.pi/5)*(119 if j%2==0 else 60)] for j in range(10)]
            color=mint
        for x,y,b,col in [(9,11,18,white),(0,0,18,white),(9,11,11,ink),(0,0,11,ink),(0,0,1,color)]:
            pts=np.int32((np.array(points)+[x,y])*sc)
            cv.fillPoly(a,[pts],col,cv.LINE_AA)
            cv.polylines(a,[pts],True,col,sc*b*2,cv.LINE_AA)
        if which==0:
            cv.line(a,(104*sc,130*sc),(104*sc,252*sc),ink,sc*9,cv.LINE_AA)
            cv.circle(a,(74*sc,223*sc),8*sc,white,-1,cv.LINE_AA)
            cv.line(a,(169*sc,57*sc),(150*sc,110*sc),white,sc*9,cv.LINE_AA)
            cv.line(a,(206*sc,137*sc),(243*sc,137*sc),white,sc*7,cv.LINE_AA)
        else:
            cv.line(a,(157*sc,78*sc),(135*sc,121*sc),white,sc*9,cv.LINE_AA)
            cv.line(a,(112*sc,134*sc),(86*sc,137*sc),white,sc*9,cv.LINE_AA)
    return cv.resize(a,(320,320),interpolation=cv.INTER_AREA)


def draw_outro(frame, i, *, fade_start=82, position="left", titles=None):
    """在 BGR 帧上原位作画；传 fade_start=None 可由上层剪辑器控制落幕。

    标题可用 titles={"thanks": "...", "triple": "...", "plus": "...", "follow": "..."} 局部替换。
    """
    if i < 0:
        return frame
    if frame.shape != (1080, 1920, 3) or frame.dtype != np.uint8:
        raise ValueError("画布应为 1920×1080 uint8 BGR")
    dx = {"left": 0, "right": 730}[position]
    # 1. 赞随「一键三连」轻弹一次，第 23 帧到达最高点；币、星依次亮起。
    for k, (cx, cy, angle, start) in enumerate(ICONS):
        if i < start:
            continue
        cx += dx
        size = pop((i - start) / 6)
        if k == 0 and 19 < i < 27:
            bounce = sin(math.pi*(i-19)/8)**2
            size *= 1 + .075*bounce
            cy -= 16*bounce
        place(frame, symbol(k), cx, cy, size, angle + 14*(1-size))
        for n in range(3):
            dt = (i - (19 if k == 0 else start+4) - n*2) / 10
            if 0 < dt < 1:
                th = (-81+n*94)*math.pi/180
                spark(frame, cx+cos(th)*136, cy+sin(th)*141, 36*sin(math.pi*dt), angle=15)

    # 2. 与片头共用立体漫画字的描边、硬投影和弹性曲线。
    end_titles(frame, i/30, dx=dx, **(titles or {}))

    # 3. 先合成，再对整幅动态画面用余弦渐黑，最后六帧完全黑。
    if fade_start is not None and i >= fade_start:
        u = min(1., (i-fade_start)/(FADE_FRAMES-BLACK_FRAMES))
        cv.convertScaleAbs(frame, dst=frame, alpha=.5+.5*cos(math.pi*u))
    return frame
