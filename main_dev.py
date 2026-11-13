"""Standalone dev launcher for Part 3.

python main_dev.py [--scene N] [--overlay] [--debug-audio] [--demo] [--presenter] [--windowed W H]
--demo = the placeholder flow plays itself (what tools/record.py captures).
"""
import argparse
import sys
import pyglet

pyglet.options["audio"] = ("directsound", "openal", "silent")   # same preference order as the group's main.py

import arcade  # noqa: E402
from part3 import config as C  # noqa: E402
from part3.flow import Flow  # noqa: E402


def fit_size(fraction=0.85):
    """Largest 16:9 window that fits `fraction` of the screen (laptops are smaller than 1920x1080)."""
    scr = pyglet.display.get_display().get_default_screen()
    w = min(scr.width * fraction, scr.height * fraction * 16 / 9)
    return int(w) // 16 * 16, int(w) // 16 * 9


def build(scene=1, overlay=False, debug_audio=False, demo=False, size=None, visible=True, presenter=False):
    size = size or fit_size()
    window = arcade.Window(size[0], size[1], C.SCENE_TITLES[scene] + " - Part 3 dev", update_rate=1 / C.FPS,
                           draw_rate=1 / C.FPS, vsync=False, visible=visible, resizable=True)
    flow = Flow(window, demo=demo, overlay=overlay, debug_audio=debug_audio, presenter=presenter)
    flow.start(scene)
    return window, flow


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--overlay", action="store_true")
    ap.add_argument("--debug-audio", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--presenter", action="store_true",
                    help="live-demo keys on from the start (same as pressing F8): F1-F7 scenes, F9 safe mode, F10 fail")
    ap.add_argument("--windowed", nargs=2, type=int, metavar=("W", "H"), default=None,
                    help="window size; default = fits your screen. In game: F6/F7 smaller/bigger, F11 fullscreen")
    a = ap.parse_args()
    build(a.scene, a.overlay, a.debug_audio, a.demo, tuple(a.windowed) if a.windowed else None, presenter=a.presenter)
    arcade.run()


if __name__ == "__main__":
    sys.exit(main())
