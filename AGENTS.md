# AGENTS.md — video workflows

Four workflows live in this repo. **The faith type-in is the current one.** Use it for any video that is a typed essay with ASCII clips and images, cut to the beat. **Demo2** is the cue-board essay with animated diagrams. The older single-line type-in is at the bottom under **Legacy type-in workflow**; the ASCII clips it uses are documented last.

---

# Current workflow — faith type-in (piece by piece)

The video is assembled from eleven pieces, each of which ends on a whole pulse
of the 182 BPM grid. The type-in pieces are separate Manim scenes so a text edit
rebuilds only the piece it lands in.

## Output

```
media/videos/faith/FaithInABox.mp4         # silent master (6:44)
media/videos/faith/FaithInABox-music.mp4   # final with music
```

## Run

```bash
./render_faith.sh             # render missing pieces, concat, mux music
./render_faith.sh --concat    # skip Manim (pieces already rendered)
```

- `render_faith.sh` keeps a type-in piece when its mp4 is newer than
  `faith_scene.py` **and** its segment is unchanged. Each scene gets a stamp
  (`.FaithX.stamp`) holding a hash of its own text block plus `BPM`,
  `MIN_HOLD`, `CPS` and `FADE_OUT`, so editing one block of `script_faith.txt`
  rebuilds only that piece — not all five. Do not delete
  `partial_movie_files/Faith*`: inside a piece, Manim reuses every unchanged
  screen.
- Images are 148/149-frame `zoompan` clips rendered every run into
  `media/videos/faith_pieces/` (nine seconds of work, so no staleness check).
- Concat is `ffmpeg -f concat -c copy`; it falls back to one re-encode if the
  streams do not match. Music is muxed by `build_audio.sh`.
- **The frame budget is fitted before the concat.** Manim advances its clock one
  animation frame at a time, so each piece lands within half a frame of its
  pulse count; those halves pass into the next piece's start and, unfixed, put
  the last cuts ~6 frames (0.2 s, 0.6 pulse) late. `render_faith.sh` reads each
  piece's frame count, converts it to pulses, and trims or pads each piece to
  `round(cumulative pulses × 30 × 60/182)` frames, so every join starts where
  the grid says it should. The fitted copies go to `$PIECES/fit/NN.mp4`. The
  closing fire is left alone.

## Pieces, in order

| # | piece | frames | beats | time |
|---|---|---|---|---|
| 1 | intro_noise | 396 | 40 | 13.20 s |
| 2 | FaithA | 623 | 63 | 20.77 s |
| 3 | coffee | 49 | 5 | 1.63 s |
| 4 | FaithB | 1751 | 177 | 58.37 s |
| 5 | salesman | 474 | 48 | 15.80 s |
| 6 | FaithC | 1217 | 123 | 40.57 s |
| 7 | salesman_rag | 515 | 52 | 17.17 s |
| 8 | FaithD | 5005 | 506 | 166.83 s |
| 9 | image1–7 | 1037 | 105 | 34.57 s |
| 10 | FaithE | 732 | 74 | 24.40 s |
| 11 | faith_fire_text | 321 | *—* | 10.70 s |
| | **total** | **12120** | | **6:44** |

Everything is cut on the one 182 BPM grid; there is no tempo switch and no
mid-video burn or hold. The closing fire is the tail and is reused at its own
length — it is 10.70 s because its last 5 s carry a fade to black, matched by the
audio fade (`FADE=5.0`), so picture and sound reach black and silence together.

`render_faith.sh` still carries a `path|tempo` per piece so a future bed could
cut a section on a different grid.

The type-in pulse counts are *not* fixed numbers — they fall out of the
frame-snapped schedule, so a text edit can move them by a pulse. That is fine
(everything is still whole pulses); the total just changes with it. The frame
counts above are the fitted lengths that end up in the master, not the raw
Manim output.

## Script and styling

