"""Headless S4 drag & drop test: demo mode plays the story, then the test takes over the mouse at the
mise-en-place: a miss (slides home), a piece whose base is missing (refused), the twin patty, then all.
python tests/s4drag_sim.py      -> prints checks, saves build/s4drag_NN.png"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
C.S4_BOT_EVERY = 999.0                       # the test is the player
from part3.state import S
from main_dev import build

OUT = pathlib.Path(__file__).resolve().parent.parent / "build"
OUT.mkdir(exist_ok=True)
window, flow = build(4, demo=True, size=(960, 540))
flow.audio.master = 0.0
dt, shot = 1 / 60, 0


def step(sec=0.0):
    for _ in range(max(1, int(sec * 60))):
        window.current_view.on_update(dt)


def snap(tag):
    global shot
    v = window.current_view
    v.on_draw()
    arcade.get_image().save(OUT / f"s4drag_{shot:02d}_{tag}.png")
    shot += 1


def screen_of(v, wx, wy):
    p = v.camera.project((wx, wy))
    return v.to_game(p[0], p[1])


def drag(v, p, to, frames=20, shot_tag=None):
    sx, sy = p.x, p.y + 40
    v._grab(sx, sy)
    assert v.drag is p, f"could not grab {p.label}"
    for k in range(1, frames + 1):
        wx, wy = sx + (to[0] - sx) * k / frames, sy + (to[1] - sy) * k / frames
        p.x, p.y = wx + v.drag_off[0], wy + v.drag_off[1]
        v.mouse = screen_of(v, wx, wy)
        step(1 / 60)
    if shot_tag:
        snap(shot_tag)
    v._release(*to)


for _ in range(60 * 40):
    step()
    if getattr(window.current_view, "state", "") == "montage":
        break
v = window.current_view
assert v.state == "montage", v.state
v.demo = False                               # show the hand cursor; the bot is off
step(0.6)
snap("start")
names = [p.label for p in v.pieces]
print("pieces:", names)
P = {n: p for n, p in zip(names, v.pieces) if n != "PATTY"}
patties = [p for p in v.pieces if p.label == "PATTY"]
tx, ty, _ = v._tray_frame()

# 1. a miss: drop on the counter far from the tray -> slides home
fries = P["FRIES"]
drag(v, fries, (700, -330))
step(0.8)
assert not fries.placed and abs(fries.x - fries.home[0]) < 2 and abs(fries.y - fries.home[1]) < 2, "miss did not go home"
print("OK miss slides home")

# 2. middle bun before the bottom bun -> refused, goes home
mid = P["MIDDLE BUN"]
drag(v, mid, (tx, ty - 60))
step(0.1); snap("need_first"); step(0.7)
assert not mid.placed, "middle bun accepted without bottom bun"
print("OK base-first rule")

# 3. second patty first -> takes the free (bottom) spot, the other copy is now at the dragged one's home
p_lower, p_upper = patties
home_upper, home_lower = p_upper.home, p_lower.home
drag(v, p_upper, (tx - 150, ty - 120))
step(0.6)
assert p_lower.placed and not p_upper.placed and p_upper.home == home_lower and p_lower.home == home_upper
assert (p_upper.x, p_upper.y) == home_lower, (p_upper.x, p_upper.y)
print("OK twin patty swap; upper now waits at", p_upper.home, "old", home_upper)

# 4. everything else, in a sensible order
order = ["FRIES", "SPECIAL SAUCE", "COKE", "BUN", "MIDDLE BUN", "TOP BUN", "CHEESE", "PICKLES", "ONIONS"]
for i, n in enumerate(order):
    drag(v, P[n], (tx + 40, ty - 80), shot_tag="drag" if i == 3 else None)
    step(0.4)
    if i == 4:
        snap("half")
drag(v, p_upper, (tx - 150, ty - 120))
step(0.4)
assert all(p.placed for p in v.pieces), [p.label for p in v.pieces if not p.placed]
snap("all_placed")
print("OK all placed")
for _ in range(60 * 10):
    step()
    if getattr(window.current_view, "state", "") == "ready" and window.current_view.tray_lift.v > 0.99:
        snap("ready"); break
for _ in range(60 * 10):
    step()
    if type(window.current_view).__name__ == "TrayRunScene":
        print("reached TrayRunScene OK"); break
else:
    print("TIMEOUT"); sys.exit(1)
