#!/usr/bin/env python3
"""Render an asciimatics effect to MP4 (and optional stills).

    ./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect fire
    ./.mamba/envs/.menv/bin/python tools/ascii_clip.py --module path/to/effect.py

Built-in effects:

* ``fire``        -- asciimatics samples/fire.py, optionally with a caption.
* ``kaleidoscope`` -- asciimatics samples/kaleidoscope.py; ``--shrink`` and
  ``--symmetry``; symmetry 0 is what the reference recording (137149.json) shows.

A ``--module`` file is a project-local clip generator.  It exposes ``COLS``,
``ROWS``, ``TOTAL_FRAMES`` and ``render_frame(index, raster)``; optional
``BPM``, ``TOTAL_BEATS``, ``LINE1`` / ``LINE2`` and ``BUBBLES`` are used only
for the report.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from typein import pixel_text  # noqa: E402
from typein.ascii_stage import (  # noqa: E402
    COLS,
    FPS,
    ROWS,
    FrameWriter,
    Raster,
    capture,
    fire_scene,
    kaleidoscope_scene,
)


def build(args):
    if args.effect == "fire":
        # the caption is drawn as Pixelify text after rasterising, not as
        # figlet art, so it stays crisp at video size
        return fire_scene(
            None,
            cols=args.cols,
            rows=args.rows,
            word_font=args.word_font,
            emitter=args.fire_emitter,
            intensity=args.intensity,
            spot=args.spot,
            show_word=False,
        )
    return kaleidoscope_scene(
        args.words,
        cols=args.cols,
        rows=args.rows,
        cell_font=args.cell_font,
        cell_width=args.cell_width,
        cell_repeats=args.cell_repeats,
        shrink=args.shrink,
        word_font=args.word_font,
        symmetry=args.symmetry,
        spin=args.spin,
        caption_pos=args.caption_pos,
    )


def write_frames(args, frames, mid):
    if args.frames:
        os.makedirs(args.frames, exist_ok=True)
    with FrameWriter(args.out, crf=args.crf) as writer:
        for i, frame in enumerate(frames):
            if args.frames:
                frame.save(os.path.join(args.frames, f"frame_{i:04d}.png"))
            if args.still and i == mid:
                frame.save(args.still)
            writer.write(frame)
    print(f"wrote       {args.out} ({os.path.getsize(args.out) / 1e6:.1f} MB)")
    if args.still:
        print(f"still       {args.still}")


def load_module(path):
    path = os.path.abspath(path)
    directory = os.path.dirname(path)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    stem = os.path.splitext(os.path.basename(path))[0]
    name = f"clip_{stem.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load clip module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return stem, module


def run_module(args) -> int:
    stem, module = load_module(args.module)
    cols = int(getattr(module, "COLS", args.cols))
    rows = int(getattr(module, "ROWS", args.rows))
    n_frames = int(module.TOTAL_FRAMES)
    if args.out is None:
        args.out = os.path.join(ROOT, "media", "ascii", f"{stem}.mp4")

    raster = Raster(cols, rows, block_hash=args.block_hash)
    print(f"module      {stem}")
    print(f"grid        {cols}x{rows} cells, "
          f"{1920 / cols:.2f}x{1080 / rows:.2f} px")
    bpm = getattr(module, "BPM", None)
    beats = getattr(module, "TOTAL_BEATS", None)
    timing = f" ({beats} beats @ {bpm} BPM)" if bpm and beats else ""
    print(f"clip        {n_frames} frames @ {FPS} fps = "
          f"{n_frames / FPS:.3f}s{timing}")
    lines = [line for line in (getattr(module, "LINE1", ""),
                               getattr(module, "LINE2", "")) if line]
    if lines:
        print("words       " + " / ".join(lines))
    bubbles = getattr(module, "BUBBLES", None)
    if bubbles:
        print(f"bubbles     {len(bubbles)}")

    frames = (module.render_frame(i, raster) for i in range(n_frames))
    write_frames(args, frames, n_frames - 1)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--effect", choices=("fire", "kaleidoscope"),
                    help="built-in effect (default: fire)")
    ap.add_argument("--module", metavar="PATH",
                    help="project-local clip module with render_frame(index, raster)")
    ap.add_argument("--words", default="", help="caption for a built-in effect")
    ap.add_argument("--no-word", action="store_true", help="effect only, no caption")
    ap.add_argument("--beats", type=int, default=8)
    ap.add_argument("--bpm", type=float, default=120.0,
                    help="grid tempo for a built-in effect")
    ap.add_argument("--out", default=None)
    ap.add_argument("--still", metavar="PATH", help="also write one PNG at the midpoint")
    ap.add_argument("--frames", metavar="DIR", help="also write a PNG sequence")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--cols", type=int, default=COLS, help="text columns")
    ap.add_argument("--rows", type=int, default=ROWS, help="text rows")
    ap.add_argument("--word-font", default="small", help="figlet font for the words")
    ap.add_argument("--word-size", type=int, default=120,
                    help="Pixelify size for the fire caption")

    fire = ap.add_argument_group("fire")
    fire.add_argument("--fire-emitter", choices=("line", "text"), default="line",
                      help="line = full-width flames; text = flames from the letters")
    fire.add_argument("--fire-plate", action="store_true",
                      help="black plate behind the words")
    fire.add_argument("--intensity", type=float, default=None)
    fire.add_argument("--spot", type=int, default=None)

    kal = ap.add_argument_group("kaleidoscope")
    kal.add_argument("--cell-font", default="banner")
    kal.add_argument("--cell-width", type=int, default=None)
    kal.add_argument("--cell-repeats", type=int, default=1)
    kal.add_argument("--shrink", type=int, default=2,
                     help="block-downsample the figlet art (1 = full size, 2 = half)")
    kal.add_argument("--caption-pos", choices=("none", "centre", "bottom"), default="none")
    kal.add_argument("--symmetry", type=int, default=0,
                     help="0-8; the reference recording is 0")
    kal.add_argument("--spin", type=float, default=20.0, help="degrees per second")
    kal.add_argument("--block-hash", action="store_true",
                     help="draw '#' as a solid block instead of the font glyph")

    args = ap.parse_args(argv)
    if args.module and args.effect:
        ap.error("use either --module or --effect, not both")
    if args.module:
        return run_module(args)

    if args.effect is None:
        args.effect = "fire"
    if args.out is None:
        args.out = os.path.join(ROOT, "media", "ascii", f"{args.effect}.mp4")

    screen, effects, meta = build(args)

    seconds = args.beats * 60.0 / args.bpm
    n_frames = max(1, round(seconds * FPS))

    print(f"effect      {args.effect}"
          + (f" ({meta['emitter']} emitter)" if args.effect == "fire" else
             f" (symmetry {meta['symmetry']}, shrink {meta.get('shrink')})"))
    print(f"grid        {meta['cols']}x{meta['rows']} cells, "
          f"{meta['cell'][0]:.2f}x{meta['cell'][1]:.2f} px")
    print(f"font        DejaVu Sans Mono {meta['font_size']} px, advance = cell width")
    print(f"clip        {n_frames} frames @ {FPS} fps = {n_frames / FPS:.3f}s "
          f"({args.beats} beats @ {args.bpm} BPM)")
    print(f"word        {meta.get('word') or 'none'}")

    raster = Raster(screen.width, screen.height, block_hash=args.block_hash)
    frames = capture(screen, effects, n_frames, raster)

    if args.effect == "fire" and args.words and not args.no_word:
        def with_words(frames):
            for image in frames:
                pixel_text.draw_centred(image, [args.words], size=args.word_size,
                                        centre=(960, 540), plate=args.fire_plate)
                yield image

        frames = with_words(frames)

    write_frames(args, frames, n_frames // 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
