# video workflows

Beat-synced, black-and-white, pixel-type videos. Everything is built with
Manim, ffmpeg and a vendored terminal-effects stack; nothing is edited by hand.

**`AGENTS.md` is the documentation.** This file only points at it — it used to be
a second copy, and the two drifted (the README still claimed 5:55 and "Demo2 is
current" long after both were wrong).

## Which workflow is current

**The faith type-in.** A typed essay cut to a 182 BPM grid, with ASCII clips,
seven images and a TerminalTextEffects intro spliced between the type-in pieces.

```bash
./render_faith.sh             # render missing pieces, concat, mux music
./render_faith.sh --concat    # skip Manim (pieces already rendered)
```

Output:

```
media/videos/faith/FaithInABox.mp4         # silent master (6:44)
media/videos/faith/FaithInABox-music.mp4   # final with music
```

## The others

| workflow | for | docs |
|---|---|---|
| faith type-in | typed essays with clips and images | `AGENTS.md` → *Current workflow* |
| Demo2 | cue-board essays with animated diagrams | `AGENTS.md` → *Demo2 cue-board cut* |
| legacy type-in | one-line-per-screen type-in with a different bed | `AGENTS.md` → *Legacy type-in workflow* |
| ASCII clips | the intro / salesman / coffee / fire inserts | `AGENTS.md` → *ASCII clips* |

## Ground rules

- Use the bundled interpreter: `./.mamba/envs/.menv/bin/python` (system Python has
  no manim and cannot build pycairo).
- Never pass `-ql` / `-qm` / `-qh`; the frame is set inside the scene modules.
- Do not delete `partial_movie_files/` or `media/videos/faith_pieces/fit/` — the
  renderers cache into them.
- `media/` is gitignored; the videos are not committed.
