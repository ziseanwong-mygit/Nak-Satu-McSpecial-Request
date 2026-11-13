"""Headless S6 simulation: the demo bot builds the burger without rendering; prints the event log.
python tests/s6_sim.py [--miss]   (--miss = the bot throws one ingredient wide to test the miss path)
python tests/s6_sim.py --shots OUTDIR   (also saves screenshots at key moments; needs a display / xvfb)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
C.S6_BOT_MISS_FIRST = "--miss" in sys.argv
if "--wobbly" in sys.argv:          # sloppy bot: tests wobble + topple
    C.S6_BOT_TOLERANCE = 62
from main_dev import build

shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
window, flow = build(6, demo=True, size=(1920, 1080) if shots else (640, 360))
flow.audio.master = 0.0
dt = 1 / 60
last = None
shot_at = {2.0, 9.0}
taken = set()


def snap(view, tag):
    if not shots:
        return
    pathlib.Path(shots).mkdir(parents=True, exist_ok=True)
    window.clear()
    view.on_draw()
    arcade.get_image().save(f"{shots}/s6_{tag}.png")


for i in range(60 * 150):
    view = window.current_view
    view.on_update(dt)
    name = type(view).__name__
    st = getattr(view, "state", "-")
    ph = getattr(view, "phase", "-") if st == "play" else "-"
    key = (name, st, ph, getattr(view, "step_i", 0))
    if key != last:
        last = key
        extra = ""
        if name == "BurgerScene":
            extra = f" step={view.step_i} misses={view.misses} perfect={view.perfects} layers={len(view.stack.layers)} sauce={view.sauce_cov:.2f}"
            if ph in ("hold", "sauce", "fall"):
                snap(view, f"{i:05d}_{st}_{ph}{view.step_i}")
        print(f"{i * dt:6.1f}s  {name}:{st}/{ph}{extra}")
    if name == "BurgerScene" and st in ("card", "win", "topple") and (st not in taken) and view.state_t > 1.0:
        taken.add(st)
        snap(view, st)
    if name == "BurgerScene" and st == "intro" and "intro" not in taken and view.state_t > 3.0:
        taken.add("intro")
        snap(view, "intro")
    if name == "BurgerScene" and st == "win" and view.state_t < dt * 1.5:
        print(f"        WIN stars={view.stars} quality={view.quality:.2f}")
    if name not in ("BurgerScene", "GameOverView"):
        print("left scene ->", name)
        break
