"""Put a video together: fit every piece to the beat grid, concat, mux.

A project is an ordered list of pieces: rendered type-in scenes, ASCII clips,
animated GIF inserts, generated stills, and a reusable tail (the closing card).
Each piece is fitted so that the cumulative length of the video is an exact
whole number of beats at that piece's tempo:

    want = round(cumulative_beats_after * fps) - round(cumulative_beats_before * fps)

Trimming or padding by at most a frame per piece keeps every join where the
grid says it should be, instead of letting each piece's half-frame error pass
into the next one.
"""

from __future__ import annotations

import hashlib
import importlib.util
import shutil
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import Project
from .pacing import beat_seconds

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def probe_frames(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=nb_frames",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip().splitlines()
    return int(out[0])


def probe_duration(path: Path) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())


def awk_round(x: float) -> int:
    """Round half away from zero (awk's printf %.0f)."""
    return int(x + 0.5)


# --- pieces -----------------------------------------------------------------
@dataclass
class Piece:
    path: Path
    bpm: float
    label: str
    want: int = 0
    tail: bool = False
    source: Path | None = None   # GIF input, when this is a gif piece
    beats: int = 0               # explicit whole-beat length for gif pieces


def _scene_piece(project: Project, name: str, bpm: float) -> Piece:
    return Piece(project.work_dir / f"{name}.mp4", bpm, f"scene:{name}")


def expand(project: Project) -> list[Piece]:
    """Resolve the project's piece list into concrete files."""
    data = project.data["assembly"]
    stills = data.get("stills") or {}
    gif = data.get("gif") or {}
    pieces: list[Piece] = []
    still_index = 0
    gif_index = 0
    for entry in data.get("pieces", []):
        bpm = float(entry.get("bpm", project.data["timing"]["bpm"]))
        if "scene" in entry:
            pieces.append(_scene_piece(project, entry["scene"], bpm))
        elif "file" in entry:
            path = project.rel(entry["file"])
            pieces.append(Piece(path, bpm, path.name, tail=bpm <= 0))
        elif "stills" in entry:
            count = int(stills.get("count", 0))
            for _ in range(count):
                still_index += 1
                out = stills.get("out")
                base = project.rel(out) if out else project.work_dir.parent / "stills"
                path = base / f"{project.slug}-{still_index:02d}.mp4"
                pieces.append(Piece(path, bpm, f"still:{still_index}"))
        elif "gif" in entry:
            gif_index += 1
            beats = int(entry.get("beats", 0))
            if beats <= 0:
                raise ValueError(f"gif piece needs whole beats > 0: {entry!r}")
            if bpm <= 0:
                raise ValueError(f"gif piece needs a positive bpm: {entry!r}")
            source = project.rel(entry["gif"])
            out = gif.get("out")
            base = project.rel(out) if out else project.work_dir.parent / "gifs"
            path = base / f"{project.slug}-gif-{gif_index:02d}.mp4"
            pieces.append(Piece(
                path, bpm, f"gif:{source.name}",
                source=source, beats=beats,
            ))
        else:
            raise ValueError(f"unknown piece entry: {entry!r}")
    return pieces


def fit_plan(project: Project, pieces: list[Piece]) -> float:
    """Compute the wanted frame count for each piece; returns total seconds."""
    fps = float(project.data["project"]["fps"])
    cumulative = 0.0
    for piece in pieces:
        if piece.tail:
            continue
        is_still = piece.label.startswith("still")
        is_gif = piece.label.startswith("gif")
        if is_gif:
            if piece.source is None or not piece.source.exists():
                raise FileNotFoundError(f"missing gif source: {piece.source}")
        elif not is_still and not piece.path.exists():
            raise FileNotFoundError(f"missing piece: {piece.path}")
        beat = beat_seconds(piece.bpm)
        if is_gif:
            pulses = piece.beats
        elif is_still:
            pulses = int(project.data["assembly"]["stills"].get("pulses", 15))
        else:
            cur = probe_frames(piece.path)
            pulses = max(1, awk_round(cur / (fps * beat))) if cur else 0
        before = cumulative
        cumulative += pulses * beat
        piece.want = max(1, awk_round(cumulative * fps) - awk_round(before * fps))
    return cumulative + sum(
        probe_duration(p.path) for p in pieces if p.tail
    )


