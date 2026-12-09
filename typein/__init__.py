"""typein -- a programmable engine for type-in video essays.

Write the essay as one line per screen, give it a music track, and the engine
types it out at a fixed character rate, cuts every screen on the track's beat
grid, and interleaves generated segments (ASCII clips, Manim diagrams,
terminal-effect intros).  A video is described by a ``project.toml``; see the
README and ``docs/``.

Modules are split so that the non-Manim parts stay importable without Manim:

* :mod:`typein.config`   -- project files
* :mod:`typein.style`    -- frame, font, pacing constants (imports Manim)
* :mod:`typein.text`     -- script normalisation, wrapping, screen mobjects
* :mod:`typein.pacing`   -- beat grid and frame-budget arithmetic
* :mod:`typein.scene`    -- ``TypeInScene`` and ``CueScene``
* :mod:`typein.board`    -- the diagram toolkit (cards, dots, dashes)
* :mod:`typein.diagrams` -- the built-in diagram cues
* :mod:`typein.assembly` -- fit pieces to the grid, concat, mux
* :mod:`typein.audio`    -- loop / splice the music bed
* :mod:`typein.cli`      -- ``python -m typein ...``
"""

__version__ = "0.1.0"
