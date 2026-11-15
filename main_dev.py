"""Standalone dev launcher for Part 3.

python main_dev.py [--scene N] [--demo] [--presenter] [--windowed W H]
--demo = the self-playing bot is on from the start (same bot as F8).
Keys: M mute, -/+ volume, Ctrl+F1..F7 jump to S1..S6/finale, F8 demo mode (then F9 safe mode, F10 fail),
F6/F7 window size, F11 fullscreen, Esc leave fullscreen.
"""
import argparse
import sys
import pyglet

pyglet.options["audio"] = ("directsound", "openal", "silent")   # same preference order as the group's main.py

import arcade  # noqa: E402
from part3 import config as C  # noqa: E402
from part3.flow import Flow  # noqa: E402
from part3.core.winfit import fit_size, center_window  # noqa: E402,F401  (window size = same as after Esc)


def build(scene=1, demo=False, size=None, visible=True, presenter=False):
    size = size or fit_size()
    window = arcade.Window(size[0], size[1], C.SCENE_TITLES[scene] + " - Part 3 dev", update_rate=1 / C.FPS,
                           draw_rate=1 / C.FPS, vsync=False, visible=visible, resizable=True)
    try:
        center_window(window)
    except Exception:                       # never let window placement stop the game from starting
        pass
    flow = Flow(window, demo=demo, presenter=presenter)
    flow.start(scene)
    return window, flow


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--presenter", action="store_true",
                    help="demo mode on from the start (same as pressing F8): DEMO tag, F9 safe mode, F10 fail")
    ap.add_argument("--windowed", nargs=2, type=int, metavar=("W", "H"), default=None,
                    help="window size; default = fits your screen. In game: F6/F7 smaller/bigger, F11 fullscreen; any size is letterboxed 16:9")
    a = ap.parse_args()
    build(a.scene, a.demo, tuple(a.windowed) if a.windowed else None, presenter=a.presenter)
    try:
        arcade.run()
    except KeyboardInterrupt:               # Ctrl+C in the terminal: quit quietly, no traceback
        print("Closed (Ctrl+C).")
        try:
            arcade.close_window()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
