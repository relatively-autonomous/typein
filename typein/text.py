"""Script normalisation, phrase highlighting, wrapping and screen mobjects.

The text side of the engine is deliberately small: one line of the script is one
screen, a screen is a group of wrapped rows, and the only inline styling is a
single highlighted phrase (plus a colour for ``[ ... ]`` asides).

Manim drops space glyphs, so character indices in the source text are *not*
glyph indices in a ``Text`` mobject.  Every place that colours a substring maps
character index -> glyph index by subtracting the number of spaces before it.
"""

from __future__ import annotations

import os
import re
import unicodedata

from manim import DOWN, LEFT, Text, VGroup, YELLOW

from .style import (
    FONT,
    FONT_SIZE,
    HILITE,
    MAX_H,
    MAX_W,
    ROW_BUFF,
    THOUGHT,
    max_chars as _max_chars,
)

DEFAULT_PHRASE = ""


def normalize(raw: str) -> str:
    """Fold smart punctuation to ASCII and drop markdown emphasis."""
    s = unicodedata.normalize("NFKD", raw.strip())
    s = (
        s.replace("\u2018", "'").replace("\u2019", "'")
        .replace("\u201c", '"').replace("\u201d", '"')
        .replace("\u2014", "--").replace("\u2013", "-")
        .replace("\u2026", "...")
    )
    s = s.replace("*", "")          # markdown italics/bold markers
    s = re.sub(r"^[-*]\s+", "", s)  # tolerate pasted "- bullet" lines
    s = "".join(ch for ch in s if ch.isascii())
    return " ".join(s.split())


def load_lines(path: str) -> list[str]:
    """One normalised, non-blank screen per line."""
    with open(path, encoding="utf-8") as fh:
        lines = [normalize(ln) for ln in fh]
    return [ln for ln in lines if ln]


def load_script(path: str) -> list[tuple[str, str]]:
    """Parse a script with insert cues into ``("text"|"cue", value)`` items.

    A cue is a line of the form ``{{ insert something }}``; it splits the text
    into blocks and is resolved to a segment by the project's scene module.
    """
    items: list[tuple[str, str]] = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            s = raw.strip()
            if not s:
                continue
            if s.startswith("- "):
                s = s[2:].strip()
            if s.startswith("{{"):
                items.append(("cue", s.strip("{}").strip()))
            else:
                text = normalize(s)
                if text:
                    items.append(("text", text))
    return items


def phrase_pattern(phrase: str) -> re.Pattern:
    """Case-insensitive regex for a phrase; an empty phrase matches nothing."""
    parts = [re.escape(w) for w in phrase.split()]
    if not parts:
        return re.compile(r"(?!)")
    return re.compile(r"\s+".join(parts), re.IGNORECASE)


def _matches(word: str, target: str, last: bool) -> bool:
    """A phrase word matches; the last word may carry trailing punctuation."""
    if word.lower() == target.lower():
        return True
    if not last:
        return False
    body = word[: len(target)]
    tail = word[len(target):]
    return body.lower() == target.lower() and bool(tail) and not tail[0].isalnum()


def tokens(text: str, phrase: str = DEFAULT_PHRASE) -> list[str]:
    """Split into words, keeping the highlighted phrase atomic.

    An atomic token means a line break can never fall inside the phrase; a
    trailing punctuation mark on the last word is allowed.
    """
    words = text.split()
    target = phrase.split()
    n = len(target)
    if n == 0:
        return words
    merged, k = [], 0
    while k < len(words):
        window = words[k:k + n]
        if len(window) == n and all(
            _matches(w, t, i == n - 1) for i, (w, t) in enumerate(zip(window, target))
        ):
            merged.append(" ".join(window))
            k += n
        else:
            merged.append(words[k])
            k += 1
    return merged


def hilite_spans(line: str, phrase: str = DEFAULT_PHRASE) -> list[tuple[int, int]]:
    """Character ranges of phrase mentions that are NOT wrapped in quotes."""
    spans = []
    for m in phrase_pattern(phrase).finditer(line):
        before = line[m.start() - 1] if m.start() else ""
        after = line[m.end()] if m.end() < len(line) else ""
        if before in "\"'" and after in "\"'":
            continue                      # quoted -> stays default colour
        spans.append((m.start(), m.end()))
    return spans


def wrap(text: str, max_chars: int, phrase: str = DEFAULT_PHRASE) -> list[str]:
    """Balanced word wrap: minimum raggedness (squared slack) via DP."""
    words = tokens(text, phrase)
    n = len(words)
    best = [float("inf")] * (n + 1)
    best[0] = 0.0
    cut = [0] * (n + 1)

    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            row = " ".join(words[i:j])
            forced = i == j - 1          # a single over-long word still fits
            if len(row) > max_chars and not forced:
                break
            slack = max(0, max_chars - len(row)) ** 2
            if j == n:               # don't punish a short final row
                slack = 0
            cost = best[i] + slack
            if cost < best[j]:
                best[j], cut[j] = cost, i

    rows, j = [], n
    while j > 0:
        rows.append(" ".join(words[cut[j]:j]))
        j = cut[j]
    return rows[::-1]


def build_screen(
    line: str,
    max_chars: int,
    phrase: str = DEFAULT_PHRASE,
    hilite=HILITE,
    thought=None,
    font: str = FONT,
    font_size: float = FONT_SIZE,
    max_w: float = MAX_W,
    max_h: float = MAX_H,
    row_buff: float = ROW_BUFF,
):
    """One screen: the wrapped rows, their Text group, and the auto-scale."""
    rows = wrap(line, max_chars, phrase)
    spans = hilite_spans(line, phrase)
    thought_colour = thought if (thought is not None and line.startswith("[")) else None
    texts, offset = [], 0
    for r in rows:
        t = Text(r, font=font, font_size=font_size)
        if thought_colour is not None:
            t.set_color(thought_colour)
        for s, e in spans:
            if s >= offset and e <= offset + len(r):
                a, b = s - offset, e - offset
                # Text drops space glyphs: map char index -> glyph index.
                t[a - r[:a].count(" ") : b - r[:b].count(" ")].set_color(hilite)
        texts.append(t)
        offset += len(r) + 1
    group = VGroup(*texts)
    group.arrange(DOWN, buff=row_buff, aligned_edge=LEFT)
    group.move_to([0, 0, 0])
    scale = min(1.0, max_w / group.width, max_h / group.height)
    if scale < 1.0:
        group.scale(scale)
    return rows, group, scale


def build_screens(
    lines: list[str],
    phrase: str = DEFAULT_PHRASE,
    hilite=HILITE,
    thought=None,
    font: str = FONT,
    font_size: float = FONT_SIZE,
    max_w: float = MAX_W,
    max_h: float = MAX_H,
    row_buff: float = ROW_BUFF,
):
    """One VGroup of rows per script line, plus the text of each row."""
    chars = _max_chars(max_w, font, font_size)
    return [
        build_screen(
            line, chars, phrase, hilite, thought, font, font_size, max_w, max_h, row_buff
        )
        for line in lines
    ]


def screen_stats(screens) -> dict:
    """Rows / auto-scale counts for the pre-render check."""
    return {
        "screens": len(screens),
        "rows_max": max((len(rows) for rows, _, _ in screens), default=0),
        "scaled": sum(1 for _, _, s in screens if s < 1.0),
        "max_w": max((g.width for _, g, _ in screens), default=0.0),
    }
