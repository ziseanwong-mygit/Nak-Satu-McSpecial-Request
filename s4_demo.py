"""
Runs Scene 4 on its own (no need to play through scenes 1-3 first).

    python s4_demo.py            dining scene -> QTE -> fight -> result   (the real flow)
    python s4_demo.py fight      jump straight into the fight
    python s4_demo.py fight half fight, starting at half health (as after a failed QTE)
    python s4_demo.py vs         the VS transition (add "half" for the handicap note)
    python s4_demo.py win        the win screen
    python s4_demo.py lose       the game-over screen

To hook it into the game, scene 3 only has to end with:
    from dining_scene import DiningView
    self.window.show_view(DiningView())
"""

import sys

import pyglet

if sys.platform == "win32":
    pyglet.options["audio"] = ("directsound", "xaudio2", "openal", "silent")

import arcade

from constants import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE
from main import GameWindow


def main():
    args = sys.argv[1:]
    window = GameWindow(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, fullscreen="--window" not in args)
    which = args[0] if args and not args[0].startswith("--") else "dining"
    if which == "vs":
        from vs_scene import VsView
        window.show_view(VsView(handicap="half" in args))
    elif which == "fight":
        from fight_scene import FightView
        window.show_view(FightView(handicap="half" in args))
    elif which == "win":
        from result_scene import WinView
        window.show_view(WinView())
    elif which == "lose":
        from result_scene import FightOverView
        window.show_view(FightOverView("hp"))
    else:
        from dining_scene import DiningView
        window.show_view(DiningView())
    arcade.run()


if __name__ == "__main__":
    main()
