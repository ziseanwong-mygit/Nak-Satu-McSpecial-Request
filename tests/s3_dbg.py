import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
from main_dev import build
window, flow = build(3, demo=True, size=(640, 360)); flow.audio.master = 0.0
dt = 1/30
for i in range(30*27):
    v = window.current_view; v.on_update(dt)
    if v.state=="play" and 14<v.time<27 and i%15==0 and hasattr(v,"griddle"):
        g=v.griddle
        print(f"{v.time:5.1f}", [(p.mode[:2], p.flips, round(p.s[0],2), round(p.s[1],2), p.verdict[:2]) if p else None for p in g.patties], "bot", v.bot.gen is not None, "drag", bool(g.drag))
