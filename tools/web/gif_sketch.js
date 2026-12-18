// Generic pre-decoded GIF -> textmode grid renderer.
// The page sets window.GIF_SKETCH = { framesDir, durations, totalFrames }.
// Frames are pre-extracted PNGs, so timing is frame-indexed and deterministic.
//
// Optional `retro: true` swaps the solid-tile mosaic for a Game Boy/DMG
// glyph pipeline: ordered-dithered character ramp, 4-tone green palette, and a
// CRT scanline/vignette overlay.  Still frame-indexed, still textmode.

import { textmode } from "/tools/web/node_modules/textmode.js/dist/textmode.esm.js";

const CFG = window.GIF_SKETCH;
const DURATIONS = CFG.durations;
const LOOP_MS = DURATIONS.reduce((a, b) => a + b, 0);
const TOTAL_FRAMES = CFG.totalFrames;
const FRAMES_DIR = CFG.framesDir;
const RETRO = Boolean(CFG.retro);

const COLS = 160;
const ROWS = 90;
const W = 1920;
const H = 1080;
const FPS = 30;

const CHARS = " .:-=+*#%@";
const GB = ["#0f380f", "#306230", "#8bac0f", "#9bbc0f"];
const BAYER4 = [
  [0, 8, 2, 10],
  [12, 4, 14, 6],
  [3, 11, 1, 9],
  [15, 7, 13, 5],
].flat().map((v) => (v + 0.5) / 16);

if (RETRO) {
  const face = new FontFace("DejaVuMono", "url(/fonts/DejaVuSansMono-Regular.ttf)");
  document.fonts.add(await face.load());
  await document.fonts.load("11px DejaVuMono");
}

const t = textmode.create({
  width: W,
  height: H,
  fontSize: 12,
  pixelDensity: 1,
  frameRate: FPS,
});

await new Promise((resolve) => {
  t.setup(async () => {
    if (RETRO) {
      const tile = document.createElement("canvas");
      tile.width = 12 * CHARS.length;
      tile.height = 12;
      const tc = tile.getContext("2d");
      tc.fillStyle = "#fff";
      tc.font = "11px DejaVuMono";
      tc.textAlign = "center";
      tc.textBaseline = "middle";
      for (let i = 0; i < CHARS.length; i++) {
        if (CHARS[i] !== " ") tc.fillText(CHARS[i], i * 12 + 6, 6.5);
      }
      await t.loadTileset({ source: tile, columns: CHARS.length, rows: 1, map: [CHARS] });
    } else {
      const tile = document.createElement("canvas");
      tile.width = 12;
      tile.height = 12;
      const tc = tile.getContext("2d");
      tc.fillStyle = "#fff";
      tc.fillRect(0, 0, 12, 12);
      await t.loadTileset({ source: tile, columns: 1, rows: 1, map: ["#"] });
    }
    t.grid.cols = COLS;
    t.grid.rows = ROWS;
    resolve();
  });
});

function loadHtmlImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

let images;
if (RETRO) {
  images = await Promise.all(
    DURATIONS.map((_, i) =>
      loadHtmlImage(`${FRAMES_DIR}/frame_${String(i).padStart(2, "0")}.png`)
    )
  );
} else {
  images = await Promise.all(
    DURATIONS.map((_, i) =>
      t.loadImage(`${FRAMES_DIR}/frame_${String(i).padStart(2, "0")}.png`)
    )
  );
}

// let the built-in loading overlay finish its fade before capture
await new Promise((r) => setTimeout(r, 900));
t.noLoop();
t.redraw(1);
await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

function gifFrameAt(i) {
  const pos = ((i / FPS) * 1000) % LOOP_MS;
  let acc = 0;
  for (let k = 0; k < DURATIONS.length; k++) {
    acc += DURATIONS[k];
    if (pos < acc) return k;
  }
  return DURATIONS.length - 1;
}

if (RETRO) {
  // CRT scanlines + vignette over the canvas (captured by screenshots).
  const overlay = document.createElement("div");
  Object.assign(overlay.style, {
    position: "fixed",
    inset: "0",
    pointerEvents: "none",
    zIndex: "10",
    backgroundImage:
      "repeating-linear-gradient(0deg, rgba(0,0,0,0.24) 0px, rgba(0,0,0,0.24) 1px, transparent 1px, transparent 3px)," +
      "radial-gradient(ellipse at center, rgba(0,0,0,0) 52%, rgba(0,0,0,0.5) 100%)",
  });
  document.body.appendChild(overlay);
}

// 160x90 offscreen sample of the current GIF frame, quantised to Game Boy tones
const sample = document.createElement("canvas");
sample.width = COLS;
sample.height = ROWS;
const sctx = sample.getContext("2d", { willReadFrequently: true });
const cxOff = COLS / 2 - 0.5;
const cyOff = ROWS / 2 - 0.5;

function drawRetro(img) {
  sctx.fillStyle = GB[0];
  sctx.fillRect(0, 0, COLS, ROWS);
  sctx.imageSmoothingEnabled = true;
  sctx.imageSmoothingQuality = "high";
  const k = Math.min(COLS / img.width, ROWS / img.height);
  const dw = img.width * k;
  const dh = img.height * k;
  sctx.drawImage(img, (COLS - dw) / 2, (ROWS - dh) / 2, dw, dh);
  const px = sctx.getImageData(0, 0, COLS, ROWS).data;

  for (let y = 0; y < ROWS; y++) {
    for (let x = 0; x < COLS; x++) {
      const o = (y * COLS + x) * 4;
      let lum = (0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2]) / 255;
      // contrast stretch: the source cave scene is dark, and we want the
      // silhouette to hold against the green phosphor without a noisy field
      lum = Math.max(0, Math.min(1, (lum - 0.18) * 1.8));
      lum = Math.pow(lum, 0.8);
      const bayer = BAYER4[(y & 3) * 4 + (x & 3)];
      const ci = Math.min(
        CHARS.length - 1,
        Math.max(0, Math.floor(lum * CHARS.length + bayer))
      );
      if (ci === 0) continue;
      const pi = Math.min(3, Math.max(0, Math.floor(lum * 4 + bayer)));
      t.push();
      t.translate(x - cxOff, y - cyOff);
      t.char(CHARS[ci]);
      t.charColor(GB[pi]);
      t.cellColor(GB[0]);
      t.point();
      t.pop();
    }
  }
}

let frame = 0;
t.draw(() => {
  if (RETRO) {
    t.background(GB[0]);
    drawRetro(images[gifFrameAt(frame)]);
  } else {
    t.background(0);
    t.image(images[gifFrameAt(frame)]);
  }
});

window.TOTAL_FRAMES = TOTAL_FRAMES;
window.renderFrame = async (i) => {
  frame = i;
  t.redraw(1);
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
};
window.__ready = true;
