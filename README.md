# typein

**A programmable engine for type-in video essays.**

Write the essay as one line per screen. Give it a music track. `typein` types the
text out at a fixed character rate in a pixel font, cuts every screen on the
track's beat grid, and interleaves generated segments — ASCII animation, Manim
diagrams, terminal-effect intros, stills, and plain animated-GIF inserts. The
output is a 1080p30 master whose picture and sound sit on the same grid.

The engine is the reusable part. Each video is a project directory: a script, a
`project.toml`, and (if it needs diagrams) a scene module.

## How a video is made

1. **Write** the essay — one line per screen in `script.txt`. Optional
   `{{ insert ... }}` lines mark where a generated segment goes.
2. **Measure** the track with `tools/measure_tempo.py` (or read its BPM from a
   previous measurement). This gives the beat length and how many whole beats
   fit in the file.
3. **Declare** the project in `project.toml`: script, highlight phrase, BPM,
   `min_hold`, audio loop length and fade, segment order.
4. **Check** before rendering — `python -m typein check projects/<slug>` reports
   row counts, any screen that had to auto-shrink, phrase counts, and missing
   diagram cues. It takes seconds; a bad screen takes minutes to find otherwise.
5. **Render** — `python -m typein render projects/<slug>`. Missing type-in
   pieces are rendered (each with its own cache), GIF inserts are rendered
   directly from their source files as plain animation, every piece is fitted
   to the cumulative beat grid, the pieces are concatenated, and the music bed
   is looped/spliced and muxed with a tail fade matched to the closing card.
6. **Publish** — `python -m typein chapters projects/<slug>` measures the cuts
   from the rendered video and writes the YouTube description.

## Quick start

```bash
git clone <this repo> typein && cd typein
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python -m typein new projects/my-essay
$EDITOR projects/my-essay/script.txt projects/my-essay/project.toml
python -m typein check  projects/my-essay
python -m typein render projects/my-essay
```

`projects/` is gitignored: video content stays local, and this repository holds
the reusable engine, tools, and generic documentation.

Manim's pieces go to `media/videos/<scene>/1080p30/`; the assembled master
goes to `media/videos/<project>/`. The silent master is `<Name>.mp4`; the final
video is `<Name>-music.mp4`.

A bundled environment may live in `.mamba/` (not committed). If you have it,
run everything with its interpreter:

```bash
PY=./.mamba/envs/.menv/bin/python
$PY -m typein check projects/my-essay
```

A project can add a convenience wrapper named `render_<name>.sh`.

Animated GIFs are native inserts, not textmode or ASCII effects. Add a `gif`
entry with a whole-beat length to `[assembly] pieces`; the engine loops the real
GIF, preserves its colours and aspect ratio, centres it on black and fits the
output to the beat grid. See
[Segments](docs/segments.md#animated-gifs) for the syntax.

Optional web-sketched clips (textmode.js rendered through headless Chromium) are
for effects the terminal raster cannot express, such as layers, shaders or a
pixel/tileset look. They are produced outside the render path by
`tools/ascii_clip_web.py`; see [tools/web/README.md](tools/web/README.md).

## Repository layout

```
typein/            the engine (see below)
projects/          local-only video projects (gitignored)
tools/             measure_tempo, ascii_clip, ascii_clip_web (optional), pdf_extract, youtube_description
fonts/             Press Start 2P, Pixelify Sans, DejaVu Sans Mono
vendor/            asciimatics, pyfiglet, wcwidth, terminaltexteffects (MIT)
docs/              guides: scripting, timing, segments, internals
```

The engine:

| module | role |
|---|---|
| `typein.config` | project files and defaults |
| `typein.style` | frame, font, colours, `frames()` |
| `typein.text` | normalisation, phrase highlighting, wrapping, screens |
| `typein.pacing` | beat grid, cut targets, frame-budget fitting |
| `typein.scene` | `TypeInScene` (plain essay) and `CueScene` (diagrams between screens) |
| `typein.board` | cards, dots, dashed lines, cue registry |
| `typein.assembly` | render pieces, fit them to the grid, concat |
| `typein.audio` | loop / splice the bed and mux |
| `typein.cli` | `python -m typein ...` |

## Documentation

- [Getting started](docs/getting-started.md)
- [Writing a script](docs/writing-a-script.md)
- [Timing and audio](docs/timing-and-audio.md)
- [Segments](docs/segments.md)
- [PDF extraction](docs/pdf-extraction.md)
- [Internals](docs/internals.md)

## Licence

MIT for the engine. Bundled fonts and libraries keep their own licences — see
[CREDITS.md](CREDITS.md). Project content, renders, and music are kept local and
are not distributed with the repository; each local `project.toml` names the
track it expects.
