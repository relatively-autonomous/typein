"""The two scene bases.

``TypeInScene``
    The straight type-in essay: one screen per script line, typed at a fixed
    character rate, cut on the beat grid.  Used by the Legal Semantics and
    Faith in a Box projects.

``CueScene``
    The same type-in screens, but with ``{{ diagram cue }}`` segments between
    them; each cue is resolved by its normalised prose to a registered
    implementation.  Used by the Demo2 project.

Project scene modules subclass these and set the class attributes from their
``project.toml``.
"""

from __future__ import annotations

import math
import os

from manim import *

from . import style
from .board import CUE_FADE, CUE_HOLD, CUE_IMPLS, cue_key, load_cue_items, set_phrase
from .pacing import next_cut
from .style import BLACK, FPS, frames
from .text import DEFAULT_PHRASE, build_screen, build_screens, load_lines


class TypeInScene(Scene):
    """One script line per screen, typed and cut on the beat grid."""

    LINES: list[str] = []
    PHRASE: str = DEFAULT_PHRASE
    HILITE = None            # None -> style.HILITE
    THOUGHT = None           # None -> no aside colouring
    BPM: float = 95.0
    MIN_HOLD: float = 0.90
    SNAP_FRAMES: bool = False
    LAST_TARGET: int | None = None
    END_WITH_CURSOR_FADE: bool = True

    def construct(self):
        self.camera.background_color = BLACK
        lines = list(self.LINES)
        offset = int(os.environ.get("OFFSET", "0"))
        limit = int(os.environ.get("LIMIT", "0"))
        if offset:
            lines = lines[offset:]
        if limit:
            lines = lines[:limit]

        screens = build_screens(
            lines,
            phrase=self.PHRASE,
            hilite=self.HILITE if self.HILITE is not None else style.HILITE,
            thought=self.THOUGHT,
            font=style.FONT,
            font_size=style.FONT_SIZE,
            max_w=style.MAX_W,
            max_h=style.MAX_H,
            row_buff=style.ROW_BUFF,
        )

        fade = frames(style.FADE_OUT) if self.SNAP_FRAMES else style.FADE_OUT
        min_wait = 1.0 / FPS if self.SNAP_FRAMES else 0.05
        beat = 60.0 / self.BPM

        state = {"row": None, "tracker": None, "scale": 1.0}
        cursor = style.make_cursor(style.FONT, style.FONT_SIZE)
        cell_w = cursor.width
        cell_h = cursor.height

        def cursor_update(m, dt):
            row, tracker = state["row"], state["tracker"]
            if row is None or tracker is None:
                m.set_opacity(0)
                return
            k = int(round(tracker.get_value()))
            scale = state["scale"]
            w, h = cell_w * scale, cell_h * scale
            if k <= 0:
                x = row[:1].get_left()[0] - w / 2
            else:
                x = row[:k].get_right()[0] + w / 2
            m.set_width(w)
            m.set_height(h)
            m.move_to([x, row.get_center()[1], 0])
            m.set_opacity(1.0 if int(self.time / 0.5) % 2 == 0 else 0.0)

        cursor.add_updater(cursor_update)
        self.add(cursor)

        for rows, group, scale in screens:
            group.set_opacity(0)
            self.add(group)
            state["scale"] = scale

            for row, text in zip(group, rows):
                tracker = ValueTracker(0)
                state["row"], state["tracker"] = row, tracker

                def reveal(m, tracker=tracker):
                    limit = int(round(tracker.get_value()))
                    for i, glyph in enumerate(m):
                        glyph.set_opacity(1.0 if i < limit else 0.0)

                row.add_updater(reveal)
                run_time = len(text) / style.CPS
                if self.SNAP_FRAMES:
                    run_time = frames(run_time)
                self.play(
                    tracker.animate.set_value(len(text)),
                    run_time=run_time,
                    rate_func=linear,
                )
                row.clear_updaters()
                row.set_opacity(1)

            now = self.time
            if self.LAST_TARGET is not None and group is screens[-1][1]:
                target = self.LAST_TARGET * beat
            else:
                target = next_cut(now, beat, fade, self.MIN_HOLD)
            if self.SNAP_FRAMES:
                target = frames(target)
            self.wait(max(min_wait, target - fade - now))
            state["row"] = None          # cursor off during the fade
            self.play(group.animate.set_opacity(0), run_time=fade)
            self.remove(group)

        if self.END_WITH_CURSOR_FADE:
            self.play(FadeOut(cursor), run_time=0.2)
        else:
            # the piece must end exactly on its last beat
            self.remove(cursor)


