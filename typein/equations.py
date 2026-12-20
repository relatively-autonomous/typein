"""LaTeX equation helpers: isolate and highlight named parts.

Manim's ``MathTex`` shells out to ``latex`` and ``dvisvgm``; a TeX
distribution (TinyTeX is enough) must be on PATH.  Curated LaTeX extracted
from PDFs can be driven straight from ``equations.json`` produced by
``tools/pdf_extract.py``.

Example cue implementation::

    from typein.equations import Equation, box_part, color_part

    eq = Equation(
        r"S_{i,j,k,c} = \\mu_{j,c} + \\alpha_i + \\gamma_k + \\epsilon_{i,j,k,c}",
        parts=[r"\\mu_{j,c}", r"\\alpha_i", r"\\gamma_k", r"\\epsilon_{i,j,k,c}"],
    )
    self.play(Write(eq))
    self.play(eq.part(r"\\alpha_i").animate.set_color(style.HILITE))
    self.play(Create(box_part(eq, r"\\gamma_k")))
"""

from __future__ import annotations

from manim import MathTex, SurroundingRectangle

from . import style

EQUATION_SIZE = 44
PART_BUFF = 0.08


class Equation(MathTex):
    """A ``MathTex`` with named, isolated parts for highlighting."""

    def __init__(self, tex: str, parts=(), **kwargs):
        self.tex_source = tex
        self.parts = tuple(parts or ())
        kwargs.setdefault("font_size", EQUATION_SIZE)
        super().__init__(tex, substrings_to_isolate=list(self.parts), **kwargs)

    def part(self, tex: str):
        """Return the isolated mobject for a substring used in ``parts``."""
        found = self.get_part_by_tex(tex)
        if found is None or len(found) == 0:
            raise KeyError(f"{tex!r} is not an isolated part of {self.tex_source!r}")
        return found


def color_part(eq: Equation, tex: str, color=None):
    """Colour one named part (default: the project highlight colour)."""
    part = eq.part(tex)
    part.set_color(style.HILITE if color is None else color)
    return part


def box_part(eq: Equation, tex: str, color=None, buff: float = PART_BUFF, **kwargs):
    """Build a ``SurroundingRectangle`` around one named part."""
    return SurroundingRectangle(
        eq.part(tex),
        color=style.HILITE if color is None else color,
        buff=buff,
        **kwargs,
    )
