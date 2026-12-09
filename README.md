# typein

**A programmable engine for type-in video essays.**

Write the essay as one line per screen. Give it a music track. `typein` types the
text out at a fixed character rate in a pixel font, cuts every screen on the
track's beat grid, and interleaves generated segments — ASCII animation, Manim
diagrams, terminal-effect intros, stills. The output is a 1080p30 master whose
picture and sound sit on the same grid.

The engine is the reusable part. Each video is a project directory: a script, a
`project.toml`, and (if it needs diagrams) a scene module.

## Examples

| | |
|---|---|
| [![Legal semantics cannot be automated](docs/posters/legal-semantics.jpg)](https://www.youtube.com/watch?v=5I4xmGeqbxk) | **Legal semantics cannot be automated** — a plain type-in essay. One line per screen, one highlighted phrase, cut on a 95 BPM grid. [Watch](https://www.youtube.com/watch?v=5I4xmGeqbxk) · [`projects/legal-semantics`](projects/legal-semantics) |
| [![All aboard the anti-hype train](docs/posters/faith-in-a-box.jpg)](https://www.youtube.com/watch?v=IiBxVyazz2c) | **All aboard the anti-hype train** — type-in pieces interleaved with ASCII clips, a TTE intro and stills, cut on a 182 BPM pulse. [Watch](https://www.youtube.com/watch?v=IiBxVyazz2c) · [`projects/faith-in-a-box`](projects/faith-in-a-box) |
| [![Demo2](docs/posters/demo2.jpg)](projects/demo2) | **Demo2** — the cue-board variant: sentences alternating with animated Manim diagrams. Unlisted; the project lives in this repo. [`projects/demo2`](projects/demo2) |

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
   pieces are rendered (each with its own cache), every piece is fitted to the
   cumulative beat grid, the pieces are concatenated, and the music bed is
   looped/spliced and muxed with a tail fade matched to the closing card.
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

Manim's pieces go to `media/videos/<scene>/1080p30/`; the assembled master
goes to `media/videos/<project>/`. The silent master is `<Name>.mp4`; the final
video is `<Name>-music.mp4`.

The repo ships the exact environment used for the examples in `.mamba/`, which
is not committed. If you have it, run everything with its interpreter:

```bash
PY=./.mamba/envs/.menv/bin/python
$PY -m typein check projects/legal-semantics
```

Shell wrappers exist for the three examples: `./render_legal.sh`,
`./render_faith.sh`, `./render_demo2.sh`.

## Repository layout

```
typein/            the engine (see below)
projects/          one directory per video: project.toml + script + scene
  legal-semantics/    plain type-in
  faith-in-a-box/     type-in pieces + ASCII clips + stills
  demo2/              cue-board diagrams
  cue-demo/           short diagram demo
examples/hello/    the scaffolded two-line project
tools/             measure_tempo, ascii_clip, youtube_description, burn_clip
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
| `typein.diagrams` | the built-in diagram cues |
| `typein.assembly` | render pieces, fit them to the grid, concat |
| `typein.audio` | loop / splice the bed and mux |
| `typein.cli` | `python -m typein ...` |

## Documentation

- [Getting started](docs/getting-started.md)
- [Writing a script](docs/writing-a-script.md)
- [Timing and audio](docs/timing-and-audio.md)
- [Segments](docs/segments.md)
- [Internals](docs/internals.md)

## Licence

MIT for the engine and the projects. Bundled fonts and libraries keep their own
licences — see [CREDITS.md](CREDITS.md). The music is not distributed with the
repo; the example projects expect the tracks named in their `project.toml`.
