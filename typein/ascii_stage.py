"""Headless asciimatics capture: character grid -> 1920x1080 frames.

asciimatics is a curses library, so ``Screen.open()`` needs a terminal and
cannot be used inside a render.  Everything that draws, however, only ever
talks to a canvas, and ``asciimatics.screen._AbstractCanvas`` is a complete
character buffer that needs no terminal at all.  This module subclasses it,
drives Effects frame by frame, and rasterises the resulting grid to RGB for
ffmpeg.

Three asciimatics assumptions that are not enforced anywhere:

* call ``reset()`` on every effect before frame 0 -- ``Scroll`` raises
  ``TypeError: int - NoneType`` and ``Stars`` draws nothing otherwise;
* clear the buffer **once per scene**, never per frame -- effects are
  incremental and erase themselves, so clearing each frame leaves only the
  first one visible;
* effects count frames, not seconds -- output is deterministic and cacheable.

The raster model is a terminal: every cell is one glyph on a black background,
so blank cells *erase* whatever was underneath.  That is what makes the opaque
plate behind the figlet word work.
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "vendor")
if VENDOR not in sys.path:
    sys.path.insert(0, VENDOR)

from PIL import Image, ImageDraw, ImageFont

from asciimatics.constants import A_BOLD, A_REVERSE, A_UNDERLINE
from asciimatics.effects import Effect, Print
from asciimatics.renderers import (
    FigletText,
    Fire,
    Kaleidoscope,
    Rainbow,
    RotatedDuplicate,
    StaticRenderer,
)
from asciimatics.screen import Screen, _AbstractCanvas

# --- frame and grid ---------------------------------------------------------
WIDTH, HEIGHT = 1920, 1080
FPS = 30
# 120x36 keeps terminal pixels 2:1 (16x30 px) and leaves the rotating block
# enough headroom to stay inside the frame.  It is also the smallest glyph the
# figlet art survives at: 144x43 and denser turn the strokes into dashes.
COLS, ROWS = 120, 36
CELL_W = WIDTH / COLS          # 16.0 px
CELL_H = HEIGHT / ROWS         # 30.0 px
FONT_PATH = os.path.join(ROOT, "fonts", "DejaVuSansMono-Regular.ttf")
ADVANCE_RATIO = 0.6            # DejaVu Sans Mono: advance = 0.6 * size

# --- colours ----------------------------------------------------------------
_ANSI8 = [
    (0x00, 0x00, 0x00),
    (0x80, 0x00, 0x00),
    (0x00, 0x80, 0x00),
    (0x80, 0x80, 0x00),
    (0x00, 0x00, 0x80),
    (0x80, 0x00, 0x80),
    (0x00, 0x80, 0x80),
    (0xff, 0xff, 0xff),        # COLOUR_WHITE is video white, not terminal grey
]
_CUBE = (0x00, 0x5f, 0x87, 0xaf, 0xd7, 0xff)


def rgb(colour: int) -> tuple[int, int, int]:
    """xterm-256 palette index -> RGB."""
    c = int(colour)
    if c < 8:
        return _ANSI8[c]
    if c < 16:
        bright = 0xff if c & 8 else 0x80
        return tuple(bright if c & (4 >> i) else 0 for i in range(3))
    if c < 232:
        c -= 16
        return (_CUBE[c // 36], _CUBE[(c // 6) % 6], _CUBE[c % 6])
    v = 8 + (c - 232) * 10
    return (v, v, v)


# --- rasteriser -------------------------------------------------------------
class Raster:
    """Draw a character grid as RGB, one cell at a time, glyph-mask cached."""

    def __init__(self, cols: int = COLS, rows: int = ROWS, font_path: str = FONT_PATH,
                 block_hash: bool = False):
        self.cols, self.rows = cols, rows
        self.cell_w = WIDTH / cols
        self.cell_h = HEIGHT / rows
        self.font = ImageFont.truetype(font_path, self.cell_w / ADVANCE_RATIO)
        self.ascent, self.descent = self.font.getmetrics()
        self.block_hash = block_hash
        self._masks: dict[tuple[str, bool], Image.Image] = {}
        self._tints: dict[tuple[tuple[int, int, int], bool], Image.Image] = {}

        # one spare pixel on every side: DejaVu at this size is 1px taller than
        # the cell, and bold strokes widen by 1px.  Pasting at -1 keeps the
        # glyph intact instead of clipping its top.
        self._w = int(round(self.cell_w)) + 2
        self._h = int(round(self.cell_h)) + 2
        # Natural cell height for this font size; the mask is squashed to the
        # actual cell so any grid (not just 2:1) keeps its rows aligned.
        self._natural_h = self.ascent + self.descent

    def _mask(self, char: str, bold: bool) -> Image.Image:
        key = (char, bold)
        mask = self._masks.get(key)
        if mask is None:
            if char == "#" and self.block_hash:
                # figlet art is solid blocks in a terminal because '#' fills the
                # cell; at video size the font's own '#' leaves gaps, so draw
                # the cell as a filled block instead.
                mask = Image.new("L", (self._w, self._h), 0)
                ImageDraw.Draw(mask).rectangle(
                    (1, 2, self._w - 2, self._h - 3), fill=255)
                self._masks[key] = mask
                return mask
            natural = Image.new("L", (self._w - 2, self._natural_h), 0)
            ImageDraw.Draw(natural).text(
                (0, self.ascent),
                char,
                font=self.font,
                fill=255,
                anchor="ls",
                stroke_width=1 if bold else 0,
                stroke_fill=255,
            )
            scaled = natural.resize((self._w - 2, self._h - 2), Image.LANCZOS)
            mask = Image.new("L", (self._w, self._h), 0)
            mask.paste(scaled, (1, 1))
            self._masks[key] = mask
        return mask

    def _tint(self, colour: tuple[int, int, int], bold: bool) -> Image.Image:
        key = (colour, bold)
        tint = self._tints.get(key)
        if tint is None:
            tint = Image.new("RGB", (self._w, self._h), colour)
            self._tints[key] = tint
        return tint

    def render(self, plain: list[str], colours: list[list[tuple[int, int, int]]]) -> Image.Image:
        img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        for y, row in enumerate(plain):
            cells = colours[y]
            top = int(round(y * self.cell_h)) - 1
            for x, char in enumerate(row):
                fg, attr, bg = cells[x]
                if char == " " and not bg:
                    continue
                bold = bool(attr & A_BOLD)
                left = int(round(x * self.cell_w)) - 1
                if bg:
                    # fire with bg=True paints cells by background colour only
                    img.paste(self._tint(rgb(bg), bold),
                              (left, top, left + self._w, top + self._h))
                if char == " ":
                    continue
                # A_REVERSE is 3 (bold|normal) in asciimatics, so a plain bold
                # cell must not be mistaken for a reversed one.
                if (attr & A_REVERSE) == A_REVERSE:
                    fg, bg = bg, fg
                    img.paste(self._tint(rgb(fg), bold),
                              (left, top, left + self._w, top + self._h))
                img.paste(self._tint(rgb(fg), bold), (left, top), self._mask(char, bold))
                if attr & A_UNDERLINE:
                    ImageDraw.Draw(img).line(
                        [(left + 1, top + int(self.cell_h) - 2),
                         (left + self._w - 1, top + int(self.cell_h) - 2)],
                        fill=rgb(fg),
                    )
        return img


# --- off-screen screen ------------------------------------------------------
class OffscreenScreen(_AbstractCanvas):
    """A Screen that never touches a terminal."""

    def __init__(self, height: int = ROWS, width: int = COLS,
                 buffer_height: int | None = None, colours: int = 256,
                 unicode_aware: bool = True):
        super().__init__(height, width, buffer_height, colours, unicode_aware)
        self.is_a_tty = True
        self.has_mouse = False

    # terminal plumbing: all no-ops
    def _reset(self):
        pass

    def refresh(self):
        pass

    def get_event(self):
        return None

    def wait_for_input(self, timeout):
        return None

    def has_resized(self):
        return False

    def close(self, restore=True):
        pass

    def set_title(self, title):
        pass

    def open_url(self, url):
        pass

    # frame access
    def cells(self):
        """(rows of characters, rows of (fg, attr, bg)) for the current frame."""
        return self._buffer.plain_image, self._buffer.colour_map


class BlankRect(Effect):
    """Blank a rectangle of cells, erasing whatever an earlier effect drew."""

    def __init__(self, screen, x: int, y: int, width: int, height: int, **kwargs):
        super().__init__(screen, **kwargs)
        self._x, self._y, self._w, self._h = x, y, width, height

    def reset(self):
        pass

    def _update(self, frame_no):
        self._screen.clear_buffer(Screen.COLOUR_WHITE, 0, Screen.COLOUR_BLACK,
                                  self._x, self._y, self._w, self._h)

    @property
    def stop_frame(self):
        return 0


# --- scene construction -----------------------------------------------------
def _contract(lines: list[str], factor: int) -> list[str]:
    """Block-downsample figlet art: any ink in a factor x factor box stays ink.

    Kaleidoscope maps one cell to one cell, so the art's on-screen size is its
    character size.  Halving the art halves the rotating block, which is what
    keeps it inside the frame instead of being clipped at the edges.
    """
    if factor <= 1:
        return lines
    width = max(len(line) for line in lines)
    padded = [line.ljust(width) for line in lines]
    out = []
    for y in range(0, len(padded) - factor + 1, factor):
        row = []
        for x in range(0, width - factor + 1, factor):
            ink = any(padded[y + dy][x + dx] != " "
                      for dy in range(factor) for dx in range(factor))
            row.append("#" if ink else " ")
        out.append("".join(row))
    return out


def kaleidoscope_scene(words: str, *, cell_font: str = "banner",
                       cell_width: int | None = None, cell_height: int | None = None,
                       cell_repeats: int = 1, shrink: int = 2,
                       word_font: str = "banner", symmetry: int = 0,
                       spin: float = 20.0, colour: int = Screen.COLOUR_WHITE,
                       caption_pos: str = "none", cols: int = COLS, rows: int = ROWS):
    """Rainbow kaleidoscope built exactly like asciimatics' samples/kaleidoscope.py.

    Cell, mirror and symmetry follow the reference recording (media/ascii/137149.json):
    a single line of ``banner`` figlet text, half the screen width, mirrored by
    RotatedDuplicate, then tiled at N-fold symmetry.  That is deliberately sparse
    and blocky -- big black gaps, ``##`` blocks -- not a filled mandala.

    ``caption_pos`` optionally lays the word back on top, readable, on an opaque
    plate.  The reference has no caption; it is off by default.

    ``cell_width`` matters more than it looks: Kaleidoscope samples the rotated
    cell and silently drops anything outside it, so a cell narrower than the
    rotation disk leaves the frame nearly empty.
    """
    screen = OffscreenScreen(height=rows, width=cols)
    if cell_width is None:
        cell_width = screen.width // 2

    lines = list(next(iter(FigletText(words, font=cell_font, width=cell_width).images)))
    art = _contract(lines, shrink)
    block = "\n".join(art * cell_repeats)
    if cell_height is None:
        # fit the stacked text, but never smaller than the square cell: a cell
        # shorter than its content gets cropped by RotatedDuplicate, and one
        # that is too short for the rotation disk leaves frames almost empty
        cell_height = max(cell_width, 2 * len(art) * cell_repeats + 2)
    cell = RotatedDuplicate(cell_width, cell_height, StaticRenderer([block]))
    speed = max(1, round(FPS / spin))
    pattern = Print(
        screen,
        Kaleidoscope(screen.height, screen.width, Rainbow(screen, cell), symmetry),
        0, x=0,
        speed=speed,
        transparent=False,
    )
    effects = [pattern]

    meta = {
        "cols": screen.width,
        "rows": screen.height,
        "cell": [WIDTH / screen.width, HEIGHT / screen.height],
        "font_size": round(WIDTH / screen.width / ADVANCE_RATIO, 2),
        "word": words,
        "cell_width": cell_width,
        "cell_height": cell_height,
        "cell_repeats": cell_repeats,
        "shrink": shrink,
        "art": [max(len(a) for a in art), len(art)],
        "symmetry": symmetry,
        "spin": FPS / speed,
        "caption_pos": caption_pos,
        "plate": None,
        "caption": None,
    }

    if caption_pos != "none":
        word = FigletText(words, font=word_font, width=screen.width * 3 // 5)
        wx = (screen.width - word.max_width) // 2
        if caption_pos == "bottom":
            wy = screen.height - word.max_height - 2
        else:
            wy = (screen.height - word.max_height) // 2
        effects.append(BlankRect(screen, wx - 1, wy - 1,
                                 word.max_width + 2, word.max_height + 2))
        effects.append(Print(screen, word, wy, x=wx, colour=colour, speed=1))
        meta["plate"] = [wx - 1, wy - 1, word.max_width + 2, word.max_height + 2]
        meta["caption"] = [wx, wy, word.max_width, word.max_height]

    return screen, effects, meta


# --- fire scene -------------------------------------------------------------
def fire_scene(words: str | None = None, *, cols: int = COLS, rows: int = ROWS,
               word_font: str = "banner", emitter: str = "line",
               intensity: float | None = None, spot: int | None = None,
               bg: bool = False, show_word: bool = True, plate: bool = False,
               word_colour: int | None = None):
    """asciimatics' samples/fire.py.

    ``emitter="line"`` is a full-width heat line (the sample's first scene) and
    ``emitter="text"`` uses the figlet word as the heat source, so the fire
    rises out of the letters (the sample's second scene).  ``bg=True`` renders
    the sample's background-colour fire, which is a solid colour field rather
    than characters.
    """
    screen = OffscreenScreen(height=rows, width=cols)

    fig = lines = None
    if words:
        fig = FigletText(words, font=word_font, width=cols - 8)
        lines = list(next(iter(fig.images)))

    if emitter == "text" and lines:
        heat = "\n".join(lines)
        intensity = 0.4 if intensity is None else intensity
        spot = 40 if spot is None else spot
    else:
        heat = "*" * int(cols * 0.8)
        intensity = 0.8 if intensity is None else intensity
        spot = 60 if spot is None else spot

    if word_colour is None:
        word_colour = Screen.COLOUR_BLACK if bg else Screen.COLOUR_WHITE

    effects = [Print(
        screen,
        Fire(rows, cols, heat, intensity, spot, screen.colours, bg=bg),
        0, speed=1, transparent=False,
    )]

    meta = {
        "cols": cols, "rows": rows,
        "cell": [WIDTH / cols, HEIGHT / rows],
        "font_size": round(WIDTH / cols / ADVANCE_RATIO, 2),
        "words": words,
        "emitter": emitter,
        "bg": bg,
        "intensity": intensity,
        "spot": spot,
        "word": None,
    }

    if words and show_word and lines:
        e_height = len(lines)
        e_width = max(len(line) for line in lines)
        wx = (cols - e_width) // 2
        wy = (rows - e_height) // 2 if emitter != "text" else rows - e_height
        if plate:
            effects.append(BlankRect(screen, wx - 1, wy - 1, e_width + 2, e_height + 2))
        effects.append(Print(screen, fig, wy, x=wx, colour=word_colour, speed=1))
        meta["word"] = [wx, wy, e_width, e_height]

    return screen, effects, meta


def capture(screen, effects, n_frames: int, raster: Raster | None = None):
    """Yield rendered frames for a scene, deterministically."""
    for effect in effects:
        effect.reset()
    screen.clear_buffer(Screen.COLOUR_WHITE, 0, Screen.COLOUR_BLACK)
    raster = raster or Raster(screen.width, screen.height)
    for frame in range(n_frames):
        for effect in effects:
            effect.update(frame)
        plain, colours = screen.cells()
        yield raster.render(plain, colours)


# --- encoding ---------------------------------------------------------------
class FrameWriter:
    """Pipe raw RGB frames into ffmpeg; same encoder settings as the masters."""

    def __init__(self, path: str, fps: int = FPS, width: int = WIDTH,
                 height: int = HEIGHT, crf: int = 18):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            path,
        ]
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, frame: Image.Image):
        self._proc.stdin.write(frame.tobytes())

    def close(self):
        self._proc.stdin.close()
        if self._proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed writing {self.path}")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
