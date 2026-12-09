# Getting started

## What you need

- **Python 3.11+** (the project files are read with `tomllib`)
- **Manim Community 0.22.1** — see below for its system dependencies
- **ffmpeg / ffprobe** on `PATH` (assembly, stills, audio, frame probes)
- **ffmpeg** with `libx264` and `aac` (the default builds have both)

Fonts and the pure-Python vendored libraries are in the repo, so there is
nothing else to install. `requirements.txt` pins Manim and its Python deps.

Manim needs Pango and Cairo at build time. On Debian/Ubuntu:

```bash
sudo apt install libcairo2-dev libpango1.0-dev ffmpeg
```

If you already have the repo's bundled environment, you do not need to install
anything:

```bash
PY=./.mamba/envs/.menv/bin/python
MANIM=./.mamba/envs/.menv/bin/manim
$PY -m typein check projects/legal-semantics
```

The CLI finds Manim in this order: `$MANIM`, then `PATH`, then the `manim`
next to the Python interpreter that runs `typein`. Running the CLI with the
bundled interpreter is enough.

## Your first video

```bash
python -m typein new projects/my-essay --title "My Essay"
```

That writes:

```
projects/my-essay/
    project.toml
    script.txt
    my_essay.py      # the Manim scene, three lines of engine wiring
```

Edit `script.txt` — one screen per line, blank lines ignored:

```
This is the first screen.
This is the second screen.
And this is the third.
```

Edit `project.toml` to set the track, tempo and highlight phrase. Then:

```bash
python -m typein check projects/my-essay
```

The check is cheap and tells you the things that are expensive to discover
after a render:

```
my-essay: My Essay
  script      .../projects/my-essay/script.txt
  screens     3  (rows max 1, scaled 0, max width 7.41)
  highlighted 0 screen(s) contain 'legal semantics'
  master      not rendered yet
```

`scaled 0` is the important number: if a screen is scaled, some single token
was too long to wrap into the 26-character wall and the whole screen shrank.
Shorten the text.

Render:

```bash
python -m typein render projects/my-essay
```

The first run renders every screen (seconds to minutes depending on length),
then fits the finished piece to the beat grid, concatenates the segments and
muxes the music. Subsequent runs reuse Manim's per-animation cache; editing one
screen only re-renders that screen's animation.

Outputs:

```
media/videos/my_essay/Essay.mp4         # silent master
media/videos/my_essay/Essay-music.mp4   # final
media/videos/my_essay/1080p30/          # Manim's per-animation pieces
```

The master lives outside the scene directory on purpose: assembly must never
write over an input piece. If `[assembly] master` points at a path in
`[render] scene_dir`, `typein render` refuses to run.

## Previewing

Any Manim scene accepts `LIMIT`/`OFFSET` environment variables for a quick
slice. This does not touch the master if you also pass `-o`:

```bash
LIMIT=5 ./.mamba/envs/.menv/bin/manim projects/my-essay/my_essay.py Essay \
    -o /tmp/preview.mp4
```

For a full pipeline check that skips Manim (pieces already rendered, or you
only changed the assembly/audio):

```bash
python -m typein render projects/my-essay --concat --no-audio
```

## The commands

| command | what it does |
|---|---|
| `python -m typein new <dir>` | scaffold `project.toml`, `script.txt`, scene module |
| `python -m typein check <project>` | validate script, wrapping, highlight count, cues |
| `python -m typein render <project>` | render missing pieces, fit, concat, mux |
| `python -m typein render <project> --concat` | skip the Manim step |
| `python -m typein render <project> --force` | re-render scenes even if fresh |
| `python -m typein render <project> --no-audio` | stop at the silent master |
| `python -m typein audio <project>` | re-mux the bed only |
| `python -m typein chapters <project>` | write YouTube timestamps |

All commands accept `--root <repo>` if you are not running from the repository
root; paths in `[audio]` and `[assembly]` are resolved against it.

## Caches and what invalidates them

- Manim caches every animation in `media/videos/<scene>/1080p30/partial_movie_files/`.
  `config.max_files_cached = 4000` keeps them all.
- Type-in pieces are separate scenes with their own stamp files
  (`.FaithA.stamp` and so on). The stamp holds a hash of the piece's text and
  of the pacing values, so editing one block of the script rebuilds that piece
  only. Re-running `render` without `--force` keeps a piece whose output is
  newer than its scene file.
- A scene-file edit invalidates the pieces through the mtime check. Engine
  edits that change how text is drawn (font size, colours) are not part of the
  stamp — pass `--force` after changing `typein/style.py` or
  `typein/text.py`.
- `media/` is gitignored and can always be deleted; only render time is lost.
