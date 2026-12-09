from manim import *
import os
import manimpango

# --- font -------------------------------------------------------------------
FONT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "fonts", "PressStart2P-Regular.ttf"
)
manimpango.register_font(FONT_FILE)
FONT = "Press Start 2P"


class TypeIn(Scene):
    """Minimal centered text type-in animation."""

    TEXT = "hello, world"

    def construct(self):
        line = Text(self.TEXT, font=FONT, font_size=44)

        self.play(AddTextLetterByLetter(line, run_time=2), run_time=2)
        self.wait(0.5)

        cursor = Rectangle(
            width=0.09,
            height=line.height * 1.15,
            fill_color=WHITE,
            fill_opacity=1,
            stroke_width=0,
        )
        cursor.next_to(line, RIGHT, buff=0.12)
        self.play(FadeIn(cursor), run_time=0.1)
        for _ in range(2):
            self.play(cursor.animate.set_opacity(0), run_time=0.4)
            self.play(cursor.animate.set_opacity(1), run_time=0.4)
        self.wait(0.5)