`script_faith.txt`: one screen per line; `{{insert …}}` lines are cut points.
The splitter asserts exactly six cues, in order: `insert intro_noise`,
`insert coffee ascii animation`, `insert salesman`, `insert salesman_rag`,
`insert images`, `insert faith fire text`. The two edge text blocks must be
empty. Update `EXPECTED_CUES` in `faith_scene.py` if they change.

- `BPM = 182.0` and `MIN_HOLD = 1.071` in `faith_scene.py`. The grid is the
  track's *pulse*, not its 91 BPM beat, so cuts land on real onsets; the pace
  is set by `MIN_HOLD` (mean 1.37 s per screen), not by the grid. Dropping
  `MIN_HOLD` back to 0.90 shortens the video by 26 s rather than slowing it.
- Press Start 2P 34 px, 30 cps, beat-snapped fades. The cursor is a block the
  width of a character cell and the height of a glyph, blinking every 0.5 s.
- Yellow for every **unquoted** `legal semantics`; quoted mentions stay white.
- Grey `#888888` for lines starting with `[` (the overthinking asides).
- `*asterisks*` are stripped by the normaliser; no italics.
- Wrapping keeps `legal semantics` atomic **including a trailing period** —
  `faith_scene.py` has its own tokeniser because the legacy one misses
  `semantics.` and drops the highlight when the phrase crosses a row.
- A single token longer than `max_chars` (26) cannot wrap and auto-scales the
  whole screen. `wall / screen / projector / agent / thing,` is spaced for that
  reason; if `scaled` is not 0, shorten the text rather than accept the shrink.
- The intro is the only TTE-driven piece. `intro_scene.py` runs `Rings` on the
  title as a character grid drawn in **Press Start 2P 91 px** (advance = one
  em), so the letters themselves orbit: static (40 frames) -> rings (290) ->
  hold (66). The title lands on frame 330 = **11.0 s** and holds to the cut at
  **13.2 s**; the rings run at the effect's own speed up to it (60 fps source,
  every other frame). Tinted by
  radius while moving, white at rest. TTE's anchoring leaves the title one cell
  off-centre, so `_offset()` shifts every frame to centre it.

## Files

| path | role |
|---|---|
| `script_faith.txt` | script + insert cues |
| `faith_scene.py` | `FaithA`…`FaithE`, styling, cue split |
| `render_faith.sh` | render pieces, concat, music |
| `build_audio.sh` | loop (optionally crossfaded via `OVERLAP`) or A/B splice + mux: `BPM` / `BEATS` / `TRACK` / `FADE` / `PADMS` / `PASSES` / `SPLIT` / `TRACK_B` / `PADMS_B` |
| `vendor/terminaltexteffects` | MIT, pinned 0.15.0; drives the intro rings |
| `tools/burn_clip.py` | TTE Burn clip builder — currently unused (no mid-video burn) |

## Music

RetroFuture-Clean, 91 BPM beat with a 182 BPM pulse. The video is cut on the
pulse, so `BEATS=616` (154 bars, 203.08 s) is the loop and `PADMS=69` delays the
track by 69 ms so its measured pulse grid sits on the cut grid.

`OVERLAP=0.65934` crossfades the loop into its own next pass (2 beats) instead of
butt-splicing, so the track's fade-out overlaps its intro and the quiet at 3:23
drops to ~0.5 s. The overlap **must be a whole number of beats**: the pad aligns
the track's onset phase, not its t=0, so `D = n·beat` keeps the second pass's
onsets on the cuts. Two beats (not five) is deliberate — a longer overlap pulls
the second pass earlier, so its own fade-out lands on the video's last seconds
and the end fades stop matching. At 2 beats the measured audio decay
(−17, −19, −22, −25, −32 dB over the last 5 s) tracks the video's linear fade.

`FADE=5.0` starts the audio fade at 6:39, exactly when the fire card's own fade
starts, so both reach silence and blackness at 6:44.

No stretch: the track is used at its native tempo. `tools/measure_tempo.py`
reports 91.00 BPM because it locks to the beat, not the pulse — halve the
reported beat to get the pulse, or read the 0.3297 s grid directly.

