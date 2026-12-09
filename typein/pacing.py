"""Beat-grid arithmetic.

Every cut in a type-in video lands on a multiple of the beat (or pulse) of the
bed, and every segment between cuts is an exact whole number of them.  This
module is the only place that turns seconds into beats and back.
"""

from __future__ import annotations

import math

DEFAULT_FPS = 30


def beat_seconds(bpm: float) -> float:
    return 60.0 / bpm


def pulses(frames: int, bpm: float, fps: float = DEFAULT_FPS) -> int:
    """How many whole beats/pulses a rendered clip covers."""
    return int(round(frames / (fps * beat_seconds(bpm))))


def next_cut(now: float, beat: float, fade: float, min_hold: float) -> float:
    """The first beat boundary that leaves room for `min_hold` and the fade."""
    return (math.floor((now + fade + min_hold) / beat) + 1) * beat


def fit_frames(
    frames: int, bpm: float, fps: float, cumulative_beats: float
) -> tuple[float, int]:
    """Fit one piece to the cumulative grid.

    Returns ``(new_cumulative_beats, want_frames)``.  Each piece is cut to
    ``round(ideal_up_to_here * fps) - round(ideal_before * fps)``, so the
    rounding errors of consecutive pieces telescope instead of accumulating.
    A piece shorter than half a beat is treated as half a beat.
    """
    beat = beat_seconds(bpm)
    n = max(1, pulses(frames, bpm, fps))
    before = cumulative_beats
    after = before + n * beat
    want = int(round(after * fps)) - int(round(before * fps))
    return after, max(1, want)


def frames_for(seconds: float, fps: float = DEFAULT_FPS) -> int:
    return int(round(seconds * fps))
