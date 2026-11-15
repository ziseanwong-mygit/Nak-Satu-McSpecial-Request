"""
Scene 4 Standalone Runner & Testing Harness.

Usage:
    python -m part4.demo            dining scene -> QTE -> fight -> result   (the real flow)
    python -m part4.demo fight      jump straight into the fight
    python -m part4.demo fight half fight, starting at half health (as after a failed QTE)
    python -m part4.demo vs         the VS transition (add "half" for the handicap note)
    python -m part4.demo win        the win screen
    python -m part4.demo lose       the game-over screen
    python -m part4.demo ending     the ending cutscene video

Flags:
    --window                        run in a window instead of fullscreen
"""

import sys
import pyglet

if sys.platform == "win32":
    pyglet.options["audio"] = ("directsound", "xaudio2", "openal", "silent")

import arcade

from constants import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE
from .common import fit_size, center_window


class DemoWindow(arcade.Window):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.camera = arcade.Camera2D(
            projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
            position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
        )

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
    args = [a.lower() for a in sys.argv[1:]]
    fullscreen = "--window" not in args
    size = (SCREEN_WIDTH, SCREEN_HEIGHT) if fullscreen else fit_size()
    window = DemoWindow(size[0], size[1], SCREEN_TITLE + " - Part 4", fullscreen=fullscreen, resizable=True)
    if not fullscreen:
        center_window(window)

    which = args[0] if args and not args[0].startswith("--") else "dining"
    if which == "vs":
        from .transition import VsView
        r = 2 if any(x in args for x in ("2", "r2", "round2", "final")) else 1
        window.show_view(VsView(handicap="half" in args, round_num=r))
    elif which == "fight":
        from .fight import FightView
        window.show_view(FightView(handicap="half" in args))
    elif which == "win":
        from .result import WinView
        window.show_view(WinView())
    elif which == "lose":
        from .result import FightOverView
        window.show_view(FightOverView("hp"))
    elif which in ("ending", "end", "cutscene"):
        from .result import EndingCutsceneView
        window.show_view(EndingCutsceneView())
    else:
        from .dining import DiningView
        window.show_view(DiningView())

    arcade.run()


if __name__ == "__main__":
    main()
