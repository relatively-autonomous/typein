#!/usr/bin/env python3
"""Render a textmode.js sketch to MP4 -- the optional web clip path.

    ./.mamba/envs/.menv/bin/python tools/ascii_clip_web.py \
        --page tools/web/legal_semantics.html \
        --out media/ascii/legal_semantics_explode.mp4

The page must expose ``window.TOTAL_FRAMES`` and ``window.renderFrame(i)``, and
set ``window.__ready = true`` once fonts and setup are done.  Each frame is
drawn with ``noLoop()`` + ``redraw()`` -- never the wall clock -- so the output
is reproducible and can be cut on the beat grid like any other clip.

This path is optional: nothing in ``python -m typein render`` imports it, and it
needs Node + Playwright + a WebGL2 browser.  See tools/web/README.md.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "web"))

from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from browser import launch  # noqa: E402
from serve import serve  # noqa: E402
from typein.ascii_stage import FPS, FrameWriter  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--page", required=True,
                    help="sketch path relative to the repo root")
    ap.add_argument("--out", default=None,
                    help="output mp4 (default: media/ascii/<page stem>.mp4)")
    ap.add_argument("--frames", type=int, default=None,
                    help="override window.TOTAL_FRAMES")
    ap.add_argument("--still", metavar="PATH", help="also write one PNG at the midpoint")
    ap.add_argument("--frames-dir", metavar="DIR", help="also write a PNG sequence")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--timeout", type=int, default=60_000,
                    help="ms to wait for window.__ready")
    args = ap.parse_args(argv)

    page_path = Path(args.page)
    if not (ROOT / page_path).is_file():
        ap.error(f"no such page: {page_path}")
    if args.out is None:
        args.out = str(ROOT / "media" / "ascii" / f"{page_path.stem}.mp4")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    if args.frames_dir:
        os.makedirs(args.frames_dir, exist_ok=True)

    errors: list[str] = []
    logs: list[str] = []
    with sync_playwright() as p, serve(ROOT) as base:
        browser = launch(p)
        page = browser.new_page(
            viewport={"width": args.width, "height": args.height},
            device_scale_factor=1,
        )
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console",
                lambda m: (errors if m.type == "error" else logs).append(m.text))
        page.goto(f"{base}/{page_path.as_posix()}", wait_until="load")
        try:
            page.wait_for_function("() => window.__ready === true",
                                   timeout=args.timeout)
        except Exception:
            print("FAIL  sketch never became ready")
            for e in errors:
                print("      " + e)
            browser.close()
            return 1

        n_frames = args.frames or int(page.evaluate("() => window.TOTAL_FRAMES"))
        mid = n_frames // 2
        print(f"page        {page_path.as_posix()}")
        print(f"frames      {n_frames} @ {FPS} fps = {n_frames / FPS:.3f}s")

        with FrameWriter(args.out, crf=args.crf) as writer:
            for i in range(n_frames):
                page.evaluate("(i) => window.renderFrame(i)", i)
                png = page.screenshot(type="png")
                frame = Image.open(io.BytesIO(png)).convert("RGB")
                if frame.size != (args.width, args.height):
                    raise SystemExit(
                        f"frame {i}: got {frame.size}, "
                        f"wanted {(args.width, args.height)}")
                if args.frames_dir:
                    frame.save(os.path.join(args.frames_dir, f"frame_{i:04d}.png"))
                if args.still and i == mid:
                    frame.save(args.still)
                writer.write(frame)
        browser.close()

    print(f"wrote       {args.out} "
          f"({os.path.getsize(args.out) / 1e6:.1f} MB)")
    if args.still:
        print(f"still       {args.still}")
    for line in logs:
        print(f"sketch      {line}")
    if errors:
        print("warnings")
        for e in errors:
            print("  " + e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