---

# Demo2 cue-board cut

> Older workflow, kept for videos that need animated diagrams.



## Output

```
media/videos/demo2_scene/1080p30/Demo2.mp4         # silent master
media/videos/demo2_scene/1080p30/Demo2-music.mp4   # final with music
```

1920×1080, 30 fps, H.264 + AAC. Current runtime is about 9:25.

## Source files

| path | role |
|---|---|
| `script_demo2.txt` | sentences + `{{ … }}` diagram cues |
| `demo2_scene.py` | Demo2 scene, all cue implementations, cue pacing/state |
| `demo_scene.py` | shared primitives: `Board`, sentence screens, cursor, opacity captures/fades, `Signal`, web graph, constants |
| `render_demo2.sh` | render + mux helper |
| `build_audio.sh` | loops the music bed and muxes it; `FADE=…` controls the tail |

## Script format

- One sentence screen per line. Leading `- ` bullets are stripped.
- `{{ … }}` lines are **cues**, not spoken screens. They sit between the two sentences they animate between.
- Cues are matched by normalised prose to a `@cue(...)` implementation in `demo2_scene.py`. A missing cue raises, and the count must match.
- Optional `{{3: …}}` sets a minimum of 3 beats; default minimum is 2.
- Text normalisation folds smart quotes/dashes/ellipses to ASCII, removes `*`, collapses spaces, and skips blank lines.
- Do not reorder or reword a cue without updating its `@cue` key.

## Fixed diagram aesthetic

- Black background, 1920×1080 16:9, Press Start 2P. Narration is 34 px at 30 cps with the block cursor.
- Diagram boxes are **6.0 world units wide**, padding `0.28`, title gap `0.25`, item gap `0.16`. Compact split boxes use width `6.2`, padding `0.40`.
- **Titles are 16 px everywhere.** Expanded, compact, stacked, title-only and final boxes all use the same title size. **Content is 14 px everywhere** and is always smaller than the title.
- The title sits in a closed header band: a horizontal divider runs **border-to-border** under the title. It must not look like an inset underline.
- Titles are centred, white, except any occurrence of `legal semantics`, which is yellow. Content is white and centred.
- Board border: white, stroke 3. Header divider: white, stroke 2.
- Box widths/padding are chosen so the longest title (`Legal Productivity Tools`, `Random Meaningful Objects`) fits at 16 px **without `Board` auto-scaling it**. If width or padding changes, check `title.width <= width - 2*pad`.
- `min_height` exists only to reserve diagram space. Random Meaningful Objects uses `min_height=3.10` and five cyan dots in one row; title-only boxes are roughly 1.0 high.

### Colour rules

- White is the default for borders, titles, content and filter lines.
- Yellow is reserved for the keyword `legal semantics`, including in board titles.
- Cyan, pink, green and purple appear **only when a cue explicitly requests them**.
- Line labels follow the line: `The Sources` / `Legal Sources` are green, `The Officials` is purple.
- The final two-box filter is labelled `A Complex Sociological Filter`, with the subtitle `(aka The Layer of Official Interpretations)`.

## Cue timing and state

- `CUE_SLOW = 3.0`: every diagram animation run time is multiplied by 3.
- `CUE_HOLD = 2.0`: the finished diagram holds at least 2 s after the last animation.
- `CUE_FADE = FADE_OUT * CUE_SLOW ≈ 0.42`.
- Cues end on a whole beat; the segment length is `max(requested beats, ceil((now + hold + fade) / BEAT))`.
- Boards fade out for intervening sentence screens and are restored for the next cue with `capture_opacities()` / `fade_in_captured()`. Prefer restoring existing objects over rebuilding when visual continuity matters.
- `Board.fade_in()` / `fade_in_boards()` fade the border stroke and title/content without ever setting the border fill to 1.
- The cursor updater must accept `dt`; Manim freezes non-time-based updaters during `Scene.wait`.

