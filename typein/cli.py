"""``python -m typein`` -- the command-line front door.

    typein new projects/my-essay
    typein check projects/my-essay
    typein render projects/my-essay
    typein audio projects/my-essay
    typein chapters projects/my-essay

Run from the repository root (or pass ``--root``).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _project(args, *, text=True):
    from .config import load

    project = load(Path(args.project), root=args.root)
    if text:
        project.apply_text_overrides()
    return project


def cmd_new(args) -> int:
    from .config import new

    path = new(Path(args.project), title=args.title)
    print(f"created {path}")
    print("next: edit script.txt and project.toml, then `typein check`")
    return 0


def cmd_check(args) -> int:
    from .text import build_screens, hilite_spans, load_script, screen_stats
    from .board import CUE_IMPLS, cue_key, load_cue_items

    project = _project(args)
    items = load_script(project.script)
    texts = [value for kind, value in items if kind == "text"]
    cues = [value for kind, value in items if kind == "cue"]
    phrase = project.data["text"]["highlight"]
    screens = build_screens(texts, phrase=phrase)
    stats = screen_stats(screens)

    highlighted = sum(1 for line in texts if hilite_spans(line, phrase))
    print(f"{project.slug}: {project.title}")
    print(f"  script      {project.script}")
    print(f"  screens     {stats['screens']}  (rows max {stats['rows_max']}, "
          f"scaled {stats['scaled']}, max width {stats['max_w']:.2f})")
    if phrase:
        print(f"  highlighted {highlighted} screen(s) contain {phrase!r}")
    else:
        print("  highlighted no phrase configured")
    ok = stats["scaled"] == 0 and stats["rows_max"] <= 4

    if project.data["render"].get("cue"):
        from .assembly import load_scene_module

        load_scene_module(project)  # registers the project's cues
        cue_items = load_cue_items(project.script)
        missing = [
            i["cue"] for i in cue_items
            if i["type"] == "cue" and cue_key(i["cue"]) not in CUE_IMPLS
        ]
        print(f"  cues        {len(cue_items)} segments, {len(missing)} missing")
        for c in missing:
            print(f"    MISSING  {c[:100]}")
        ok = ok and not missing

    if cues and not project.data["render"].get("cue"):
        print(f"  inserts     {len(cues)} (resolved by the project's scene)")
        for c in cues:
            print(f"    insert   {c}")

    if not project.master.exists():
        print(f"  master      not rendered yet")
    else:
        size = project.master.stat().st_size / 1e6
        print(f"  master      {project.master} ({size:.0f} MB)")

    if not ok:
        print("FAIL: shorten the text or fix the cues above")
    return 0 if ok else 1


def cmd_render(args) -> int:
    from . import assembly, audio

    project = _project(args)
    master = assembly.build(project, force=args.force, skip_scenes=args.concat)
    if args.no_audio:
        return 0
    if not project.data["audio"].get("track"):
        print("  audio   no [audio] track configured; silent master only")
        return 0
    out = audio.mux(project, master)
    print(f"  final   {out}")
    return 0


def cmd_audio(args) -> int:
    from . import audio

    project = _project(args, text=False)
    out = audio.mux(project)
    print(f"  final   {out}")
    return 0


def cmd_chapters(args) -> int:
    project = _project(args, text=False)
    sys.path.insert(0, str(ROOT / "tools"))
    import youtube_description as yd  # noqa: E402

    video = project.master
    music = video.with_name(video.stem + "-music.mp4")
    if music.exists():
        video = music
    chapters = project.dir / "chapters.txt"
    beat = 60.0 / float(project.data["timing"]["bpm"])
    yd.main(str(video), str(project.script), str(chapters), beat=beat)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="typein", description="Programmable type-in video essays."
    )
    parser.add_argument("--root", default=str(Path.cwd()),
                        help="repository root (default: cwd)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new", help="scaffold a new project")
    p.add_argument("project")
    p.add_argument("--title")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("check", help="validate the script before rendering")
    p.add_argument("project")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("render", help="render, fit, concat and mux")
    p.add_argument("project")
    p.add_argument("--force", action="store_true", help="re-render scenes even if fresh")
    p.add_argument("--concat", action="store_true",
                   help="skip the Manim step (pieces already rendered)")
    p.add_argument("--no-audio", action="store_true")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("audio", help="mux (or re-mux) the music bed only")
    p.add_argument("project")
    p.set_defaults(func=cmd_audio)

    p = sub.add_parser("chapters", help="write YouTube chapter timestamps")
    p.add_argument("project")
    p.set_defaults(func=cmd_chapters)

    args = parser.parse_args(argv)
    os.chdir(args.root)
    return args.func(args)
