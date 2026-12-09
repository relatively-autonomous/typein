"""Pixelify Sans text drawn as pixels on top of an ASCII frame.

The ASCII clips draw their *art* with DejaVu Sans Mono on the character grid.
Words are different: they are set in Pixelify Sans at video resolution, so they
stay crisp and large instead of being quantised to the cell grid.

    draw_centred(img, ["faith in a box"], size=120, centre=(960, 540))
"""

from __future__ import annotations

import os

from PIL import ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_PATH = os.path.join(ROOT, "fonts", "PixelifySans.ttf")
WHITE = (255, 255, 255)

_cache: dict[int, ImageFont.FreeTypeFont] = {}


def font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _cache:
        _cache[size] = ImageFont.truetype(FONT_PATH, size)
    return _cache[size]


def block_height(size: int, count: int, spacing: float = 1.12) -> float:
    ascent, descent = font(size).getmetrics()
    return (count - 1) * size * spacing + ascent + descent


def draw_centred(img, lines, *, size: int = 120, centre=(960, 540),
                 fill=WHITE, spacing: float = 1.12, plate: bool = False,
                 pad: int = 26):
    """Draw lines centred on ``centre``; optionally a black plate behind them."""
    f = font(size)
    ascent, descent = f.getmetrics()
    draw = ImageDraw.Draw(img)
    total = block_height(size, len(lines), spacing)
    top = centre[1] - total / 2
    widest = max(f.getlength(line) for line in lines)

    if plate:
        x0 = centre[0] - widest / 2 - pad
        y0 = top - pad
        draw.rectangle((x0, y0, centre[0] + widest / 2 + pad, top + total + pad),
                       fill=(0, 0, 0))

    for i, line in enumerate(lines):
        baseline = top + i * size * spacing + ascent
        draw.text((centre[0], baseline), line, font=f, fill=fill, anchor="ms")