## Diagram sequence

1. **Full box** — Legal Productivity Tools, title 16, content 14, items stagger in.
2. **Add item** — the box returns and grows to add Legal AI.
3. **Split** — Legal Productivity Tools shrinks to a compact left title bar; Legal Semantics opens on the right.
4. **Stack** — Legal Productivity Tools and Legal Semantics stack on the left; Random Meaningful Objects opens on the right with its items.
5. **First filter** — vertical dashed line at `x=0`, `The Sources` above it. Five cyan dots in one row inside the Random box, three pink dots in Legal Semantics, two blocked paths, three passing paths, arriving pink dots turn yellow.
6. **Two lines** — the Sources line and label turn green; a parallel purple line appears at `x=+0.22` (green at `x=-0.22`), centred in the gap.
7. **Axes and net** — the three boxes drop to 30%. Green rotates into the horizontal x-axis, purple becomes the vertical y-axis through the origin. The neural net is built at full size, collapsed to the origin, then expands outward while the axes remain. Green/purple signals walk the edges.
8. **Reverse** — the net contracts into the origin; the axes fold back into vertical dashed lines; the three boxes and their contents brighten from 30% to full. `The Sources` returns above green, `The Officials` below purple (purple text).
9. **Automation** — an Automation box with Search / Summarisation / Formatting / Drafting etc. opens above the Random box, linked from Legal Productivity Tools.
10. **Title-only relayout** — Legal Semantics top-left; Automation top-right; Random Meaningful Objects and Legal Productivity Tools stacked on the right. All contents disappear; titles keep 16 px. Green/purple label lines remain in the middle.
11. **Second filter** — Legal Semantics vs Automation, labelled `Legal Sources`; five cyan / three pink, two blocked, three passing, yellow arrivals.
12. **Final two boxes** — Legal Semantics left, Automated Outputs right, vertical dashed line between; 19 scattered cyan dots, 8 pink; passing paths turn pink dots yellow. Label and subtitle below the line.

## Render and cache

```bash
./render_demo2.sh
```

- Caching is **on**; do not pass `--disable_caching`.
- `demo2_scene.py` sets `config.max_files_cached = 4000` so the 833 segments stay cached.
- A cold full 1080p render is slow (hours). Once warm, text-only edits should only rebuild changed screens and affected cues. Do not delete `partial_movie_files/Demo2`.
- Render in the background with a log so progress is visible:

```bash
./render_demo2.sh > /tmp/opencode/demo2_final.log 2>&1
tail -f /tmp/opencode/demo2_final.log
```

## Verification

```bash
# cue/text sanity
./.mamba/envs/.menv/bin/python - <<'EOF'
import sys; sys.path.insert(0, ".")
import demo2_scene as D2
from demo_scene import CUE_IMPLS, cue_key
items = D2.load_items(D2.SCRIPT2)
print("text", sum(i["type"] == "text" for i in items),
      "cues", sum(i["type"] == "cue" for i in items),
      "missing", sum(1 for i in items if i["type"] == "cue" and cue_key(i["cue"]) not in CUE_IMPLS))
EOF
```

- Expect `missing 0`, `scaled 0` and no sentence over 4 rows.
- Check final frame: header dividers edge-to-edge, one title size, content smaller, final filter label + subtitle.
- Check music start correlation ~1.0 and a silent tail.
- Check both MP4s have the same duration.

## Music

- Same beat-snapped bed as the legacy workflow: `build_audio.sh` loops the track; `BEAT = 60 / BPM`.
- Demo2 uses `FADE=1.0` in `render_demo2.sh` so the short end fade does not start before the final diagram.
- Loop length must remain a whole number of beats.

---

# Legacy type-in workflow

Read this before touching anything. It describes the older task: **given (text, audio,
keyword), produce a beat-synced type-in video identical in style to the current
one.** Do not redesign the look.

Only these change per video:

- the **text** → `script.txt`
- the **audio** → a file in `media/audios/`
- the **keyword** that renders yellow → `PHRASE` in `legal_semantics.py`

