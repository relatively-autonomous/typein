"""The diagram toolkit: outlined cards, dots, dashed lines, cues.

Everything a cue draws is made from these primitives, so the diagram vocabulary
stays consistent across projects.  Cue prose is registered by normalised key;
a cue with no implementation is a hard error, never a silent skip.
"""

from __future__ import annotations

import re

import numpy as np
from manim import *

from . import style
from .style import FONT, FADE_OUT
from .text import normalize

# --- board look -------------------------------------------------------------
CARD_W = 10.7
CARD_TOP = 2.65
TITLE_SIZE = 16
ITEM_SIZE = 14
NOTE_SIZE = 14
PAD = 0.50
TITLE_GAP = 0.50
ITEM_GAP = 0.42
ITEM_LIFT = 0.12
COMPACT_W = 6.2
COMPACT_TITLE_SIZE = 16
COMPACT_ITEM_SIZE = 14
SPLIT_X = 3.3
SPLIT_Y = 0.2
STACK_W = 6.0
STACK_TITLE_SIZE = 16
STACK_ITEM_SIZE = 14
STACK_X = -3.5
RIGHT_X = 3.5
STACK_GAP = 0.35
CYAN = style.CYAN
GREEN_SPIRAL = style.GREEN_SPIRAL
PURPLE_SPIRAL = style.PURPLE_SPIRAL

# --- cue pacing -------------------------------------------------------------
CUE_SLOW = 3.0        # every board animation runs 3x slower
CUE_HOLD = 2.0        # minimum seconds the finished board stays up
CUE_FADE = FADE_OUT * CUE_SLOW

# --- cue parsing ------------------------------------------------------------
CUE_RE = re.compile(r"^\{\{\s*(?:(\d+)\s*:\s*)?(.*?)\s*\}\}$")
PHRASE = ""
KEYWORD_RE = re.compile(r"(?!)")


def phrase_re(phrase: str) -> re.Pattern:
    """Regex for a phrase; an empty phrase matches nothing."""
    words = phrase.split()
    if not words:
        return re.compile(r"(?!)")
    return re.compile(r"\s+".join(re.escape(w) for w in words), re.IGNORECASE)


def set_phrase(phrase: str) -> None:
    """Point the board highlighter at the project's phrase."""
    global PHRASE, KEYWORD_RE
    PHRASE = phrase
    KEYWORD_RE = phrase_re(phrase)


def cue_key(text: str) -> str:
    return " ".join(text.strip().lower().split())


def color_keyword(mob: Text, text: str):
    """Colour every keyword mention on a board mobject, quotes included."""
    hilite = style.HILITE
    for m in KEYWORD_RE.finditer(text):
        a, b = m.start(), m.end()
        # Text drops space glyphs: map character indices to glyph indices.
        mob[a - text[:a].count(" ") : b - text[:b].count(" ")].set_color(hilite)


def load_cue_items(path: str):
    """Return an ordered list of text screens and cue segments."""
    items = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("-"):
                line = line[1:].strip()
            if line.startswith("{{"):
                m = CUE_RE.match(line)
                if not m:
                    raise ValueError(f"unclosed / malformed cue line: {raw!r}")
                beats = int(m.group(1)) if m.group(1) else 2
                items.append(
                    {"type": "cue", "cue": " ".join(m.group(2).split()), "beats": beats}
                )
            else:
                text = normalize(line)
                if text:
                    items.append({"type": "text", "text": text})
    return items


# --- cue implementations ----------------------------------------------------
CUE_IMPLS = {}


def cue(text):
    def register(fn):
        CUE_IMPLS[cue_key(text)] = fn
        return fn

    return register


def make_item(
    main: str,
    note: str | None = None,
    item_size: float = ITEM_SIZE,
    note_size: float = NOTE_SIZE,
    max_width: float = CARD_W - 2 * PAD,
):
    t = Text(main, font=FONT, font_size=item_size)
    color_keyword(t, main)
    if note:
        n = Text(note, font=FONT, font_size=note_size)
        color_keyword(n, note)
        g = VGroup(t, n).arrange(RIGHT, buff=0.18, aligned_edge=DOWN)
    else:
        g = VGroup(t)
    if g.width > max_width:
        g.scale(max_width / g.width)
    return g


