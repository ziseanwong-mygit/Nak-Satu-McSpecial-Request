"""Headless S3 simulation: the demo bot plays the scene without rendering; prints the event log.
python tests/s3_sim.py [seconds]"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
from main_dev import build
from part3 import config as C

window, flow = build(3, demo=True, size=(640, 360))
flow.audio.master = 0.0
view = window.current_view
dt = 1 / 30
seen = set()
for i in range(int(float(sys.argv[1]) * 30 if len(sys.argv) > 1 else 3600)):
    view = window.current_view
    view.on_update(dt)
    if hasattr(view, "state"):
        for f in view.floaters:
            k = (f["text"], round(f["x"]), int(view.time))
            if f["t"] < 0.05 and k not in seen:
                seen.add(k); print(f"{view.time:6.1f}s  {f['text']}")
        if view.state == "end" and "end" not in seen:
            seen.add("end"); print(f"{view.time:6.1f}s  END win={view.win} mistakes={view.mistakes} left={view.shift_left:.0f}")
            break
    if type(view).__name__ not in ("KitchenScene",):
        print("left scene ->", type(view).__name__); break