Everything else (1920×1080, Press Start 2P, 30 cps typing, wrapping, cursor,
beat-snapped cuts, music looping, 3 s fade-out) is fixed.

---

## 0. Environment

Use the bundled interpreter. Never `python3` (system Python 3.14 cannot import
manim; `pycairo` has no wheel and cannot build without `pkg-config` +
`libcairo2-dev`, and there is no sudo).

```bash
./.mamba/envs/.menv/bin/manim --version     # Manim Community v0.22.1
./.mamba/envs/.menv/bin/python -c "import manim; print('ok')"
```

**Do not pass `-ql` / `-qm` / `-qh`.** Resolution and frame are set inside
`legal_semantics.py`; those flags override them and break the 16:9 frame.

---

## 1. Write the text

`script.txt`, one screen per line.

- Leading `- ` bullets are stripped automatically; trailing spaces are collapsed.
- Smart quotes, em/en dashes and ellipses are folded to ASCII.
- `*asterisks*` are removed (they would otherwise render literally).
- A blank line is skipped.
- Keep lines short-ish: the wrapper turns a long line into 1–4 rows, and 4 is
  the practical maximum before a screen looks like a wall of text.

---

## 2. Measure the audio

```bash
./.mamba/envs/.menv/bin/python tools/measure_tempo.py "media/audios/TRACK.mp3"
```

It prints, among other things:

```
bpm             95.00
beat grid       t = -0.032 + k*beat
whole beats     148  = 37.00 bars
seam edges      first 0.0000  last 0.0000
```

Copy `BPM` into **both** files and `BEATS` into `build_audio.sh`:

```python
# legal_semantics.py
BPM = 95.00
```
```bash
# build_audio.sh
BPM=95.00
BEATS=148
```

`BEATS` must be the number of **whole beats that fit in the file** (the tool
prints it). That makes the loop an exact multiple of the beat, so the grid stays
continuous across repeats and the music can restart from 0:00 without drifting.

If the tool warns that the seam is not ~zero, a whole-file loop will click. Then
either pick a track that starts/ends quietly, or splice at a downbeat — do not
crossfade (see Pitfalls).

---

## 3. Set the keyword

```python
PHRASE = "legal semantics"   # matched case-insensitively
HILITE = YELLOW
```

Rules already implemented:

- every **unquoted** occurrence is highlighted — so `But "legal semantics" is…`
  stays white while `But legal semantics is…` goes yellow;
- matching is case-insensitive (`Legal semantics` also matches);
- the phrase is an **atomic wrap token**, so a line break can never fall between
  its words. This only handles 1–2 word phrases; extend `_tokens()` for more.

---

## 4. Check before rendering (cheap, ~10 s)

```bash
./.mamba/envs/.menv/bin/python - <<'EOF'
import sys, re; sys.path.insert(0, ".")
import legal_semantics as L
lines = L.load_lines(); s = L.build_screens()
rows = [len(g) for _, g, _ in s]; w = [g.width for _, g, _ in s]
print("screens %d | rows max %d | maxw %.2f | scaled %d"
      % (len(s), max(rows), max(w), sum(1 for _, _, x in s if x < 1)))
for i, ln in enumerate(lines):
    if re.search(r"legal\s+semantics", ln, re.I):
        print("  %-4d %-6s %s" % (i+1, "YELLOW" if L.hilite_spans(ln) else "white", ln))
EOF
```

Expect: `scaled 0` (nothing had to shrink), `rows max` ≤ 4, `maxw` under
`MAX_W`, and exactly the number of yellow lines you intended. If a screen is
scaled, the text is too long — shorten it rather than shrinking the type.

Optional visual preview of the first few screens (~15 s):

```bash
LIMIT=5 ./render_legal.sh
```

---

## 5. Render and mux

```bash
./render_legal.sh      # ~5 min for ~120 screens
./build_audio.sh       # seconds
```

Outputs:

