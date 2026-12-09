# Internals

This is the maintainer's reference for how the engine is put together. It
assumes you have read [timing and audio](timing-and-audio.md).

## Import order

`typein.style` configures Manim at import time (1920×1080 at 30 fps, 14.222×8.0
world units, Press Start 2P registered from `fonts/`) and re-exports Manim's
public API. Project scene modules must import it before building any mobject:

```python
import typein.style
from typein.config import load
from typein.scene import TypeInScene
```

`typein.board` imports `typein.style`; `typein.scene` imports both. The
non-Manim modules (`config`, `pacing`, `assembly`, `audio`, `cli`, `text` minus
mobjects) do not touch Manim, so `typein check` only pays the Manim import cost
when it has to build screens.

`sys.path` scaffolding lives at the top of each project scene module: it adds
the repo root and `vendor/`, because Manim puts the *scene file's directory*
first on `sys.path`, not the repo root. That is why every scene module starts
with the same eight lines.

## TypeInScene

Class attributes, all normally set from `project.toml`:

| attribute | meaning |
|---|---|
| `LINES` | the screens, already normalised |
| `PHRASE` | highlight phrase |
| `HILITE` / `THOUGHT` | colours; `None` falls back to `style` |
| `BPM` / `MIN_HOLD` | the cut grid and the hold |
| `SNAP_FRAMES` | round typing/hold/fade to whole frames |
| `LAST_TARGET` | hold the final screen to this pulse count |
| `END_WITH_CURSOR_FADE` | `True` for a standalone video, `False` for a piece |

`construct()` builds every screen up front (`text.build_screens`), then for
each screen:

1. add the group at opacity 0 and set the shared cursor scale;
2. for each row, drive a `ValueTracker` from 0 to the row's character count and
   reveal glyphs in a `reveal` updater; the `run_time` is `len(row)/CPS`;
3. compute the cut target (`pacing.next_cut`, or `LAST_TARGET × beat` on the
   last screen), wait out the remainder, turn the cursor off, fade the group;
4. remove the group.

The cursor is a rectangle the width of a character cell and the height of a
glyph, positioned after the last revealed glyph and blinking every 0.5 s. Its
updater needs `dt` — Manim freezes updaters without it during `Scene.wait`.

`LIMIT` and `OFFSET` environment variables slice `LINES` for previews. They are
handled inside `construct()` so they work through any project.

## CueScene

`CueScene` is the type-in loop plus a segment list:

1. `text.load_script`-style parsing (`board.load_cue_items`) yields
   `{"type": "text"}` and `{"type": "cue", "beats": n}` items.
2. Text items go through `play_text`: one screen, then hold to the next whole
   beat (`state["beat"]` is the running beat counter, so screens cannot drift).
3. Cue items go through `play_cue`: look up the implementation, call it with
   `(scene, state)`, then hold until `max(state.beat + beats, ceil((now +
   CUE_HOLD + CUE_FADE) / beat))`. The cue implementation is responsible for
   setting `state["active_group"]` and, optionally, `state["remove_list"]`.
4. A cue followed immediately by another cue is kept (`keep=True`); otherwise
   the board fades out for the next sentence.

Cue implementations use `CUE_SLOW = 3.0` on every animation, so the prose
("fade the card in") maps to a calm, readable pace. `Board.fade_in()` fades the
stroke, title and items but never the border fill, which otherwise flashes as a
white card.

## Text and glyph indexing

Manim drops space glyphs: `len(Text("a b")) == 2`. Character indices in the
script are therefore **not** glyph indices. `text.build_screen` maps a character
span to a glyph span by subtracting the number of spaces before it:

```python
t[a - r[:a].count(" ") : b - r[:b].count(" ")].set_color(hilite)
```

The phrase must also be a single wrap token, or a row break can split it and
the highlight silently disappears. `text.tokens` merges the phrase words,
including a trailing punctuation mark on the last word, before the DP wrap.

## Assembly

`typein.assembly.build` is the pipeline:

1. `render_scenes` — for projects with `[render] scenes`, check each piece's
   stamp (hash of its text + pacing values) and mtime against the scene file;
   render missing pieces with `manim <scene.py> <Class>` from the repo root.
2. `expand` — resolve `pieces` into `Piece` objects; `stills` expands to one
   clip per image.
3. `fit_plan` — walk the pieces, count pulses (`round(frames / (fps×beat))`,
   or `pulses` per still), and compute the cumulative `want` for each.
4. `render_stills` — generate the zoom clips at exactly `want` frames.
5. `fit_pieces` — trim with `trim=end_frame=…` or pad with
   `tpad=stop_mode=clone`, both at CRF 18; write a concat list; concat with
   `-c copy`, falling back to one re-encode if the streams do not match.
6. `audio.mux` — call `build_audio.sh` with the project's values.

The master is written to `[assembly] master`; pieces are written to
`[render] scene_dir`, stills to `[assembly.stills] out`.

## Project reference numbers

**legal-semantics** — 118 screens, 95 BPM, `min_hold 0.90`, 148-beat loop,
3 s tail fade. One Manim scene, no fitting needed beyond the grid snap.

**faith-in-a-box** — 128 text screens in five pieces, 182 BPM (0.32967 s),
`min_hold 1.071`, 616-pulse loop crossfaded by 0.65934 s (two pulses), 5 s tail
fade. Pieces: intro (40), FaithA (63), coffee (5), FaithB (177), salesman (48),
FaithC (123), salesman_rag (52), FaithD (506), seven stills (105 together),
FaithE (74), fire (tail). Fitted total 12120 frames / 6:44.

**demo2** — 183 script lines (171 screens + cues), 95 BPM, 148-beat loop,
`fade 1.0`. The only project using diagram cues; `CUE_SLOW 3.0`.

The frame counts above describe the pieces currently in `media/`. A fresh render
can land a piece a pulse either side of these numbers: Manim quantises every
animation to frames and `min_hold` only guarantees the cut is on a beat. The
invariant is the grid, not the exact total. The existing masters were rendered
with the pieces that are on disk, so re-assembling reproduces their lengths.

## Pitfalls that have actually bitten

1. **Do not pass `-ql`/`-qm`/`-qh`.** Resolution and frame are set in
   `typein/style.py`; a quality flag overrides the 16:9 frame.
2. **Do not analyse frames by loading them all into one array.** Stream from
   `ffmpeg -f rawvideo` and reduce in chunks; 1080p×9k frames is gigabytes.
3. **Do not crossfade loop copies** unless the overlap is a whole number of
   beats and the cancellation has been measured. Prefer a silence-to-silence
   seam.
4. **Fractional loop lengths drift.** Trim the loop to `int(beats)`.
5. **A clip that is not pulse-sized makes every later join late.** Fix the
   clip, not the assembly.
6. **A 1-beat crossfade is not phase-preserving for bars.** Whole bars or
   nothing; the faith project uses two pulses deliberately.
7. **The description timestamps come from the video.** Regenerate them after
   every render; `typein chapters` does this from measured frame darkness.
8. **`media/` is gitignored.** Deleting it costs render time only.
9. **Do not delete `partial_movie_files/`.** A cold 1080p Demo2 render is hours;
   the cache is the only reason text edits are cheap.
10. **`typein check` is the cheap gate.** `scaled` must be 0 and rows ≤ 4 before
    a render is worth starting.
