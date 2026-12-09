# AGENTS.md — typein

`typein` is a general engine for type-in video essays: a script where each line
is one screen, typed at a fixed CPS in a pixel font, with cuts snapped to the
beat grid of a music track and generated segments (ASCII clips, Manim diagrams,
stills) between the text. Four projects in `projects/` are the examples.

Read [`README.md`](README.md) first, then:

- [`docs/getting-started.md`](docs/getting-started.md) — environment, commands
- [`docs/writing-a-script.md`](docs/writing-a-script.md) — script format, cues
- [`docs/timing-and-audio.md`](docs/timing-and-audio.md) — the grid, fitting
- [`docs/segments.md`](docs/segments.md) — text, stills, ASCII, diagrams
- [`docs/internals.md`](docs/internals.md) — engine internals and pitfalls

## Commands

```bash
PY=./.mamba/envs/.menv/bin/python   # bundled env (not committed)
$PY -m typein check  projects/legal-semantics
$PY -m typein render projects/legal-semantics
$PY -m typein render projects/faith-in-a-box --concat
$PY -m typein chapters projects/legal-semantics
```

Shell wrappers: `./render_legal.sh`, `./render_faith.sh`, `./render_demo2.sh`,
`./render_demo.sh`. Use `--force` after changing `typein/style.py` or
`typein/text.py`; pass `--concat` to skip Manim and redo only fitting/audio.

## Layout

```
typein/          engine: config, style, text, pacing, scene, board, diagrams,
                 assembly, audio, cli, ascii_stage, pixel_text, clips/
projects/        one directory per video (project.toml + script + scene)
tools/           measure_tempo, ascii_clip, youtube_description, burn_clip
fonts/ vendor/   bundled assets (vendored libs are MIT; see CREDITS.md)
media/           gitignored: renders, audio, images, partial caches
```

## Hard rules

1. Never pass `-ql/-qm/-qh` to Manim; the frame is set in `typein/style.py`.
2. The highlight phrase is an atomic wrap token. Do not change the tokeniser
   without checking every project's `check` output.
3. Generated clips must be a whole number of beats at their grid.
4. `media/` is not committed. The music is not committed either — each
   `project.toml` names the track it expects.
5. Do not delete `partial_movie_files/`; a cold Demo2 render is hours.
6. Re-run `typein chapters` after any render that changes timing.
7. `typein check` is the gate: `scaled 0`, rows ≤ 4, `0 missing` cues.
