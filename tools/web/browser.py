"""Shared headless-browser setup for the optional textmode.js path.

Chromium needs libnspr4/libnss3/libasound, which this machine does not have
installed system-wide and we cannot apt-install without root.  They are
extracted under ~/.local/share/typein-web/libs instead and found through
LD_LIBRARY_PATH.  Nothing in the normal render path touches any of this.
"""

from __future__ import annotations

import os
from pathlib import Path

LIB_DIR = (
    Path.home() / ".local/share/typein-web/libs/usr/lib/x86_64-linux-gnu"
)

# SwiftShader gives WebGL2 without a GPU; the rest is screenshot hygiene.
ARGS = [
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--no-sandbox",
    "--force-color-profile=srgb",
    "--hide-scrollbars",
    "--disable-dev-shm-usage",
]


def libs() -> Path | None:
    """Put the extracted Chromium libraries on the loader path."""
    if not LIB_DIR.is_dir():
        return None
    current = os.environ.get("LD_LIBRARY_PATH")
    if str(LIB_DIR) not in (current or "").split(":"):
        os.environ["LD_LIBRARY_PATH"] = (
            f"{LIB_DIR}:{current}" if current else str(LIB_DIR)
        )
    return LIB_DIR


def launch(playwright):
    lib = libs()
    env = dict(os.environ)
    if lib is not None:
        env["LD_LIBRARY_PATH"] = f"{lib}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
    return playwright.chromium.launch(headless=True, args=ARGS, env=env)