# --- stills -----------------------------------------------------------------
def render_stills(project: Project, pieces: list[Piece]) -> None:
    """Render the still-image zoom clips at their fitted frame counts."""
    stills = project.data["assembly"].get("stills") or {}
    if not stills:
        return
    images = project.rel(stills["dir"])
    fps = int(project.data["project"]["fps"])
    still_pieces = [p for p in pieces if p.label.startswith("still")]
    for i, piece in enumerate(still_pieces, 1):
        n = piece.want
        last = n - 1
        fade_start = (n - 4) / fps
        piece.path.parent.mkdir(parents=True, exist_ok=True)
        vf = (
            f"scale=1764:992:force_original_aspect_ratio=decrease,format=rgb24,"
            f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"zoompan=z='1+0.088*on/{last}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={n}:s=1920x1080:fps={fps},"
            f"fade=t=in:st=0:d=0.13,fade=t=out:st={fade_start:.4f}:d=0.13"
        )
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-loop", "1",
            "-i", str(images / stills.get("pattern", "{n}.png").format(n=i)),
            "-vf", vf, "-frames:v", str(n), "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", str(piece.path),
        ])
        print(f"  still   {piece.path.name} ({n} frames)")


# --- animated GIFs -----------------------------------------------------------
def render_gifs(project: Project, pieces: list[Piece]) -> None:
    """Render GIF inserts as plain, full-colour animation on the fitted grid.

    The source GIF is looped to fill the piece, scaled to fit the shared
    1764x992 safe box, centred on black and encoded at the project frame rate.
    No browser, textmode grid or ASCII effect is involved.
    """
    gif = project.data["assembly"].get("gif") or {}
    gif_pieces = [p for p in pieces if p.label.startswith("gif")]
    if not gif_pieces:
        return
    fps = int(project.data["project"]["fps"])
    box_w = int(gif.get("max_w", 1764))
    box_h = int(gif.get("max_h", 992))
    fade = float(gif.get("fade", 0.13))
    for piece in gif_pieces:
        if piece.source is None:
            raise ValueError(f"gif piece has no source: {piece.label}")
        n = piece.want
        fades = ""
        if fade > 0:
            fade_s = min(fade, n / (2 * fps))
            fade_start = n / fps - fade_s
            fades = (
                f",fade=t=in:st=0:d={fade_s:.4f}"
                f",fade=t=out:st={fade_start:.4f}:d={fade_s:.4f}"
            )
        graph = (
            f"[0:v]fps={fps},"
            f"scale={box_w}:{box_h}:force_original_aspect_ratio=decrease:"
            f"flags=lanczos,format=rgba[fg];"
            f"color=c=black:s=1920x1080:r={fps}[bg];"
            f"[bg][fg]overlay=x=(W-w)/2:y=(H-h)/2,format=yuv420p{fades}[v]"
        )
        piece.path.parent.mkdir(parents=True, exist_ok=True)
        run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(piece.source),
            "-filter_complex", graph, "-map", "[v]",
            "-frames:v", str(n), "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", str(fps), str(piece.path),
        ])
        print(f"  gif     {piece.path.name} ({n} frames)")


# --- render the type-in scenes ----------------------------------------------
def manim_command() -> str:
    """MANIM env var, then PATH, then the interpreter's own bin directory."""
    configured = os.environ.get("MANIM")
    if configured:
        return configured
    found = shutil.which("manim")
    if found:
        return found
    candidate = Path(sys.executable).with_name("manim")
    return str(candidate) if candidate.exists() else "manim"


