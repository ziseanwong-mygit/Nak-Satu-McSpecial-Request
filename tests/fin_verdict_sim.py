"""Headless finale verdict test (Sean, 14 Nov): the verdict is a real score with a pass mark.
Runs the finale in demo mode with several result sets, checks APPROVED / REJECTED and that both endings still
hand off to the next scene. Screenshots: build/finver_<name>_NN.png.
python tests/fin_verdict_sim.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
from part3.state import S
from main_dev import build

OUT = pathlib.Path(__file__).resolve().parent.parent / "build"
OUT.mkdir(exist_ok=True)
# name: (stars {scene: n}, burger_quality, hype, expect approved[, safe mode on])
CASES = {
    "skipped_all":  ({}, 0.0, 40, False),
    "all_one":      ({3: 1, 5: 1, 6: 1}, 0.4, 40, False),
    "borderline_lo": ({3: 1, 5: 2, 6: 1}, 0.55, 45, False),
    "borderline_hi": ({3: 2, 5: 2, 6: 1}, 0.6, 50, True),
    "good":         ({3: 3, 5: 2, 6: 3}, 0.95, 70, True),
    "perfect":      ({3: 3, 5: 3, 6: 3}, 1.0, 100, True),
    "safe_mode_all_rescued": ({3: 1, 5: 1, 6: 1}, 0.0, 40, True, True),   # F9: forced APPROVED for live demos
}
fails = 0


def run(name, stars, quality, hype, expect, shots, safe=False):
    global fails
    window, flow = build(7, demo=True, size=(960, 540))
    S.stars.clear(); S.stars.update(stars); S.burger_quality = quality; S.hype = hype
    flow.audio.master = 0.0
    flow.safe = safe
    dt, shot, verdict_seen, last = 1 / 60, 0, None, None
    for i in range(60 * 70):
        v = window.current_view
        v.on_update(dt)
        if i % 10 == 0:
            v.on_draw()
        n = type(v).__name__
        if n == "FinaleScene":
            if v.state == "inspect" and verdict_seen is None:
                verdict_seen = (v.score, v.passed)
            if shots and i % 90 == 60:
                v.on_draw(); arcade.get_image().save(OUT / f"finver_{name}_{shot:02d}.png"); shot += 1
        if n == "HandoffPlaceholder":
            ok = verdict_seen is not None and verdict_seen[1] == expect and S.choices.get("verdict") == ("approved" if expect else "rejected")
            print(("ok   " if ok else "FAIL ") + f"{name}: score {verdict_seen[0] if verdict_seen else '?'} -> "
                  f"{'APPROVED' if verdict_seen and verdict_seen[1] else 'REJECTED'} (expected {'APPROVED' if expect else 'REJECTED'}), handed off at {i * dt:.0f}s")
            fails += not ok
            window.close()
            return
    print(f"FAIL {name}: never reached the hand-off"); fails += 1


for name, case in CASES.items():
    stars, q, h, exp = case[:4]
    run(name, stars, q, h, exp, shots=name in ("all_one", "good"), safe=len(case) > 4 and case[4])
sys.exit(1 if fails else 0)
