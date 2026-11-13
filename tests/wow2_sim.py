"""Headless Wow pass 2 check: opening logo, chapter cards, presenter keys (Ctrl+F1-F7, F8, F9, F10), safe-mode rescue.
python tests/wow2_sim.py [OUTDIR]     (OUTDIR = save a few screenshots there)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
from part3.state import S
from main_dev import build

out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
window, flow = build(1, demo=True, size=(960, 540))
flow.audio.master = 0.0
dt, K = 1 / 60, arcade.key
shots = 0


def shot(name):
    global shots
    if out:
        out.mkdir(parents=True, exist_ok=True)
        window.current_view.on_draw()
        arcade.get_image().save(out / f"{shots:02d}_{name}.png")
        shots += 1


def run(seconds, until=None, snap=None):
    """Advance the game; stop early when until() is true. snap = (time, name) takes one screenshot."""
    for i in range(int(seconds * 60)):
        v = window.current_view
        v.on_update(dt)
        if i % 6 == 0:
            v.on_draw()
        if snap and abs(i * dt - snap[0]) < dt / 2:
            shot(snap[1])
        if until and until():
            return True
    return until is None


def name(): return type(window.current_view).__name__
def key(sym, mods=0): window.current_view.on_key_press(sym, mods)
def ctrl(sym): key(sym, arcade.key.MOD_CTRL)
def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        sys.exit(1)


check(name() == "OpeningView", "Part 3 starts on the opening view")
run(0.5, snap=(0.45, "opening_logo"))
check(run(6, lambda: name() == "SeatHuntScene"), "logo slam -> S1")

key(K.F8)
check(flow.presenter, "F8 turns presenter mode on")
for sym, n, cls in ((K.F5, 5, "TrayRunScene"), (K.F2, 2, "RecruitmentScene"), (K.F7, 7, "FinaleScene"), (K.F6, 6, "BurgerScene")):
    run(1.5)
    ctrl(sym)
    check(flow.transitions.active and flow.transitions.card["small"] == C.W2_CHAPTERS[n][0], f"jump key starts a transition with the card '{C.W2_CHAPTERS[n][0]}'")
    run(2, lambda: flow.transitions.hold_t > 0.3)
    shot(f"card_{n}")
    check(run(6, lambda: name() == cls and not flow.transitions.active), f"-> {cls}")

key(K.F9)
check(flow.safe, "F9 turns safe mode on")
run(0.5)
flow.fail(6, "test")                       # what a scene calls when the player fails
check(flow.transitions.active and S.stars.get(6) == C.W2_SAFE_STARS, "safe mode: fail is rescued with 1 star")
run(1.0)
shot("rescue_banner")
check(run(8, lambda: name() == "FinaleScene" and not flow.transitions.active), "-> finale, no Game Over")

ctrl(K.F3)
check(run(8, lambda: name() == "KitchenScene" and not flow.transitions.active), "Ctrl+F3 -> S3")
ov = flow.overlay
key(K.F1)
check(flow.overlay != ov and name() == "KitchenScene" and not flow.transitions.active, "plain F1 = overlay, even in demo mode")
key(K.F1)
key(K.F10)
check(run(4, lambda: name() == "GameOverView"), "F10 forces the real Game Over even in safe mode")
run(3)
key(K.F8)
check(not flow.presenter, "F8 turns presenter mode off")
ov = flow.overlay
key(K.F1)
check(flow.overlay != ov, "with presenter mode off, F1 is the dev overlay again")
run(3)
ctrl(K.F4)
check(flow.transitions.active and not flow.presenter, "Ctrl+F4 jumps even with demo mode off")
check(run(8, lambda: name() == "SpecialRequestScene" and not flow.transitions.active), "-> S4")
print("WOW2 SIM OK")
