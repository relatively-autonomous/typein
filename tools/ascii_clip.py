#!/usr/bin/env python3
"""Render an asciimatics effect to MP4 (and optional stills).

    ./.mamba/envs/.menv/bin/python tools/ascii_clip.py
    ./.mamba/envs/.menv/bin/python tools/ascii_clip.py --effect kaleidoscope

Effects:

* ``fire``        -- asciimatics samples/fire.py, optionally with the figlet
  words over it.
* ``kaleidoscope`` -- asciimatics samples/kaleidoscope.py; ``--shrink`` and
  ``--symmetry``; symmetry 0 is what the reference recording (137149.json) shows.
* ``salesman``    -- hand-drawn character art in the style of the asciimation
  cast (569727): a posing figure with typed speech bubbles.  Its timeline is
  fixed in ``sales_scene.py`` (24 beats at 84.02 BPM = 17.13 s).
* ``rag``         -- the same salesman with the RAG script
  (``sales_rag_scene.py``, 26 beats = 18.56 s).
* ``intro``       -- asciimatics samples/noise.py (cast 19919): random
  characters resolving into a rainbow figlet title.  Timeline in
  ``intro_scene.py`` (12 beats = 8.57 s).
* ``coffee``      -- hand-drawn hot mug with looping steam (``coffee_scene.py``,
  8 beats = 5.7 s).
"""

from __future__ import annotations

import argparse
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--effect",
                    choices=("fire", "kaleidoscope", "salesman", "rag", "intro", "coffee"),
                    default="fire")
    ap.add_argument("--words", default="faith in a box")
    ap.add_argument("--no-word", action="store_true", help="effect only, no caption")
    ap.add_argument("--beats", type=int, default=8)
    ap.add_argument("--bpm", type=float, default=84.02,
                    help="Scheming-Weasel-faster, measured by tools/measure_tempo.py")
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
    if args.out is None:
        slug = args.words.lower().replace(" ", "_") or args.effect
        args.out = os.path.join(ROOT, "media", "ascii", f"{slug}_{args.effect}.mp4")

    if args.effect in ("salesman", "rag", "intro", "coffee"):
        if args.effect == "salesman":
            from typein.clips import sales as S
        elif args.effect == "rag":
            from typein.clips import sales_rag as S
        elif args.effect == "coffee":
            from typein.clips import coffee as S
        else:
            from typein.clips import intro as S

        raster = Raster(S.COLS, S.ROWS, block_hash=args.block_hash)
        n_frames = S.TOTAL_FRAMES
        label = {"salesman": "salesman", "rag": "salesman (RAG)",
                 "intro": "noise reveal", "coffee": "coffee mug"}[args.effect]
        print(f"effect      {label} ({S.TOTAL_BEATS} beats @ {S.BPM} BPM)")
        print(f"grid        {S.COLS}x{S.ROWS} cells, "
              f"{1920 / S.COLS:.2f}x{1080 / S.ROWS:.2f} px")
        print(f"clip        {n_frames} frames @ {FPS} fps = {n_frames / FPS:.3f}s")
        if args.effect == "intro":
            print("words       " + " / ".join(l for l in (S.LINE1, S.LINE2) if l))
        elif args.effect == "coffee":
            print("words       none")
        else:
            print(f"bubbles     {len(S.BUBBLES)}")

        def gen():
            for i in range(n_frames):
                yield S.render_frame(i, raster)

        frames = gen()
        # a settled frame makes a better still than a half-typed one
        mid = n_frames - 1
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
        return 0

    if args.effect == "salesman":
        from typein.clips import sales as S

        raster = Raster(S.COLS, S.ROWS, block_hash=args.block_hash)
        n_frames = S.TOTAL_FRAMES
        print(f"effect      salesman ({S.TOTAL_BEATS} beats @ {S.BPM} BPM)")
        print(f"grid        {S.COLS}x{S.ROWS} cells, "
              f"{1920 / S.COLS:.2f}x{1080 / S.ROWS:.2f} px")
        print(f"clip        {n_frames} frames @ {FPS} fps = {n_frames / FPS:.3f}s")
        print(f"bubbles     {len(S.BUBBLES)}")

        def gen():
            for i in range(n_frames):
                yield S.render_frame(i, raster)

        frames = gen()
        # a settled frame makes a better still than a half-typed one
        mid = n_frames - 1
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
        return 0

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

    if args.effect == "fire" and not args.no_word:
        def with_words(frames):
            for image in frames:
                pixel_text.draw_centred(image, [args.words], size=args.word_size,
                                        centre=(960, 540), plate=args.fire_plate)
                yield image

        frames = with_words(frames)

    mid = n_frames // 2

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
