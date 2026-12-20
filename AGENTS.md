# AGENTS.md — typein

`typein` is a general engine for type-in video essays: a script where each line
is one screen, typed at a fixed CPS in a pixel font, with cuts snapped to the
beat grid of a music track and generated segments (ASCII clips, Manim diagrams,
stills) between the text. A video is a project directory in `projects/`.

Read [`README.md`](README.md) first, then:

- [`docs/getting-started.md`](docs/getting-started.md) — environment, commands
- [`docs/writing-a-script.md`](docs/writing-a-script.md) — script format, cues
- [`docs/timing-and-audio.md`](docs/timing-and-audio.md) — the grid, fitting
- [`docs/segments.md`](docs/segments.md) — text, stills, ASCII, diagrams
- [`docs/internals.md`](docs/internals.md) — engine internals and pitfalls

## Commands

```bash
PY=./.mamba/envs/.menv/bin/python   # bundled env (not committed)
$PY -m typein check  projects/my-essay
$PY -m typein render projects/my-essay
$PY -m typein render projects/my-essay --concat
$PY -m typein chapters projects/my-essay
```

Per-project wrappers may exist as `render_<name>.sh`. Use `--force` after
changing `typein/style.py` or `typein/text.py`; pass `--concat` to skip Manim and
redo only fitting/audio.

## Layout

```
typein/          engine: config, style, text, pacing, scene, board,
                 assembly, audio, cli, ascii_stage, pixel_text
projects/        local-only video projects (gitignored)
tools/           measure_tempo, ascii_clip, ascii_clip_web (optional), youtube_description;
                 web/ holds the optional textmode.js clip path (not imported by render)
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
5. Do not delete `partial_movie_files/`; a cold full render is hours.
6. Re-run `typein chapters` after any render that changes timing.
7. `typein check` is the gate: `scaled 0`, rows ≤ 4, `0 missing` cues.
8. Keep the repository project-agnostic: never commit `projects/`, `render_*.sh`,
   `docs/posters/`, or project-specific sketches. They are gitignored and stay
   local.
