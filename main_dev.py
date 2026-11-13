"""Standalone dev launcher for Part 3.

python main_dev.py [--scene N] [--overlay] [--debug-audio] [--demo] [--presenter] [--windowed W H]
--demo = the placeholder flow plays itself (what tools/record.py captures).
All in-game keys: docs/HOTKEYS.md
"""
import argparse
import sys
import pyglet

pyglet.options["audio"] = ("directsound", "openal", "silent")   # same preference order as the group's main.py

import arcade  # noqa: E402
from part3 import config as C  # noqa: E402
from part3.flow import Flow  # noqa: E402


def work_area():
    """Free desktop area (x, y, w, h) in pixels, top-left origin: the screen minus the Windows taskbar.
    Off Windows (or if the call fails) it is the whole screen."""
    scr = pyglet.display.get_display().get_default_screen()
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):   # SPI_GETWORKAREA
                return r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            pass
    return scr.x, scr.y, scr.width, scr.height


def fit_size(fraction=C.WINDOW_FIT):
    """Largest 16:9 window that fits `fraction` of the free desktop area, title bar included
    (laptops are smaller than 1920x1080, and the taskbar must not hide the bottom of the game)."""
    _, _, aw, ah = work_area()
    w = min(aw * fraction, (ah - C.WINDOW_TITLEBAR) * fraction * 16 / 9)
    return int(w) // 16 * 16, int(w) // 16 * 9


def center_window(window):
    """Put the window in the middle of the free desktop area (Windows otherwise places it low and
    the bottom of the game can end up behind the taskbar)."""
    ax, ay, aw, ah = work_area()
    w, h = window.get_size()
    window.set_location(ax + max(0, (aw - w) // 2), ay + C.WINDOW_TITLEBAR + max(0, (ah - C.WINDOW_TITLEBAR - h) // 2))


def build(scene=1, overlay=False, debug_audio=False, demo=False, size=None, visible=True, presenter=False):
    size = size or fit_size()
    window = arcade.Window(size[0], size[1], C.SCENE_TITLES[scene] + " - Part 3 dev", update_rate=1 / C.FPS,
                           draw_rate=1 / C.FPS, vsync=False, visible=visible, resizable=True)
    try:
        center_window(window)
    except Exception:                       # never let window placement stop the game from starting
        pass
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
                    help="demo mode on from the start (same as pressing F8): DEMO tag, F9 safe mode, F10 fail")
    ap.add_argument("--windowed", nargs=2, type=int, metavar=("W", "H"), default=None,
                    help="window size; default = fits your screen. In game: F6/F7 smaller/bigger, F11 fullscreen; any size is letterboxed 16:9")
    a = ap.parse_args()
    build(a.scene, a.overlay, a.debug_audio, a.demo, tuple(a.windowed) if a.windowed else None, presenter=a.presenter)
    arcade.run()


if __name__ == "__main__":
    sys.exit(main())
