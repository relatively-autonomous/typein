# tools/web — optional textmode.js clip path

Not needed to render anything. `python -m typein render` never imports this
directory; a project that uses it lists the finished MP4 in
`[assembly] pieces` exactly like an asciimatics clip. Delete this folder and
every existing project still renders.

Use it when a segment needs something `ascii_stage.py` cannot express: layers
with blend modes, GLSL post-FX, 3D primitives on a glyph grid, or a custom
pixel/tileset look.

```
tools/web/
  browser.py   launch flags + the local Chromium libraries
  serve.py     localhost server (file:// blocks modules and font fetches)
  probe.py     install canary -> media/tmp/probe.png
  package.json pinned textmode.js + textmode.export.js
  gif_sketch.js configurable animated-GIF -> textmode clip renderer
  *.html/*.js  sketches; examples: legal_semantics, puke_gif, tender_bar, mike_hitt
```

## Install

Already done on this machine; repeat only on a new one.

```bash
./.mamba/envs/.menv/bin/python -m pip install -r requirements-web.txt
./.mamba/envs/.menv/bin/python -m playwright install chromium

cd tools/web && npm install     # writes package-lock.json
```

On a normal desktop Chromium's shared libraries are already present. The
section below is **machine-specific** to this repo's rootless host and is not
required elsewhere.

Chromium needs `libnspr4`, `libnss3` and `libasound2`, which are not installed
system-wide here and cannot be apt-installed without root. `browser.py` expects
them extracted under `~/.local/share/typein-web/libs`:

```bash
mkdir -p ~/.local/share/typein-web/debs
cd ~/.local/share/typein-web/debs
apt-get download libnspr4 libnss3 libasound2t64
cd .. && mkdir -p libs
for d in debs/*.deb; do dpkg-deb -x "$d" libs; done
```

`browser.py` puts those libraries on `LD_LIBRARY_PATH` **for the browser
process only**, so ffmpeg and Manim are unaffected.

## Check it still works

```bash
./.mamba/envs/.menv/bin/python tools/web/probe.py
```

Expect `webgl2 True` and a SwiftShader renderer. If this fails, nothing else in
the repo cares.

## Render a clip

```bash
./.mamba/envs/.menv/bin/python tools/ascii_clip_web.py \
    --page tools/web/legal_semantics.html \
    --out media/ascii/legal_semantics_explode.mp4 \
    --frames-dir media/tmp/legal --still media/tmp/legal.png
```

The page must expose:

```js
window.TOTAL_FRAMES = 38;             // whole number of pulses at the grid
window.renderFrame = async (i) => {}; // draw frame i, then resolve
window.__ready = true;                // fonts loaded, setup done
```

The driver calls `renderFrame(i)` for `0..N-1` and screenshots each frame, so
the output is frame-indexed, not wall-clock. Keep `TOTAL_FRAMES` pulse-sized:
`round(pulses * 60 / bpm * 30)`. At 95 BPM two beats is 38 frames.

## Animated GIFs (`gif_sketch.js`)

`gif_sketch.js` turns a pre-decoded animated GIF into a pulse-sized textmode
clip. Decoding happens outside the browser so frame selection is deterministic
and does not depend on GIF wall-clock playback.

1. **Extract frames and delays.** Use Pillow (or ffmpeg); keep the frames in
   gitignored `media/tmp/` and record each frame's duration in milliseconds:

```python
from PIL import Image
import os

im = Image.open("media/tmp/source.gif")
out = "media/tmp/source/frames"
os.makedirs(out, exist_ok=True)
durations = []
for i in range(im.n_frames):
    im.seek(i)
    durations.append(im.info.get("duration", 40))
    im.convert("RGB").save(f"{out}/frame_{i:02d}.png")
print(durations)  # paste into the page config
```

2. **Make a page** in `tools/web/` that sets `window.GIF_SKETCH` and imports
   the shared renderer:

```html
<script>
const pattern = [70, 60, 70, 70, 60, 70];
window.GIF_SKETCH = {
  framesDir: "/media/tmp/source/frames",
  durations: Array.from({ length: 54 }, (_, i) => pattern[i % 6]),
  totalFrames: 108, // round(pulses * 60 / bpm * 30); 6 pulses at 100 BPM
  retro: true,      // optional Game Boy/DMG glyph look
};
</script>
<script type="module" src="./gif_sketch.js"></script>
```

3. **Render the MP4** and list it in `[assembly] pieces` like any other clip:

```bash
./.mamba/envs/.menv/bin/python tools/ascii_clip_web.py \
    --page tools/web/source.html --out media/ascii/source.mp4 \
    --still media/tmp/source/still.png
```

`gif_sketch.js` draws a fixed 160×90 grid (12×12 px cells at 1920×1080) and
picks the GIF frame by elapsed time modulo the summed `durations`:

- **default** — a solid 12×12 tile; `t.image()` turns the frame into a colored
  block mosaic, one square per cell.
- **`retro: true`** — DejaVu Sans Mono glyph tiles on the ramp
  `" .:-=+*#%@"`, 4×4 Bayer ordered dithering with contrast stretch, the
  4-tone Game Boy palette (`#0f380f`, `#306230`, `#8bac0f`, `#9bbc0f`), and a
  CRT scanline/vignette overlay. Rendering is still cell-by-cell textmode and
  frame-indexed.

Keep the source GIF and extracted frames under `media/` (gitignored); only the
page/sketch configuration belongs in the repo. Check the GIF's licence before
publishing. `projects/puke-experiment/` is a working example (three GIFs,
silent, with an image still).

## Gotchas

- **Grid cells come from the font/tileset, not from `cols`/`rows`.** Setting
  `grid.cols` only changes how many cells there are; a font cell is ~8×15
  (2:1). For square pixels, load a 12×12 solid tile as a tileset — see
  `legal_semantics.js`.
- **`t.grid` is undefined until `t.setup()` runs.** Do grid setup inside the
  callback and resolve a promise from it.
- **Wait out the loading overlay.** It fades on wall time after setup; capture
  before that and frames 0..n contain the `textmode.js` branding tag. The
  example waits 900 ms.
- **`noLoop()` + `redraw(1)`** per frame is the deterministic path. Do not rely
  on `deltaTime()`.
- Node 22 works even though `textmode.js` declares `node >= 24`; the npm warning
  is advisory and nothing here runs the library under Node.
- `package.json` pins exact versions. Bump deliberately and re-run the probe and
  one clip — the library is pre-1.0.

## Licence

textmode.js and textmode.export.js are MIT. Playwright is Apache-2.0. Nothing
from `node_modules` is redistributed by this repo.