class Board:
    """A plain outlined card with a centred title and stacked, centred items."""

    def __init__(
        self,
        title: str,
        width: float = CARD_W,
        title_size: float = TITLE_SIZE,
        item_size: float = ITEM_SIZE,
        note_size: float = NOTE_SIZE,
        pad: float = PAD,
        title_gap: float = TITLE_GAP,
        item_gap: float = ITEM_GAP,
        min_height: float = 0.0,
    ):
        self.top = CARD_TOP
        self.center_x = 0.0
        self.width = width
        self.item_size = item_size
        self.note_size = note_size
        self.pad = pad
        self.title_gap = title_gap
        self.item_gap = item_gap
        self.min_height = min_height
        self.title = Text(title, font=FONT, font_size=title_size)
        color_keyword(self.title, title)
        if self.title.width > width - 2 * pad:
            self.title.scale((width - 2 * pad) / self.title.width)
        self.items = []
        h0 = max(2 * pad + self.title.height + title_gap, min_height)
        self.border = self._border(h0)
        self.divider = Line(
            [0, 0, 0], [0, 0, 0], stroke_width=2, color=WHITE
        )
        self._place()
        self.group = VGroup(self.border, self.title, self.divider)

    def _border(self, height: float):
        b = Rectangle(
            width=self.width,
            height=height,
            stroke_color=WHITE,
            stroke_width=3,
            fill_opacity=0,
        )
        b.move_to([self.center_x, self.top - height / 2, 0])
        return b

    def _place(self):
        ty = self.top - self.pad - self.title.height / 2
        self.title.move_to([self.center_x, ty, 0])
        div_y = self.top - self.pad - self.title.height - self.title_gap / 2
        inner = self.width / 2
        self.divider.put_start_and_end_on(
            [self.center_x - inner, div_y, 0],
            [self.center_x + inner, div_y, 0],
        )
        y = self.top - self.pad - self.title.height - self.title_gap
        for item in self.items:
            item.move_to([self.center_x, y - item.height / 2, 0])
            y -= item.height + self.item_gap

    def _height(self) -> float:
        if not self.items:
            return max(
                2 * self.pad + self.title.height + self.title_gap,
                self.min_height,
            )
        bottom = self.top - self.pad - self.title.height - self.title_gap
        for item in self.items:
            bottom -= item.height + self.item_gap
        bottom += self.item_gap
        return max(self.top - (bottom - self.pad), self.min_height)

    def add_static(self, main: str, note: str | None = None):
        item = make_item(
            main, note, self.item_size, self.note_size, self.width - 2 * self.pad
        )
        self.items.append(item)
        self._place()
        self.border.become(self._border(self._height()))
        self.group = VGroup(self.border, self.title, self.divider, *self.items)
        return item

    def erase_items(self, scene, run_time: float):
        if not self.items:
            return
        scene.play(
            *[item.animate.set_opacity(0) for item in self.items],
            run_time=run_time,
        )
        for item in self.items:
            self.group.remove(item)
        self.items = []

    def fade_in(self, scene, run_time: float = 0.28 * CUE_SLOW):
        """Fade the card back in without ever filling the border rectangle."""
        self.border.set_stroke(opacity=0)
        self.title.set_opacity(0)
        self.divider.set_stroke(opacity=0)
        for item in self.items:
            item.set_opacity(0)
        scene.add(self.group)
        scene.play(
            self.border.animate.set_stroke(opacity=1),
            self.title.animate.set_opacity(1),
            self.divider.animate.set_stroke(opacity=1),
            *[item.animate.set_opacity(1) for item in self.items],
            run_time=run_time,
        )

    def add_animated(self, scene, main: str, note: str | None = None):
        """Grow the bottom edge first, then slide the new item into it."""
        item = make_item(
            main, note, self.item_size, self.note_size, self.width - 2 * self.pad
        )
        self.items.append(item)
        self._place()
        item.shift(DOWN * ITEM_LIFT)
        item.set_opacity(0)
        self.group.add(item)
        new_border = self._border(self._height())
        scene.play(Transform(self.border, new_border), run_time=0.16 * CUE_SLOW)
        scene.play(
            item.animate.shift(UP * ITEM_LIFT).set_opacity(1),
            run_time=0.18 * CUE_SLOW,
        )
        return item


