# Timing and audio

Everything in a type-in video is cut on one grid: the beat (or pulse) of the
music bed. This is the part that makes the result feel edited rather than
assembled, and it is worth understanding before you change any number.

## 1. Measure the track

```bash
python tools/measure_tempo.py "media/audios/TRACK.mp3"
```

It prints:

```
bpm             95.00
beat grid       t = -0.032 + k*beat
whole beats     148  = 37.00 bars
seam edges      first 0.0000  last 0.0000
```

- **bpm** — the grid the cuts land on. Some tracks have a slow *beat* and a
  fast *pulse*; a track measured at 91 BPM may have audible onsets at 182, so
  the project uses `bpm = 182.0`. Use whichever grid the arrangement moves on.
- **whole beats** — how many complete beats fit in the file. The loop must be
  an integer number of beats or it drifts on every repeat.
- **seam edges** — if these are not near zero the track does not loop cleanly.
  Pick another track, splice on a downbeat, or accept a crossfade (see below).
- **beat grid offset** — `t = -0.032 + k*beat` means the track's grid is 32 ms
  behind the cuts. That is 5% of a beat, inaudible. A large offset means the
  cuts will visibly miss; the `PADMS` setting shifts the music inside the loop
  to fix it.

Record the result in `project.toml`:

```toml
[timing]
bpm = 95.0
min_hold = 0.90

[audio]
track = "media/audios/track.mp3"
beats = 148
fade = 3.0
```

## 2. Choose the pace

`min_hold` is the only pacing knob. A screen is typed, then held until the next
beat boundary that leaves room for `min_hold` plus the fade:

```
target = (floor((now + fade + min_hold) / beat) + 1) * beat
```

Raising `min_hold` slows the video by adding beats per screen; it does not
change the typing speed. Lowering `min_hold` from `1.071` to `0.90`, for
example, shortens a long piece by 26 seconds.

`cps` (characters per second) is the typing speed: 30 cps at Press Start 2P
34 px is the house style. `fade_out` is short (0.14 s) because the cut does the
work; the fade exists only to stop the last row popping off.

## 3. Snap every duration to frames

Manim advances its clock one animation frame at a time. An unaligned duration
silently gains up to a frame per animation, and over a long piece those halves
walk the cuts off the grid — at 182 BPM roughly two seconds over a 60-screen
piece. Every duration that has to land on the grid therefore goes through
`typein.style.frames()`:

```python
run_time = frames(len(text) / CPS)
target   = frames(target)
```

`TypeInScene.SNAP_FRAMES = True` turns this on for segmented projects; the
plain essay scenes keep the scheduler's raw times.

## 4. Fit the pieces to the grid

At 30 fps a beat of 95 BPM is 18.95 frames, so no single piece can be exactly a
whole number of beats. Instead of rounding each piece independently (where the
remainders accumulate), assembly rounds the **cumulative** time:

```
want = round(total_beats_after * fps) - round(total_beats_before * fps)
```

Each piece is then trimmed or padded by at most a frame, and the joins
telescope: the error never exceeds half a frame at any join. A piece shorter
than half a beat is treated as half a beat (a scene that produces one frame is
still a pulse).

Stills of 15 pulses each can come out 148 or 149 frames, purely from that
cumulative arithmetic — the sequence is never hard-coded.

A piece with `bpm = 0` is a **tail**: it is not fitted at all and is reused at
its own length. A closing card is a tail because nothing cuts after it; its
last five seconds carry the fade to black that matches the audio fade.

## 5. Make generated clips pulse-sized

Anything that will sit between two type-in pieces must be a whole number of
beats long. `tools/ascii_clip.py` builds its timelines from `BEATS` × `CHOREO`,
so the clips land on the grid by construction:

| clip | frames | pulses |
|---|---|---|
| `intro` | 396 | 40 |
| `coffee` | 49 | 5 |
| `salesman` | 475 | 48 |
| `salesman_rag` | 514 | 52 |
| `coffee`'s steam cycle | 49 | 5 (one exact cycle) |

Stills are generated at whatever length the fitter asks for, so they need no
configuration beyond `pulses` per still.

## 6. Loop the bed and mux

`typein/audio.py` calls `build_audio.sh` with the `[audio]` values. Two cases:

**Loop** (the common one). The file is trimmed to `beats` whole beats, then
repeated. If the seam is silence-to-silence the loop is seamless; do not
crossfade two copies of the same music "to be safe" — blending offset copies
measured a 2.6× RMS cancellation at the join.

**Crossfade**. A track whose own fade-out would otherwise leave a silent gap
needs a crossfade into the next pass. The overlap **must be a whole number of
beats**: the phase pad aligns the track's onsets, not its `t = 0`, so
`D = n × beat` keeps the second pass on the cut grid. Two beats is usually
enough; a longer overlap pulls the second pass earlier and lands its fade-out on
the video's final seconds.

**Level.** `gain` is a dB change applied to the bed after looping. Positive
gains are followed by a limiter at −1.5 dBFS so the peaks do not clip; leave it
at `0.0` unless the track is mastered quietly. A quiet bed might need
`gain = 4.0`, which raises −18.7 LUFS to about −15 LUFS.

The tail fade (`fade`) starts when the closing card starts its own fade, so
picture and sound reach black and silence at the same frame. `afade` at
`duration - fade` plus `apad` guarantees the audio is never shorter than the
video; the mux uses `-shortest`.

The A/B splice (`split`, `track_b`) plays one track up to a moment and another
after it. It exists for a future two-track cut and is not currently used.

## 7. Verify

```bash
# both files same duration
ffprobe -v error -show_entries format=duration -of csv=p=0 \
  media/videos/my-essay/Essay.mp4 \
  media/videos/my-essay/Essay-music.mp4

# music starts at 0:00 (correlation with the source near 1.0)
# and the tail is silent (tail RMS ≤ ~5% of body RMS)
```

`python -m typein render` prints the fitted frame count and the master's
duration. Compare it to `sum(pulses) × 60 / bpm` — they should agree to within
half a frame per join.
