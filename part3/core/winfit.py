"""Window size helpers: the first window (main_dev) and the size we return to after leaving
fullscreen (Esc / F11) are the same: WINDOW_FIT of the free desktop area, centred."""
import sys
import pyglet
from .. import config as C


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


def fit_size(fraction=None):
    """Largest 16:9 window that fits `fraction` of the free desktop area, title bar included."""
    fraction = C.WINDOW_FIT if fraction is None else fraction
    _, _, aw, ah = work_area()
    w = min(aw * fraction, (ah - C.WINDOW_TITLEBAR) * fraction * 16 / 9)
    return int(w) // 16 * 16, int(w) // 16 * 9


def center_window(window):
    """Put the window in the middle of the free desktop area."""
    ax, ay, aw, ah = work_area()
    w, h = window.get_size()
    window.set_location(ax + max(0, (aw - w) // 2), ay + C.WINDOW_TITLEBAR + max(0, (ah - C.WINDOW_TITLEBAR - h) // 2))


def leave_fullscreen(window):
    """Back to windowed mode at the starting size (not the full 1920x1080), centred."""
    window.set_fullscreen(False)
    try:
        window.set_size(*fit_size())
        center_window(window)
    except Exception:                       # window placement must never crash the game
        pass
