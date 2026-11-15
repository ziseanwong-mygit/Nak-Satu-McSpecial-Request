"""
ISE Dining NSMR - game entry point.
The game is laid out for 1920x1080 and starts fullscreen; the scenes scale to the screen with a
camera (black bars if the monitor is not 16:9).
"""

import sys

import pyglet

if sys.platform == "win32":
    pyglet.options["audio"] = ("directsound", "xaudio2", "openal", "silent")

import arcade

from constants import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE
from part1.cutscene import IntroView


class GameWindow(arcade.Window):
    """Keeps the 16:9 game area centred (black bars) whatever the window or monitor shape."""

    def _fit_camera(self):
        cam = getattr(self.current_view, "camera", None)
        if cam is not None:
            cam.match_window(viewport=True, projection=False, scissor=True, aspect=SCREEN_WIDTH / SCREEN_HEIGHT)

    def on_resize(self, width: int, height: int):
        super().on_resize(width, height)
        self._fit_camera()

    def show_view(self, new_view):
        super().show_view(new_view)
        self._fit_camera()


def main():
    window = GameWindow(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, fullscreen=True)
    window.show_view(IntroView())
    arcade.run()


if __name__ == "__main__":
    main()