class CueScene(Scene):
    """Type-in screens with registered diagram cues between them."""

    script_path: str = ""
    BPM: float = 95.0
    MIN_HOLD: float = 0.90
    PHRASE: str = DEFAULT_PHRASE
    HILITE = None

    def construct(self):
        self.camera.background_color = BLACK
        if not self.script_path:
            raise RuntimeError("CueScene needs script_path")
        set_phrase(self.PHRASE)
        beat = 60.0 / self.BPM

        chars = style.max_chars(style.MAX_W, style.FONT, style.FONT_SIZE)

        items = load_cue_items(self.script_path)
        cues = [i for i in items if i["type"] == "cue"]
        print(f"project: {len(items)} segments, {len(cues)} cue(s)")
        for i, c in enumerate(cues, 1):
            key = cue_key(c["cue"])
            mark = "ok" if key in CUE_IMPLS else "MISSING"
            print(f"  cue {i} [{mark}]: {c['cue'][:70]}")

        state = {
            "row": None,
            "tracker": None,
            "scale": 1.0,
            "typing": False,
            "alpha": ValueTracker(1.0),
            "beat": 0,
            "seg_start": 0.0,
        }
        scene = self

        cursor = Rectangle(
            width=style.char_width(style.FONT, style.FONT_SIZE) * 0.82,
            height=style.FONT_SIZE * 0.0125,
            stroke_width=0,
            fill_color=WHITE,
            fill_opacity=1,
        )
        cursor.set_z_index(10)

        # dt matters: Manim classifies updaters without it as non-time-based
        # and freezes them during Scene.wait(), which would stop the blink.
        def cursor_update(m, dt):
            row, tracker = state["row"], state["tracker"]
            if row is None or tracker is None or state["alpha"].get_value() <= 0:
                m.set_opacity(0)
                return
            k = int(round(tracker.get_value()))
            scale = state["scale"]
            gap = style.GAP * scale
            half = m.width / 2
            if k <= 0:
                x = row[:1].get_left()[0] - gap - half
            else:
                x = row[:k].get_right()[0] + gap + half
            m.set_x(x)
            m.set_y(row.get_center()[1])
            on = 1.0
            if not state["typing"]:
                on = 1.0 if (scene.time % beat) < beat / 2 else 0.0
            m.set_opacity(state["alpha"].get_value() * on)

        cursor.add_updater(cursor_update)
        self.add(cursor)

        for idx, item in enumerate(items):
            if item["type"] == "text":
                self.play_text(item["text"], chars, state)
            else:
                keep = idx + 1 < len(items) and items[idx + 1]["type"] == "cue"
                self.play_cue(item, state, keep=keep)

        cursor.clear_updaters()
        self.play(FadeOut(cursor), run_time=0.2)

    def play_text(self, line: str, max_chars: int, state):
        state["seg_start"] = self.time
        hilite = self.HILITE if self.HILITE is not None else style.HILITE
        rows, group, scale = build_screen(
            line, max_chars, self.PHRASE, hilite,
            font=style.FONT, font_size=style.FONT_SIZE,
            max_w=style.MAX_W, max_h=style.MAX_H, row_buff=style.ROW_BUFF,
        )
        state["scale"] = scale
        state["row"] = None
        state["typing"] = False
        state["alpha"].set_value(0)
        group.set_opacity(0)
        self.add(group)

        for n, (row, text) in enumerate(zip(group, rows)):
            tracker = ValueTracker(0)
            state["row"], state["tracker"] = row, tracker
            state["typing"] = True
            if n == 0:
                state["alpha"].set_value(1.0)

            def reveal(m, tracker=tracker):
                limit = int(round(tracker.get_value()))
                for i, glyph in enumerate(m):
                    glyph.set_opacity(1.0 if i < limit else 0.0)

            row.add_updater(reveal)
            self.play(
                tracker.animate.set_value(len(text)),
                run_time=len(text) / style.CPS,
                rate_func=linear,
            )
            row.clear_updaters()
            row.set_opacity(1)

        state["typing"] = False
        beat = 60.0 / self.BPM
        elapsed = self.time - state["seg_start"]
        need = elapsed + style.FADE_OUT + self.MIN_HOLD
        hold_beats = max(1, math.ceil(need / beat - 1e-9))
        target_beat = state["beat"] + hold_beats
        target = target_beat * beat
        self.wait(max(0.05, target - style.FADE_OUT - self.time))
        self.play(
            group.animate.set_opacity(0),
            state["alpha"].animate.set_value(0),
            run_time=style.FADE_OUT,
        )
        self.remove(group)
        state["row"] = None
        state["beat"] = target_beat

    def play_cue(self, item, state, keep=False):
        key = cue_key(item["cue"])
        fn = CUE_IMPLS.get(key)
        if fn is None:
            raise RuntimeError(f"no implementation for cue: {item['cue']!r}")

        state["row"] = None
        state["typing"] = False
        state["alpha"].set_value(0)
        state["active_group"] = None
        state["remove_list"] = None

        fn(self, state)
        group = state.get("active_group")
        beat = 60.0 / self.BPM

        # Finish the cue on a beat, but never cut away sooner than CUE_HOLD
        # after the last animation lands.
        target_beat = max(
            state["beat"] + item["beats"],
            math.ceil((self.time + CUE_HOLD + CUE_FADE) / beat),
        )
        target = target_beat * beat

        wait = target - CUE_FADE - self.time
        if wait < 0.05:
            print(f"warning: cue overran by {-wait:.3f}s: {item['cue'][:60]}")
            wait = 0.05
        self.wait(wait)

        if group is not None and not keep:
            for m in group.get_family():
                m.clear_updaters()
            self.play(group.animate.set_opacity(0), run_time=CUE_FADE)
            to_remove = state.get("remove_list") or [group]
            self.remove(*to_remove)
            group.set_opacity(0)

        state["beat"] = target_beat
