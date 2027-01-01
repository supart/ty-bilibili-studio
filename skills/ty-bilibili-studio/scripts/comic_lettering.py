"""Render a transparent caption or comic sticker. Pillow only; coordinates in px."""
from PIL import Image, ImageDraw, ImageFont


def pop(progress):
    """Short overshoot, then settle. Use as scale, not opacity."""
    if progress <= 0:
        return 0.0
    u = min(progress, 1.0) - 1.0
    return 1.0 + 2.25 * u**3 + 1.25 * u**2


def lettering(text, font_path, size, *, fill=None, stroke=None, depth=None,
              ink="#1c1834", border="#ffffff", subtitle=False):
    if not text.strip() or "\n" in text or size < 1:
        raise ValueError("Use one nonempty line and a positive font size")
    font = ImageFont.truetype(str(font_path), size)
    if fill is None:
        fill = "#fffef9" if subtitle else "#ffdf3b"
    if stroke is None:
        stroke = max(1, round(size * (.10 if subtitle else .083)))
    if depth is None:
        depth = max(1, round(size * (.04 if subtitle else .078)))
    if stroke < 0 or depth < 0:
        raise ValueError("Use nonnegative stroke and depth")
    left, top, right, bottom = font.getbbox(text)
    pad = 3 * stroke + depth + 8
    layer = Image.new("RGBA", (right-left+2*pad, bottom-top+2*pad))
    draw = ImageDraw.Draw(layer)

    def write(offset, color, width, edge):
        draw.text((pad-left+offset, pad-top+offset), text, font=font, fill=color,
                  stroke_width=width, stroke_fill=edge)

    if not subtitle and border:
        for offset in (depth, 0):
            write(offset, border, stroke+stroke//2, border)
    write(depth, ink, stroke, ink)
    write(0, fill, stroke, ink)
    write(0, fill, max(1, stroke//5) if stroke else 0, fill)
    return layer
