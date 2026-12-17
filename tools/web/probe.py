#!/usr/bin/env python3
"""Canary for the optional textmode.js path.

    ./.mamba/envs/.menv/bin/python tools/web/probe.py

Reports whether headless Chromium can give us a WebGL2 context and renders one
textmode frame to media/tmp/probe.png.  This is the whole install test: if it
passes, tools/ascii_clip_web.py will work; if it fails, nothing else in the repo
cares.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from browser import launch  # noqa: E402
from serve import serve  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402


def main() -> int:
    out = ROOT / "media" / "tmp" / "probe.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p, serve(ROOT) as base:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 640, "height": 360},
                                device_scale_factor=1)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console",
                lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{base}/tools/web/probe.html", wait_until="load")
        try:
            page.wait_for_function("() => window.__ready === true", timeout=20_000)
        except Exception:
            print("FAIL  textmode never became ready")
            for e in errors:
                print("      " + e)
            browser.close()
            return 1
        info = page.evaluate("() => window.__info")
        page.screenshot(path=str(out))
        browser.close()

    print(f"webgl2      {info['webgl2']}")
    print(f"renderer    {info['renderer']}")
    print(f"textmode    {info['textmode']}")
    print(f"frame       {out.relative_to(ROOT)} "
          f"({out.stat().st_size / 1024:.0f} KB)")
    return 0 if info["webgl2"] and info["textmode"] and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
