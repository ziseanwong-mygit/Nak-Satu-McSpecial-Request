"""Save a few S5 screenshots for review: python tests/s5_shots.py OUTDIR"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from part3 import config as C
C.S5_BOT_SLIPS_FIRST = "--slip" in sys.argv
from main_dev import build
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
window, flow = build(5, demo=True, size=(1280, 720)); flow.audio.master = 0.0
dt = 1 / 60; taken = set()


def shot(name):
    v = window.current_view; window.switch_to(); v.on_draw()
    arcade.get_image().convert("RGB").resize((1280, 720)).save(out / f"{name}.png"); taken.add(name)


for i in range(60 * 60):
    v = window.current_view; v.on_update(dt)
    if type(v).__name__ != "TrayRunScene": break
    d = v.dialogue.cur
    if v.state == "intro" and d and d.done_typing and d.speaker == "Xue Xian" and "intro_b9" not in taken: shot("intro_b9")
    if v.state == "card" and v.state_t > 0.8 and "card" not in taken: shot("card")
    if v.state == "play":
        if v.state_t > 0.6 and "start" not in taken: shot("start")
        if not v.on_ground and abs(v.vy) < 150 and "jump" not in taken: shot("jump")
        if v.x > 5300 and not v.on_ground and "jump2" not in taken: shot("jump2")
        if v.x > 7000 and "bot" not in taken: shot("bot")
    if v.state == "slip" and v.real_t - v.slip_at > 0.45 and "slip" not in taken: shot("slip")
    if v.state == "slip" and v.real_t - v.slip_at > 1.3 and "slip2" not in taken: shot("slip2"); break
    if v.state == "win" and v.state_t > 0.5 and "win" not in taken: shot("win")
    if v.state == "win" and d and d.done_typing and "win_talk" not in taken: shot("win_talk"); break
print(sorted(taken))
