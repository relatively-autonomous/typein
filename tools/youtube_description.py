#!/usr/bin/env python3
"""Generate a YouTube description with exact chapter timestamps.

    python tools/youtube_description.py [video.mp4] [script.txt] [chapters.txt] [--bpm N]

or, normally, ``python -m typein chapters projects/<slug>``

Timestamps are measured from the rendered video, not computed from the script,
because Manim quantises every animation to whole frames and the real cut times
drift a little from the nominal schedule.

Method: every screen ends on an exact multiple of the music's beat, so the cuts
are a subset of the beat grid. For each beat we sample how dark the frame is
(text faded out -> dark) and run a DP that picks exactly N cut positions -- N
being the number of lines in script.txt -- subject to the physical minimum
screen length. That is far more reliable than thresholding brightness, which
miscounts short screens like "Y?".

chapters.txt format, one per line:

    6   The messy bucket

where the number is the 1-based line in script.txt that STARTS the chapter.
A chapter on the first line is forced to 0:00.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

FS_W, FS_H = 96, 54
FPS = 30.0
MIN_SCREEN_BEATS = 2      # typing + MIN_HOLD + fade always rounds up to >= 2
MAX_SCREEN_BEATS = 10


def frame_brightness(video: str) -> np.ndarray:
    """Per-frame mean luma, streamed (never build a full-colour array)."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", video,
         "-vf", f"scale={FS_W}:{FS_H},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    )
    a = np.frombuffer(proc.stdout, dtype=np.uint8)
    return a.reshape(-1, FS_W * FS_H).mean(axis=1, dtype=np.float32)


def find_cuts(bright: np.ndarray, n_screens: int, beat: float) -> np.ndarray:
    n = len(bright)
    dur = n / FPS
    nbeats = int(dur / beat) + 1

    cost = np.empty(nbeats, dtype=np.float64)
    for k in range(1, nbeats + 1):
        f = min(n - 1, int(round(k * beat * FPS)))
        cost[k - 1] = min(bright[max(0, f - 1)], bright[f], bright[min(n - 1, f + 1)])

    M = len(cost)
    INF = 1e18
    dp = np.full((M + 1, n_screens + 1), INF)
    par = np.zeros((M + 1, n_screens + 1), dtype=np.int32)
    for b in range(MIN_SCREEN_BEATS, min(MAX_SCREEN_BEATS + 1, M + 1)):
        dp[b][1] = cost[b - 1]
    for j in range(2, n_screens + 1):
        for b in range(1, M + 1):
            best, arg = INF, 0
            for p in range(max(1, b - MAX_SCREEN_BEATS), b - MIN_SCREEN_BEATS + 1):
                v = dp[p][j - 1] + cost[b - 1]
                if v < best:
                    best, arg = v, p
            dp[b][j], par[b][j] = best, arg

    tail = range(max(MIN_SCREEN_BEATS, M - MAX_SCREEN_BEATS), M + 1)
    b = min(tail, key=lambda x: dp[x][n_screens])
    cuts = []
    for j in range(n_screens, 0, -1):
        cuts.append(b * beat)
        b = int(par[b][j])
    return np.array(cuts[::-1])


def mmss(t: float) -> str:
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def read_chapters(path: Path) -> list[tuple[int, str]]:
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        num, _, title = raw.partition(" ")
        out.append((int(num), title.strip()))
    return out


def main(video: str, script: str, chapters: str, beat: float | None = None,
         fps: float = 30.0) -> None:
    script_path = Path(script)
    lines = [ln for ln in script_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    n = len(lines)

    # the beat comes from the project's [timing] bpm; no import of the scene
    if beat is None:
        beat = 60.0 / 95.0

    bright = frame_brightness(video)
    cuts = find_cuts(bright, n, beat)

    # screen i (1-based) starts at the previous screen's cut; screen 1 at 0
    starts = [0.0] + list(cuts[:-1])
    assert len(starts) == n, f"{len(starts)} starts vs {n} screens"

    ch_path = Path(chapters)
    chapters_list = read_chapters(ch_path) if ch_path.exists() else [(1, "Start")]
    chapters_list.sort()
    if chapters_list[0][0] != 1:
        chapters_list.insert(0, (1, chapters_list[0][1]))

    chap_times = [0.0 if s == 1 else starts[s - 1] for s, _ in chapters_list]
    gaps = np.diff(chap_times)

    block = "\n".join(f"{mmss(t)} {title}" for t, (_, title) in zip(chap_times, chapters_list))

    tmpl_path = script_path.parent / "description.txt"
    template = tmpl_path.read_text(encoding="utf-8") if tmpl_path.exists() else "{CHAPTERS}\n"
    text = template.replace("{CHAPTERS}", block)
    out_path = script_path.parent / "youtube_description.txt"
    out_path.write_text(text, encoding="utf-8")

    print(f"VIDEO     {video}")
    print(f"duration  {len(bright) / FPS:.2f}s | screens {n} | cuts {len(cuts)}")
    print(f"wrote     {out_path}")
    print()
    print(text)
    print("--- checks ---")
    print(f"chapters {len(chapters_list)} | shortest {gaps.min():.1f}s")
    if len(chapters_list) < 3:
        print("WARNING: YouTube needs at least 3 chapters.")
    if gaps.min() < 10:
        bad = [chapters_list[i + 1][1] for i, g in enumerate(gaps) if g < 10]
        print(f"WARNING: these chapters are under 10s: {', '.join(bad)}")
    if chapters_list[0][0] != 1:
        print("WARNING: first chapter must start at 0:00.")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("script")
    ap.add_argument("chapters")
    ap.add_argument("--bpm", type=float, default=None)
    ap.add_argument("--fps", type=float, default=30.0)
    ns = ap.parse_args()
    main(ns.video, ns.script, ns.chapters,
         beat=60.0 / ns.bpm if ns.bpm else None, fps=ns.fps)
