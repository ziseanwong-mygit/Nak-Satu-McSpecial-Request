"""Headless S1 + S2 simulation: demo mode plays both story scenes; prints state changes until S3 starts.
python tests/s1s2_sim.py [choice]      (choice for S2: 0 run, 1 pretend, 2 help; default = config)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
from part3 import config as C
if len(sys.argv) > 1:
    C.S2_BOT_CHOICE = int(sys.argv[1])
from part3.state import S
from main_dev import build

window, flow = build(1, demo=True, size=(640, 360))
flow.audio.master = 0.0
dt = 1 / 60
last = None
for i in range(60 * 120):
    view = window.current_view
    view.on_update(dt)
    if i % 10 == 0:
        view.on_draw()
    name = type(view).__name__
    st = getattr(view, "state", "-")
    tr = flow.audio.track.name if flow.audio.track else "-"
    if (name, st, tr) != last:
        last = (name, st, tr)
        print(f"{i * dt:6.1f}s  {name}:{st}  music={tr}  hype={S.hype:.0f} choices={S.choices}")
    if name == "KitchenScene":
        print("reached S3 OK"); break
else:
    print("TIMEOUT"); sys.exit(1)
