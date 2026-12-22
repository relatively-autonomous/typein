# tools/web — optional textmode.js clip path

Not needed to render anything. `python -m typein render` never imports this
directory; a project that uses it lists the finished MP4 in
`[assembly] pieces` exactly like an asciimatics clip. Delete this folder and
every existing project still renders.

Use it when a segment needs something `ascii_stage.py` cannot express: layers
with blend modes, GLSL post-FX, 3D primitives on a glyph grid, or a custom
pixel/tileset look.

Animated GIF inserts do **not** belong here. They are native `gif` pieces
rendered directly as plain full-colour animation; see
[`docs/segments.md`](../../docs/segments.md#animated-gifs).

```
tools/web/
  browser.py   launch flags + the local Chromium libraries
  serve.py     localhost server (file:// blocks modules and font fetches)
  probe.py     install canary -> media/tmp/probe.png
  package.json pinned textmode.js + textmode.export.js
  *.html/*.js  local sketches (gitignored; probe.html is tracked)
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
    --page tools/web/sketch.html \
    --out media/ascii/clip.mp4 \
    --frames-dir media/tmp/clip --still media/tmp/clip.png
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

## Gotchas

- **Grid cells come from the font/tileset, not from `cols`/`rows`.** Setting
  `grid.cols` only changes how many cells there are; a font cell is ~8×15
  (2:1). For square pixels, load a square solid tile as a tileset.
- **`t.grid` is undefined until `t.setup()` runs.** Do grid setup inside the
  callback and resolve a promise from it.
- **Wait out the loading overlay.** It fades on wall time after setup; capture
  before that and frames 0..n contain the `textmode.js` branding tag. Wait
  900 ms after setup before capturing.
- **`noLoop()` + `redraw(1)`** per frame is the deterministic path. Do not rely
  on `deltaTime()`.
- Node 22 works even though `textmode.js` declares `node >= 24`; the npm warning
  is advisory and nothing here runs the library under Node.
- `package.json` pins exact versions. Bump deliberately and re-run the probe and
  one clip — the library is pre-1.0.

## Licence

textmode.js and textmode.export.js are MIT. Playwright is Apache-2.0. Nothing
from `node_modules` is redistributed by this repo.