def fade_in_boards(scene, boards, run_time):
    """Bring several faded-out boards back together, without filling borders."""
    anims = []
    for b in boards:
        b.border.set_stroke(opacity=0)
        b.title.set_opacity(0)
        b.divider.set_stroke(opacity=0)
        for item in b.items:
            item.set_opacity(0)
        scene.add(b.group)
        anims.append(b.border.animate.set_stroke(opacity=1))
        anims.append(b.title.animate.set_opacity(1))
        anims.append(b.divider.animate.set_stroke(opacity=1))
        anims.extend(item.animate.set_opacity(1) for item in b.items)
    scene.play(*anims, run_time=run_time)


def make_dashes(start, end, dash_length=0.09, gap=0.09):
    a = np.array(start, dtype=float)
    b = np.array(end, dtype=float)
    vec = b - a
    length = np.linalg.norm(vec)
    if length < 1e-6:
        return VGroup()
    unit = vec / length
    out = []
    t = 0.0
    while t < length - 1e-6:
        p = a + unit * t
        q = a + unit * min(t + dash_length, length)
        out.append(Line(p, q, stroke_width=2, color=WHITE))
        t += dash_length + gap
    return VGroup(*out)


def make_dashed_rect(width, height, center=(0, 0, 0), dash=0.12, gap=0.09):
    cx, cy, _ = center
    left, right = cx - width / 2, cx + width / 2
    bottom, top = cy - height / 2, cy + height / 2
    return VGroup(
        make_dashes([left, top, 0], [right, top, 0], dash, gap),
        make_dashes([right, top, 0], [right, bottom, 0], dash, gap),
        make_dashes([right, bottom, 0], [left, bottom, 0], dash, gap),
        make_dashes([left, bottom, 0], [left, top, 0], dash, gap),
    )


def capture_opacities(mobjects):
    """Record the fill/stroke opacity of every leaf mobject."""
    captured = []
    for top in mobjects:
        for leaf in top.get_family():
            if leaf.submobjects:
                continue
            captured.append(
                (
                    leaf,
                    leaf.get_fill_opacity(),
                    leaf.get_stroke_opacity(),
                )
            )
    return captured


def fade_in_captured(scene, mobjects, captured, run_time):
    for m in mobjects:
        if m not in scene.mobjects:
            scene.add(m)
    tracker = ValueTracker(0.0)
    for leaf, fill, stroke in captured:
        def upd(m, dt, fill=fill, stroke=stroke):
            a = tracker.get_value()
            m.set_fill(opacity=fill * a)
            m.set_stroke(opacity=stroke * a)

        leaf.add_updater(upd)
    scene.play(tracker.animate.set_value(1.0), run_time=run_time)
    for leaf, fill, stroke in captured:
        leaf.clear_updaters()
        leaf.set_fill(opacity=fill)
        leaf.set_stroke(opacity=stroke)


def fade_factor_captured(scene, captured, start, end, run_time):
    tracker = ValueTracker(start)
    for leaf, fill, stroke in captured:
        def upd(m, dt, fill=fill, stroke=stroke):
            a = tracker.get_value()
            m.set_fill(opacity=fill * a)
            m.set_stroke(opacity=stroke * a)

        leaf.add_updater(upd)
    scene.play(tracker.animate.set_value(end), run_time=run_time)
    for leaf, fill, stroke in captured:
        leaf.clear_updaters()
        leaf.set_fill(opacity=fill * end)
        leaf.set_stroke(opacity=stroke * end)
