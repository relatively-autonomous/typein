#!/usr/bin/env bash
# Music bed: loop (or A/B splice) a track and mux it onto a silent master.
#
#   ./build_audio.sh video.mp4 [track.mp3]
#
# Usually called by `python -m typein audio <project>` with the project's
# [audio] values; the environment variables are the interface:
#
#   BPM          grid tempo the video was cut on
#   BEATS        whole beats in the loop window
#   TRACK        source file (or the second argument)
#   FADE         tail fade, seconds
#   GAIN         level change in dB after looping; positive gains are limited
#   PADMS        silence prepended inside the loop window (phase align)
#   PASSES       loop passes; default = enough to cover the video
#   OVERLAP      crossfade the loop into its next pass, seconds; must be a
#                whole number of beats so onsets stay on the cut grid
#   SPLIT        seconds; enables the A/B splice below
#   TRACK_B      second track, played from SPLIT to the end
#   PADMS_B      its own phase pad
#   OUT          output path (default: <video>-music.mp4)
#
# No crossfade is the default: a loop whose window begins and ends in silence
# is seamless, and blending offset copies of the same music can cancel badly at
# the join. The overlap option exists for tracks whose own fade-out would leave
# a gap, like a track whose own fade-out would otherwise leave one.
set -euo pipefail
cd "$(dirname "$0")"

VIDEO="${1:?usage: build_audio.sh video.mp4 [track.mp3]}"
TRACK="${2:-${TRACK:-}}"

# override for another bed:  BPM=84.02 BEATS=124 TRACK=... ./build_audio.sh video.mp4
BPM="${BPM:-95.0}"
BEATS="${BEATS:-148}"     # 37 bars at 95 BPM
PADMS="${PADMS:-0}"       # silence prepended inside the loop window (phase align)
PASSES="${PASSES:-}"      # loop passes; default = enough to cover the video
SPLIT="${SPLIT:-}"        # seconds; enables the two-track splice below
OVERLAP="${OVERLAP:-0}"    # seconds; crossfade the loop into its next pass
TRACK_B="${TRACK_B:-}"    # second track, played from SPLIT to the end
PADMS_B="${PADMS_B:-0}"   # its own phase pad
GAIN="${GAIN:-0}"         # dB, applied after the loop; positive gains limited
GAIN_FILTER=""
if awk "BEGIN{exit !($GAIN != 0)}"; then
  GAIN_FILTER="volume=${GAIN}dB,"
  if awk "BEGIN{exit !($GAIN > 0)}"; then
    GAIN_FILTER="${GAIN_FILTER}alimiter=limit=0.841:level=false,"
  fi
fi
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO")
LOOP=$(awk "BEGIN{printf \"%.6f\", $BEATS*60/$BPM}")
if [[ -z "$PASSES" ]]; then
  PASSES=$(awk "BEGIN{n=int($DUR/$LOOP)+1; print (n<1?1:n)}")
fi

if [[ -n "$SPLIT" ]]; then
  echo "video ${DUR}s | A ${TRACK##*/} 0-${SPLIT}s | B ${TRACK_B##*/} from ${SPLIT}s"
else
  echo "video ${DUR}s | beat $(awk "BEGIN{printf \"%.6f\",60/$BPM}")s | loop ${LOOP}s (${BEATS} beats / $(awk "BEGIN{printf \"%g\",$BEATS/4}") bars) x${PASSES}"
fi

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

if [[ -n "$SPLIT" ]]; then
  # --- A/B splice: one pass of TRACK up to SPLIT, then TRACK_B to the end ------
  TAIL=$(awk "BEGIN{printf \"%.6f\", $DUR-$SPLIT}")
  ffmpeg -y -loglevel error -ss 0 -t "$SPLIT" -i "$TRACK" \
    -af "adelay=${PADMS}|${PADMS}" -t "$SPLIT" \
    -ac 2 -ar 44100 -c:a pcm_s16le "$TMP/a.wav"
  ffmpeg -y -loglevel error -ss 0 -t "$TAIL" -i "$TRACK_B" \
    -af "adelay=${PADMS_B}|${PADMS_B}" -t "$TAIL" \
    -ac 2 -ar 44100 -c:a pcm_s16le "$TMP/b.wav"
  ffmpeg -y -loglevel error -i "$TMP/a.wav" -i "$TMP/b.wav" \
    -filter_complex "[0:a][1:a]concat=n=2:v=0:a=1" -c:a pcm_s16le "$TMP/full.wav"
  FFADE="${FADE:-3.0}"
  FFADE_ST=$(awk "BEGIN{printf \"%.3f\", $DUR-$FFADE}")
  ffmpeg -y -loglevel error -i "$TMP/full.wav" \
    -t "$DUR" -af "${GAIN_FILTER}afade=t=out:st=${FFADE_ST}:d=${FFADE},apad" \
    -c:a aac -b:a 192k "$TMP/music.m4a"
else
  # whole file, trimmed to an exact number of beats (tail is already silent).
  # PADMS shifts the music later inside the window so its measured pulse grid
  # lands on the cut grid; the tail silence absorbs the trim.
  if [[ "$PADMS" -gt 0 ]]; then
    ffmpeg -y -loglevel error -ss 0 -t "$LOOP" -i "$TRACK" \
      -af "adelay=${PADMS}|${PADMS}" -t "$LOOP" \
      -ac 2 -ar 44100 -c:a pcm_s16le "$TMP/loop.wav"
  else
    ffmpeg -y -loglevel error -ss 0 -t "$LOOP" -i "$TRACK" \
      -ac 2 -ar 44100 -c:a pcm_s16le "$TMP/loop.wav"
  fi

  FFADE="${FADE:-3.0}"
  FFADE_ST=$(awk "BEGIN{printf \"%.3f\", $DUR-$FFADE}")

  if awk "BEGIN{exit !($OVERLAP > 0)}"; then
    # crossfade the loop into its own next pass, so the track's fade-out overlaps
    # its intro instead of leaving a silent tail.  OVERLAP must satisfy
    # D = PADMS + k*beat for the next pass's beats to stay on the cut grid.
    ffmpeg -y -loglevel error -ss 0 -i "$TRACK" \
      -af "adelay=${PADMS}|${PADMS}" -t "$DUR" \
      -ac 2 -ar 44100 -c:a pcm_s16le "$TMP/next.wav"
    ffmpeg -y -loglevel error -i "$TMP/loop.wav" -i "$TMP/next.wav" \
      -filter_complex "[0:a][1:a]acrossfade=d=${OVERLAP}:c1=tri:c2=tri,${GAIN_FILTER}afade=t=out:st=${FFADE_ST}:d=${FFADE},apad" \
      -t "$DUR" -c:a aac -b:a 192k "$TMP/music.m4a"
  else
    # apad: if PASSES does not reach the end of the video the tail is silence,
    # not a truncation (the mux uses -shortest, so audio must be full length)
    ffmpeg -y -loglevel error -stream_loop $((PASSES-1)) -i "$TMP/loop.wav" \
      -t "$DUR" -af "${GAIN_FILTER}afade=t=out:st=${FFADE_ST}:d=${FFADE},apad" \
      -c:a aac -b:a 192k "$TMP/music.m4a"
  fi
fi

OUT="${OUT:-${VIDEO%.mp4}-music.mp4}"
ffmpeg -y -loglevel error -i "$VIDEO" -i "$TMP/music.m4a" \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a copy -shortest "$OUT"

echo "wrote $OUT"
ffprobe -v error -show_entries format=duration \
  -show_entries stream=codec_type,codec_name -of default=nw=1 "$OUT"
