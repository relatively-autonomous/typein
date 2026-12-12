"""The music bed: loop (or splice) the track and mux it onto the master.

The actual ffmpeg graph lives in ``build_audio.sh`` -- the loop length, the
phase pad and the crossfade overlap all have to be exact, and that script is
the tested implementation.  This module is the typed front door: it reads the
``[audio]`` table from a project and passes the same values as environment
variables.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .config import Project

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "build_audio.sh"


def mux(project: Project, video: Path | None = None, out: Path | None = None) -> Path:
    video = Path(video or project.master)
    if not video.exists():
        raise FileNotFoundError(video)
    a = project.audio_kwargs()
    if not a["track"]:
        raise ValueError(f"{project.slug}: [audio] track is empty")
    env = dict(os.environ)
    env.update({
        "BPM": str(a["bpm"]),
        "BEATS": str(a["beats"]),
        "TRACK": a["track"],
        "FADE": str(a["fade"]),
        "GAIN": str(a["gain"]),
        "PADMS": str(a["padms"]),
        "PASSES": str(a["passes"]) if a["passes"] else "",
        "OVERLAP": str(a["overlap"]),
        "SPLIT": "" if not a["split"] else str(a["split"]),
        "TRACK_B": a["track_b"],
        "PADMS_B": str(a["padms_b"]),
    })
    cmd = ["bash", str(SCRIPT), str(video)]
    if out is not None:
        env["OUT"] = str(out)
    subprocess.run(cmd, check=True, env=env, cwd=project.root)
    if out is not None:
        return Path(out)
    return video.with_name(video.stem + "-music.mp4")
