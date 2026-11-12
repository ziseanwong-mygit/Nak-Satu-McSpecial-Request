"""Headless S4 + finale simulation: demo mode plays S4 (tone = config or argv[1]) then S5..S6 are skipped
straight to the finale; prints state changes; saves screenshots to build/s4fin_*.png.
python tests/s4fin_sim.py [tone]     (0 polite, 1 cheeky, 2 dramatic)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
if len(sys.argv) > 1:
    C.S4_BOT_TONE = int(sys.argv[1])
from part3.state import S
from main_dev import build

OUT = pathlib.Path(__file__).resolve().parent.parent / "build"
OUT.mkdir(exist_ok=True)
SHOTS = sys.argv[2:] != ["noshots"]


def run(start, stop_view, seconds=90, stars=None):
    window, flow = build(start, demo=True, size=(960, 540))
    S.stars.update(stars or {})
    flow.audio.master = 0.0
    dt, last, shot = 1 / 60, None, 0
    for i in range(int(60 * seconds)):
        view = window.current_view
        view.on_update(dt)
        if i % 10 == 0:
            view.on_draw()
        name = type(view).__name__
        st = getattr(view, "state", "-")
        if (name, st) != last:
            last = (name, st)
            print(f"{i * dt:6.1f}s  {name}:{st}  hype={S.hype:.0f} choices={S.choices} stars={S.stars}")
        if SHOTS and i % 60 == 30 and name != stop_view:
            view.on_draw()
            arcade.get_image().save(OUT / f"s4fin_{start}_{shot:02d}.png")
            shot += 1
        if name == stop_view:
            print(f"reached {stop_view} OK")
            window.close()
            return
    print("TIMEOUT"); sys.exit(1)


run(4, "TrayRunScene")
run(7, "HandoffPlaceholder", stars={3: 3, 5: 2, 6: 3})
