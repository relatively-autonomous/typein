"""Project files: a type-in video is a directory with a ``project.toml``.

    projects/my-essay/
        project.toml
        script.txt
        my_essay.py            # the Manim scene module, if it has one

Paths in ``[audio]`` and ``[assembly]`` are relative to the repository root;
``script`` and ``[render] scene`` are relative to the project directory.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULTS: dict = {
    "project": {
        "title": "",
        "slug": "",
        "script": "script.txt",
        "fps": 30,
    },
    "text": {
        "font_size": 34,
        "max_w": 12.4,
        "max_h": 7.0,
        "row_buff": 0.32,
        "cps": 30.0,
        "fade_out": 0.14,
        "gap": 0.10,
        "highlight": "",
        "thought_colour": "#888888",
    },
    "timing": {
        "bpm": 95.0,
        "min_hold": 0.90,
        "grid": "beat",
    },
    "audio": {
        "track": "",
        "beats": 0,
        "fade": 3.0,
        "gain": 0.0,
        "padms": 0,
        "passes": 0,
        "overlap": 0.0,
        "split": 0.0,
        "track_b": "",
        "padms_b": 0,
    },
    "render": {
        "scene": "",
        "scenes": [],
        "scene_dir": "",
        "partials": 4000,
    },
    "assembly": {
        "master": "",
        "pieces": [],
        "stills": {},
        "gif": {},
    },
}

PROJECT_FILE = "project.toml"


class Section(dict):
    """A dict that also reads like a namespace, e.g. ``p.timing.bpm``."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def get(self, name, default=None):
        return dict.get(self, name, default)


def _merge(defaults: dict, given: dict) -> Section:
    out = {}
    for key, value in defaults.items():
        if isinstance(value, dict) and isinstance(given.get(key), dict):
            out[key] = _merge(value, given[key])
        else:
            out[key] = given.get(key, value)
    for key, value in given.items():
        out.setdefault(key, value)
    return Section(out)


@dataclass
class Project:
    path: Path
    data: Section
    root: Path = field(default_factory=Path.cwd)

    # --- accessors ----------------------------------------------------------
    @property
    def dir(self) -> Path:
        return self.path.parent

    @property
    def title(self) -> str:
        return self.data["project"].get("title") or self.dir.name

    @property
    def slug(self) -> str:
        return self.data["project"].get("slug") or self.dir.name

    @property
    def script(self) -> Path:
        return self.dir / self.data["project"]["script"]

    @property
    def scene(self) -> str:
        """``file.py:ClassName`` for a single-scene project."""
        return self.data["render"].get("scene", "")

    @property
    def scenes(self) -> list[str]:
        return list(self.data["render"].get("scenes") or [])

    @property
    def scene_path(self) -> Path:
        if not self.scene:
            return Path()
        return self.dir / self.scene.split(":")[0]

    @property
    def scene_class(self) -> str:
        return self.scene.split(":")[-1] if self.scene else ""

    @property
    def master(self) -> Path:
        return self.root / self.data["assembly"]["master"]

    @property
    def work_dir(self) -> Path:
        """Where Manim writes the pieces, e.g. ``media/videos/my_essay/1080p30``."""
        rel = self.data["render"].get("scene_dir")
        if not rel:
            stem = self.scene_path.stem or self.slug.replace("-", "_")
            rel = f"media/videos/{stem}/1080p30"
        return self.root / rel

    def rel(self, value: str) -> Path:
        return self.root / value

    def apply_text_overrides(self) -> None:
        """Load a project's text metrics into the engine defaults."""
        from . import style

        t = self.data["text"]
        for name in ("font_size", "max_w", "max_h", "row_buff", "cps", "fade_out", "gap"):
            setattr(style, name.upper(), t[name])
        style.HILITE = style.YELLOW
        if t.get("thought_colour"):
            style.THOUGHT = t["thought_colour"]

    def audio_kwargs(self) -> dict:
        a = self.data["audio"]
        return {
            "track": str(self.rel(a["track"])) if a["track"] else "",
            "bpm": self.data["timing"]["bpm"],
            "beats": a["beats"],
            "fade": a["fade"],
            "gain": a["gain"],
            "padms": a["padms"],
            "passes": a["passes"],
            "overlap": a["overlap"],
            "split": a["split"],
            "track_b": str(self.rel(a["track_b"])) if a["track_b"] else "",
            "padms_b": a["padms_b"],
        }


def load(path: str | os.PathLike, root: str | os.PathLike | None = None) -> Project:
    path = Path(path).resolve()
    if path.is_dir():
        path = path / PROJECT_FILE
    with open(path, "rb") as fh:
        data = _merge(DEFAULTS, tomllib.load(fh))
    return Project(path=path, data=data, root=Path(root or os.getcwd()).resolve())


TEMPLATE = '''\
[project]
title = "{title}"
slug = "{slug}"
script = "script.txt"

[text]
# One phrase is highlighted; leave empty for no highlight.
highlight = ""

[timing]
bpm = 95.0
min_hold = 0.90

[audio]
track = ""
beats = 0
fade = 3.0

[render]
scene = "{slug_underscore}.py:Essay"
scenes = ["Essay"]

[assembly]
master = "media/videos/{slug_underscore}/Essay.mp4"
pieces = [
  {{ scene = "Essay", bpm = 95.0 }},
]
'''

SCENE_TEMPLATE = '''\
"""Scene for the {title} project.  Rendering is driven by project.toml."""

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
'''


def new(path: str | os.PathLike, title: str | None = None) -> Path:
    """Scaffold a new project directory; returns the project file."""
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    title = title or directory.name.replace("-", " ").title()
    slug = directory.name
    slug_underscore = slug.replace("-", "_")
    proj = directory / PROJECT_FILE
    if proj.exists():
        raise FileExistsError(f"{proj} already exists")
    proj.write_text(TEMPLATE.format(title=title, slug=slug, slug_underscore=slug_underscore))
    (directory / "script.txt").write_text(
        "Write one screen per line.\nThis is the second screen.\n"
    )
    (directory / f"{slug_underscore}.py").write_text(SCENE_TEMPLATE.format(title=title))
    return proj
