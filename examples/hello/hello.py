"""Scene for the Hello, type-in project.  Rendering is driven by project.toml."""

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for _p in (ROOT, os.path.join(ROOT, "vendor")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import typein.style  # noqa: F401  (configures the frame and registers the font)
from typein.config import load
from typein.text import load_script
from typein.scene import TypeInScene

PROJECT = load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "project.toml"))
PROJECT.apply_text_overrides()

LINES = [line for kind, line in load_script(PROJECT.script) if kind == "text"]


class Essay(TypeInScene):
    LINES = LINES
    PHRASE = PROJECT.data["text"]["highlight"]
    BPM = PROJECT.data["timing"]["bpm"]
    MIN_HOLD = PROJECT.data["timing"]["min_hold"]
