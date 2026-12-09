#!/usr/bin/env python3
"""Measure the tempo grid of a music track, for beat-syncing the video.

    ./.mamba/envs/.menv/bin/python tools/measure_tempo.py "media/audios/foo.mp3"

Prints BPM, beat length, the bar-start (downbeat) phase, how many beats fit in
the file, and whether the head/tail are silent (which decides how to loop it).

Method: spectral-flux onset envelope, then a comb search over (BPM, phase)
maximising onset energy on the beat grid -- better resolution than plain
autocorrelation. Downbeat phase comes from which beat index (mod 4) carries the
most onset energy.

Do NOT load the whole decoded signal as float64 for long tracks; this keeps the
decode mono/22.05k (~2 MB per minute) which is plenty for tempo.
"""
import subprocess
import sys

import numpy as np

SR = 22050
N = 2048
HOP = 512


def decode(path: str) -> np.ndarray:
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR),
         "-f", "s16le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(out, dtype="<i2").astype(np.float32) / 32768.0


def flux(x: np.ndarray) -> np.ndarray:
    frames = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP]
    spec = np.abs(np.fft.rfft(frames * np.hanning(N), axis=1))
    f = np.maximum(0, np.diff(np.log1p(spec * 100), axis=0)).sum(axis=1)
    f = np.convolve(f, np.ones(3) / 3, "same")
    return (f - f.mean()) / (f.std() + 1e-9)


def main(path: str) -> None:
    x = decode(path)
    dur = len(x) / SR
    env = flux(x)
    times = np.arange(len(env)) / (SR / HOP)
    offs = np.linspace(-0.06, 0.06, 7)

    def score(bpm: float, phase: float) -> float:
        bt = np.arange(phase, dur, 60.0 / bpm)
        if len(bt) < 10:
            return -1e9
        return np.max(np.stack([np.interp(bt + o, times, env) for o in offs]), axis=0).mean()

    best = (-1e9, 0.0, 0.0)
    for bpm in np.arange(70.0, 160.0, 0.02):
        for phase in np.arange(0.0, 60.0 / bpm, 0.01):
            s = score(bpm, phase)
            if s > best[0]:
                best = (s, bpm, phase)

    s, bpm, phase = best
    beat = 60.0 / bpm
    bar = 4 * beat
    # beat phase is only known modulo the beat; shift into (-beat, 0] for display
    grid0 = ((phase + beat / 2) % beat) - beat / 2

    bt = np.arange(phase, dur, beat)
    strengths = np.interp(bt, times, env)
    classes = [strengths[k::4].mean() for k in range(4)]
    down = int(np.argmax(classes))
    first_down = grid0 + down * beat
    while first_down < 0:
        first_down += bar

    def rms(a, b):
        seg = x[int(a * SR):int(b * SR)]
        return float(np.sqrt((seg ** 2).mean()))

    head = rms(0, 0.3)
    tail = rms(dur - 0.3, dur)
    # a loop clicks only if the seam is not sample-continuous; a track that
    # starts with ~0 and ends on silence splices cleanly even if music follows
    edge = max(abs(float(x[0])), abs(float(x[-1])))
    peak = float(np.abs(x).max())
    beats_total = dur / beat
    loop_beats = int(beats_total)          # whole beats that fit in the file

    print(f"file            {path}")
    print(f"duration        {dur:.3f}s")
    print(f"bpm             {bpm:.2f}   (comb score {s:.3f})")
    print(f"beat            {beat:.6f}s")
    print(f"bar (4/4)       {bar:.6f}s")
    print(f"beat grid       t = {grid0:+.4f} + k*beat")
    print(f"downbeats       t = {first_down:.3f} + 4k*beat   (accent class {down}, unreliable)")
    print(f"beats in file   {beats_total:.2f}  ({beats_total / 4:.2f} bars)")
    print(f"whole beats     {loop_beats}  = {loop_beats / 4:.2f} bars  = {loop_beats * beat:.3f}s")
    print(f"head rms        {head:.5f}")
    print(f"tail rms        {tail:.5f}  {'SILENT' if tail < 0.005 else 'HAS MUSIC'}")
    print(f"seam edges      first {abs(float(x[0])):.4f}  last {abs(float(x[-1])):.4f}  peak {peak:.4f}")
    print()
    print("-> put these into the project.toml [timing] table:")
    print(f"     BPM = {bpm:.2f}")
    print("-> put these into build_audio.sh:")
    print(f"     BPM={bpm:.2f}")
    print(f"     BEATS={loop_beats}")
    if edge > 0.02 * max(peak, 1e-6):
        print("   WARNING: the file does not start/end at ~zero, so looping the")
        print("   whole file will click. Trim to a silent edge or splice at a downbeat.")
    else:
        print("   OK: both ends are ~zero, so a whole-file loop seam is click-free.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
