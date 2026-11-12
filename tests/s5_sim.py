"""Headless S5 simulation: the demo bot runs the level without rendering; prints the event log.
python tests/s5_sim.py [--slip]     (--slip = let the bot ignore one hazard to test slip -> game over -> retry)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
from part3 import config as C
C.S5_BOT_SLIPS_FIRST = "--slip" in sys.argv
from main_dev import build

window, flow = build(5, demo=True, size=(640, 360))
flow.audio.master = 0.0
dt = 1 / 60
last = None
for i in range(60 * 150):
    view = window.current_view
    view.on_update(dt)
    name = type(view).__name__
    st = getattr(view, "state", "-")
    if (name, st) != last:
        last = (name, st)
        extra = f" x={view.x:.0f} lost={view.lost} on_tray={view.tray.left}" if name == "TrayRunScene" else ""
        tr = flow.audio.track.name if flow.audio.track else "-"
        print(f"{i * dt:6.1f}s  {name}:{st}{extra}  music={tr}")
    if name == "TrayRunScene" and st == "win" and view.state_t < dt * 1.5:
        print(f"        WIN stars={view.stars} lost={view.lost}")
    if name not in ("TrayRunScene", "GameOverView"):
        print("left scene ->", name); break