```
media/videos/legal_semantics/1080p30/LegalSemantics.mp4        # silent
media/videos/legal_semantics/1080p30/LegalSemantics-music.mp4  # final
```

Render progress is silent by default. `tail -c 200 <(tr '\r' '\n' < LOG)` or
count files in `.../partial_movie_files/LegalSemantics/` to see progress. **The
final `.mp4` is not written until the last animation finishes** — a missing
output file mid-render is normal, not a failure.

---

## 6. Verify (do not skip)

```bash
# duration, plus "yellow screens" should equal your keyword count
ffmpeg -loglevel error -i media/videos/legal_semantics/1080p30/LegalSemantics-music.mp4 \
  -vf "scale=96:54" -f rawvideo -pix_fmt rgb24 - | ./.mamba/envs/.menv/bin/python -c "
import sys, numpy as np
fs=96*54*3; fps=30.0; buf=sys.stdin.buffer; hits=[]; i=0
while (b:=buf.read(fs*400)):
    a=np.frombuffer(b,dtype=np.uint8).reshape(-1,fs)
    r=a[:,0::3].astype(np.int16); g=a[:,1::3].astype(np.int16); bl=a[:,2::3].astype(np.int16)
    y=((r>170)&(g>150)&(bl<130)).sum(axis=1)
    hits+=[i+k for k,v in enumerate(y) if v>=6]; i+=len(y)
h=np.array(sorted(set(hits)))
print('frames',i,'| yellow screens',1+int((np.diff(h)>45).sum()) if len(h) else 0)
"
```

Also confirm the music starts at 0:00 and the fade is real:

```bash
./.mamba/envs/.menv/bin/python - <<'EOF'
import subprocess, numpy as np
def pcm(p):
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1",
        "-ar","22050","-f","s16le","-"],capture_output=True).stdout,
        dtype='<i2').astype(np.float32)/32768
mix=pcm("media/videos/legal_semantics/1080p30/LegalSemantics-music.mp4")
src=pcm("media/audios/TRACK.mp3")          # same track you used
SR=22050; w=int(4*SR)
print("start corr %.4f" % (np.correlate(mix[:w],src[:w],'valid')[0] /
      (np.linalg.norm(mix[:w])*np.linalg.norm(src[:w]))))
r=lambda a,b: float(np.sqrt((mix[int(a*SR):int(b*SR)]**2).mean()))
print("body %.4f -> tail %.4f" % (r(30,31), r(len(mix)/SR-0.4, len(mix)/SR)))
EOF
```

Pass criteria:

| check | expected |
|---|---|
| `start corr` | ≥ 0.98 (1.0000 if the mux is clean) |
| `body -> tail` | tail ≤ ~5 % of body |
| yellow screens | == number of unquoted keyword occurrences |
| duration | same for both `.mp4` files |

---

## 7. YouTube description

```bash
./.mamba/envs/.menv/bin/python tools/youtube_description.py
```

Writes `youtube_description.txt`. Two inputs:

- `chapters.txt` — `<script line number> <title>`, one per chapter. Line 1 is
  forced to 0:00.
- `description.txt` — the prose; the literal `{CHAPTERS}` is replaced by the
  timestamp block. Keep the music attribution here (Kevin MacLeod tracks are
  CC-BY and require it).

Timestamps are **measured from the rendered video**, never derived from the
script. The tool reads the same beat grid the scene used (`legal_semantics.BPM`),
samples frame darkness at every beat position, and solves a DP that picks exactly
`len(script.txt)` cuts subject to the minimum possible screen length. That is why
it needs the video to exist and is why it must be re-run after any re-render.

It prints the whole description plus a check line; it warns if there are fewer
than 3 chapters, if the first is not 0:00, or if any chapter is under 10 s.

Spot-check before publishing — sample ~1.5 s into a chapter's timestamp and read
the frame:

```bash
ffmpeg -y -loglevel error -ss 178.5 -i media/videos/legal_semantics/1080p30/LegalSemantics-music.mp4 -frames:v 1 /tmp/ch.png
```

