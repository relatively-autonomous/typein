"""Frame, font and look.  Importing this module configures Manim.

The values here are the engine defaults.  A project may override the text
metrics (``font_size``, ``cps``, ``max_w`` ...) in its ``project.toml``; the
scene classes read those overrides.
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "vendor")
FONTS = os.path.join(ROOT, "fonts")
for _p in (ROOT, VENDOR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import manimpango  # noqa: E402
from manim import *  # noqa: F401,F403,E402

# --- frame: 1920x1080, 16:9 world units -------------------------------------
config.pixel_width = 1920
config.pixel_height = 1080
config.frame_width = 14.222
config.frame_height = 8.0
config.frame_rate = 30

# --- font -------------------------------------------------------------------
manimpango.register_font(os.path.join(FONTS, "PressStart2P-Regular.ttf"))
FONT = "Press Start 2P"

# --- look & pacing ----------------------------------------------------------
FONT_SIZE = 34
MAX_W = 12.4          # usable width in world units
MAX_H = 7.0           # usable height in world units
ROW_BUFF = 0.32       # gap between wrapped rows
CPS = 30.0            # characters per second
FADE_OUT = 0.14
GAP = 0.10            # cursor distance from the last typed glyph
MAX_CHARS = 26        # practical longest token/row before auto-scaling

# --- colours ----------------------------------------------------------------
HILITE = YELLOW       # every unquoted mention of the project's phrase
THOUGHT = GRAY        # lines starting with "["
CYAN = "#4DE8E8"      # explicitly requested by a diagram cue
GREEN_SPIRAL = "#38E07A"
PURPLE_SPIRAL = "#A86BFF"

FPS = config.frame_rate


def frames(t: float, fps: float | None = None) -> float:
    """Round a duration to a whole number of frames.

    Manim advances its clock one animation frame at a time, so an unaligned
    duration silently gains up to a frame per animation and walks the cuts off
    the beat grid.  Everything that must land on the grid goes through here.
    """
    fps = fps or config.frame_rate
    return max(1, int(round(t * fps + 1e-6))) / fps


def char_width(font: str = FONT, font_size: float = FONT_SIZE) -> float:
    """Advance width of one character cell in world units."""
    return Text("0" * 100, font=font, font_size=font_size).width / 100


def char_height(font: str = FONT, font_size: float = FONT_SIZE) -> float:
    """Cap height of one character cell in world units."""
    return Text("H", font=font, font_size=font_size).height


def max_chars(max_w: float = MAX_W, font: str = FONT, font_size: float = FONT_SIZE) -> int:
    """How many character cells fit across the usable width."""
    return max(8, int(max_w / char_width(font, font_size)))


def make_cursor(font: str = FONT, font_size: float = FONT_SIZE):
    """A block cursor one cell wide and one glyph tall."""
    return Rectangle(
        width=char_width(font, font_size),
        height=char_height(font, font_size),
        stroke_width=0,
        fill_color=WHITE,
        fill_opacity=1,
    )