def load_scene_module(project: Project):
    spec = importlib.util.spec_from_file_location(
        project.scene_path.stem, project.scene_path
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[project.scene_path.stem] = mod
    spec.loader.exec_module(mod)
    return mod


def _stamp(project: Project, mod, scene: str) -> str:
    if hasattr(mod, "piece_key"):
        key = mod.piece_key(scene)
    else:
        key = json.dumps(project.data["text"], sort_keys=True) + json.dumps(
            project.data["timing"], sort_keys=True
        )
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def render_scenes(project: Project, force: bool = False) -> None:
    scenes = project.scenes
    if not scenes:
        return
    project.work_dir.mkdir(parents=True, exist_ok=True)
    mod = load_scene_module(project)
    manim = manim_command()
    scene_file = project.scene_path
    for name in scenes:
        stamp_path = project.work_dir / f".{name}.stamp"
        out = project.work_dir / f"{name}.mp4"
        stamp = _stamp(project, mod, name)
        fresh = (
            out.exists()
            and stamp_path.exists()
            and stamp_path.read_text().strip() == stamp
            and out.stat().st_mtime >= scene_file.stat().st_mtime
        )
        if fresh and not force:
            print(f"  keep    {name}")
            continue
        print(f"  render  {name}")
        cmd = [manim, str(scene_file), name]
        if force:
            cmd.append("--disable_caching")
        run(cmd, cwd=project.root)
        stamp_path.write_text(stamp)


# --- fitting and concat ------------------------------------------------------
def fit_pieces(project: Project, pieces: list[Piece], out_dir: Path) -> Path:
    fps = int(project.data["project"]["fps"])
    fit_dir = out_dir / "fit"
    fit_dir.mkdir(parents=True, exist_ok=True)
    listing = out_dir / "pieces.txt"
    lines = []
    n = 0
    for piece in pieces:
        n += 1
        if piece.tail:
            src = piece.path
        else:
            cur = probe_frames(piece.path)
            want = piece.want
            src = piece.path
            if want != cur:
                fitted = fit_dir / f"{n:02d}.mp4"
                if cur > want:
                    vf = f"trim=end_frame={want},setpts=PTS-STARTPTS"
                else:
                    # tpad's stop_duration can undershoot by a frame or two;
                    # pad slightly long and let -frames:v cap the result.
                    extra = (want - cur + 2) / fps
                    vf = f"tpad=stop_mode=clone:stop_duration={extra:.4f}"
                print(f"  fit     {piece.path.name} {cur} -> {want} frames")
                run([
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(piece.path),
                    "-vf", vf, "-frames:v", str(want), "-an",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(fitted),
                ])
                src = fitted
        lines.append(f"file '{src.resolve()}'")
    listing.write_text("\n".join(lines) + "\n")

    master = project.master
    master.parent.mkdir(parents=True, exist_ok=True)
    print("  concat")
    copy_ok = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(listing), "-c", "copy", str(master)],
        capture_output=True,
    ).returncode == 0
    if not copy_ok:
        print("  (stream mismatch, re-encoding)")
        run([
            "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", str(listing), "-c:v", "libx264", "-preset", "medium",
            "-crf", "18", "-pix_fmt", "yuv420p", "-an", str(master),
        ])
    return master


def build(project: Project, force: bool = False, skip_scenes: bool = False) -> Path:
    """Render, fit, concat and (optionally) mux the whole project."""
    print(f"project {project.slug} | {project.title}")
    if not skip_scenes:
        render_scenes(project, force=force)
    pieces = expand(project)
    clashes = [p for p in pieces if p.path.resolve() == project.master.resolve()]
    if clashes:
        raise ValueError(
            f"{project.slug}: master path is also an input piece ({clashes[0].path}); "
            "move [assembly] master outside [render] scene_dir"
        )
    fit_plan(project, pieces)
    render_stills(project, pieces)
    render_gifs(project, pieces)
    out_dir = project.master.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    master = fit_pieces(project, pieces, out_dir)
    dur = probe_duration(master)
    frames_n = probe_frames(master)
    print(f"  master  {master}  {dur:.2f}s  {frames_n} frames")
    return master