2:57 is line 69 (`Don't get me wrong.`). Sampling +1.5 s into the screen is
deliberate: at the exact timestamp the line is mid-typing.

---

## How the timing works (so you can debug it)

Each screen:

1. type each row at `CPS` characters/second;
2. hold until the next beat, computed from `self.time`:
   `target = (floor((now + FADE_OUT + MIN_HOLD) / BEAT) + 1) * BEAT`;
3. fade out over `FADE_OUT`, ending exactly on `target`.

Because every screen ends on a `BEAT` multiple, all cuts land on whole beats and
errors do not accumulate. Measured on a finished render: **+5 ms (0.8 % of a
beat)**.

The music's own grid is independent. It sits at `t = grid0 + k*beat` where
`grid0` is printed by `measure_tempo.py`. For the current pairing `grid0 ≈
-0.03 s`, i.e. the cuts are **~32 ms** off the music — 5 % of a beat, inaudible.
If a new track reports a large `grid0` (say ±0.25 s), the cuts will visibly miss
the beat; the options are to shift the audio start (breaks "starts at 0:00") or
accept it.

---

## Pitfalls (all of these have actually bitten)

1. **Never `pip install manim` here.** No sudo, no `pkg-config`, no cairo headers.
2. **Never pass `-ql/-qh`.** It overrides the 16:9 frame and you get squashed
   output or the wrong resolution.
3. **Manim drops space glyphs.** `len(Text("a b")) == 2`. Character indices are
   *not* glyph indices; `build_screens()` subtracts the space count. If you
   colour by raw character index the highlight drifts off the phrase.
4. **The keyword must be atomic in the wrapper**, otherwise "legal" can land at
   the end of one row and "semantics" at the start of the next, and the
   highlight silently disappears (no error).
5. **Do not crossfade loop copies.** Blending two offset copies of the same music
   measured a **2.6× RMS cancellation** at the seam. Butt-splice into silence,
   or splice on a downbeat with ~5 ms declick ramps.
6. **A 1-beat crossfade is not phase-preserving for bars.** A whole-bar (4-beat)
   overlap is the smallest overlap that keeps bar phrasing. Prefer no overlap.
7. **Do not analyse frames by loading them all into one array.** 320×180×8.5k
   frames as `float64` is ~3.9 GB and OOM-killed this session twice. Stream from
   `ffmpeg ... -f rawvideo -` and reduce in ~400-frame chunks.
8. **Do not measure cut phase by thresholding mean brightness.** At low
   resolution short screens ("Y?") fall below the threshold and you detect 119
   cuts in a 102-screen video. To measure phase, render `OFFSET=n LIMIT=1` for a
   single screen and compare to the predicted `k*BEAT`.
9. `/tmp/opencode` gets wiped between commands — do not rely on it persisting.
10. `media/` is gitignored; the videos are not committed.
11. Rendering overwrites `LegalSemantics.mp4`. To test a slice without losing
    the master, `cp` it aside first, then restore.
12. `beats in file` is usually fractional. Trim to `int()` beats, otherwise the
    loop drifts by the fractional part on every repeat.
13. **YouTube ignores the chapter list entirely** if there are fewer than 3
    chapters, if the first is not `0:00`, or if any chapter is under 10 s. The
    tool warns — do not publish past a warning.
14. **Regenerate the description after every re-render.** The timestamps come
    from the video; they go stale the moment the text or `MIN_HOLD` changes.
15. The description tool imports `legal_semantics` to read `BPM`. If you change
    the tempo, both the video and the chapter detection follow it — but a stale
    `BPM` silently produces wrong cut positions, not an error.
16. `tools/youtube_description.py` assumes one screen per non-blank line of
    `script.txt`. If that count and the DP's cut count disagree it raises
    (`assert len(starts) == n`), which usually means `script.txt` was edited
    after the last render.

---

# ASCII clips

