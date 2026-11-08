"""Standalone dev launcher for Part 3.

python main_dev.py [--scene N] [--overlay] [--debug-audio] [--demo] [--windowed W H]
--demo = the placeholder flow plays itself (what tools/record.py captures).
"""
import argparse
import sys
import pyglet

pyglet.options["audio"] = ("directsound", "openal", "silent")   # same preference order as the group's main.py

import arcade  # noqa: E402
from part3 import config as C  # noqa: E402
from part3.flow import Flow  # noqa: E402


def build(scene=1, overlay=False, debug_audio=False, demo=False, size=(1280, 720), visible=True):
    window = arcade.Window(size[0], size[1], C.SCENE_TITLES[scene] + " - Part 3 dev", update_rate=1 / C.FPS,
                           draw_rate=1 / C.FPS, vsync=False, visible=visible)
    flow = Flow(window, demo=demo, overlay=overlay, debug_audio=debug_audio)
    flow.start(scene)
    return window, flow


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--overlay", action="store_true")
    ap.add_argument("--debug-audio", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--windowed", nargs=2, type=int, metavar=("W", "H"), default=(1280, 720))
    a = ap.parse_args()
    build(a.scene, a.overlay, a.debug_audio, a.demo, tuple(a.windowed))
    arcade.run()


if __name__ == "__main__":
    sys.exit(main())