The inserts in the faith video are rendered by `tools/ascii_clip.py`. All are
1920×1080 / 30 fps / silent / white, and their length is a whole number of
pulses on the 182 BPM grid (0.32967 s). The scene modules read `BPM` from
themselves, so `--bpm` only affects the `fire` effect.

```bash
./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect intro \
  --out media/ascii/intro_noise.mp4 --still media/ascii/intro_noise.png
./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect coffee \
  --out media/ascii/coffee.mp4 --still media/ascii/coffee.png
./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect salesman \
  --out media/ascii/salesman.mp4 --still media/ascii/salesman.png
./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect rag \
  --out media/ascii/salesman_rag.mp4 --still media/ascii/salesman_rag.png
./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect fire --fire-plate \
  --out media/ascii/faith_fire.mp4 --still media/ascii/faith_fire.png
```

| effect | clip | frames | pulses | what it is |
|---|---|---|---|---|
| `intro` | `intro_noise.mp4` | 396 | 40 | static resolving into "All Aboard / the Anti-Hype Train" via TTE Rings |
| `salesman` | `salesman.mp4` | 475 | 48 | pictogram salesman, five typed bubbles |
| `rag` | `salesman_rag.mp4` | 514 | 52 | same character, RAG script |
| `coffee` | `coffee.mp4` | 49 | 5 | hot mug, one steam cycle |
| `fire` | `faith_fire_text.mp4` | 321 | *—* | asciimatics fire + "faith in a box", 5 s fade to black (not on the grid) |
| `fire` | `faith_fire.mp4` | 171 | — | older fire variant, unused |
| `kaleidoscope` | (unused) | — | — | kept as an option |

## Choreography quantum

The scene modules carry the choreography in *beats* and the timeline in
*pulses*: `CHOREO = 2` means one beat of `sales_scene`/`intro_scene`/
`coffee_scene` is two pulses, so `beat = t / BEAT / CHOREO` and
`TOTAL_FRAMES = round(TOTAL_BEATS * CHOREO * BEAT * FPS)`. Halving the grid
without that division makes every hop, bubble and reveal run at double speed.

`coffee_scene` is the exception: its steam loops only if `TOTAL_FRAMES` is a
whole multiple of `CYCLE`, so it is a single cycle — 49 frames, `CYCLE = 49`,
5 pulses. Shortening it further would cut the steam mid-rise; lengthening means
another whole cycle, and the frame budget would then trim it.

## Layers

- `ascii_stage.py` runs asciimatics headless (`OffscreenScreen`) and rasterises
  the 100×30 or 120×36 character grid with **DejaVu Sans Mono**, 2:1 cells.
- `pixel_text.py` draws words in **Pixelify Sans** at video resolution on top of
  the grid, with an optional black plate. Words are never quantised to cells.
- `sales_scene.py` — `SalesScene(bubbles, beats=…)`: `STAND`/`WAVE` art, hop per
  beat, mouth flap, bubble per entry. `sales_rag_scene.py` is only data.
- `intro_scene.py` — TTE `Rings` on a 20x11 grid of Press Start 2P glyphs:
  random static first, then the letters break out into rings and settle.

## Pitfalls

1. **Words are Pixelify, art is DejaVu.** Do not "fix" the clip by changing the
   raster font: the character grid needs a monospace face. Text goes through
   `pixel_text`.
2. **A clip's duration must stay a whole number of pulses** (`PULSES` × 60/182).
   Images are 15 pulses = 148/149 frames ≈ 4.95 s. A clip that is not
   pulse-sized makes every later join drift off the music.
3. **Do not re-render the clips into the assembly.** They are inputs to
   `render_faith.sh`; changing one changes the master length, so re-run the
   whole concat afterwards.
4. The intro title is regenerated from `LINE1`/`LINE2` on every run; the
   dissolve map is seeded (20241207), so frames are reproducible.
5. asciimatics is **vendored** in `vendor/` — the environment has no pip. Do not
   `pip install asciimatics`.
