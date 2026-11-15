"""Screenshots of the 13 Nov S3 polish (hand from below, fryer, spatula, cup): python tests/s3_polish_shots.py OUTDIR"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from main_dev import build
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
window, flow = build(3, demo=True, size=(1920, 1080)); flow.audio.master = 0.0
dt = 1 / 30; taken = set()


def shot(name):
    v = window.current_view; window.switch_to(); v.on_draw()
    arcade.get_image().convert("RGB").save(out / f"{name}.png"); taken.add(name)


for i in range(30 * 60):
    v = window.current_view; v.on_update(dt)
    if v.state != "play":
        continue
    f, g, so = v.fryer, v.griddle, v.soda
    if f.state == "oil" and 0.3 < f.done < 0.4 and "fry_oil" not in taken: shot("fry_oil")
    if f.state == "oil" and 0.66 < f.done and "fry_gold" not in taken: shot("fry_gold")
    if f.drip_t > 1.2 and not f.in_oil and "fry_drip" not in taken: shot("fry_drip")
    if so.pouring and 0.3 < so.total < 0.5 and "cup_mid" not in taken: shot("cup_mid")
    if so.pouring and so.total > 0.8 and "cup_full" not in taken: shot("cup_full")
    if g.has_spatula and g.drag is None and "spat" not in taken and v.time > 12: shot("spat")
    if not g.has_spatula and not so.pouring and "hand" not in taken and v.time > 8: shot("hand")
    if len(taken) >= 7 and v.time > 30: break
# spatula rule: hold the spatula and click the fryer
v = window.current_view
if v.state == "play":
    v.bot = None
    v.griddle.has_spatula = True
    v.mouse.x, v.mouse.y = v.fryer.bx, v.fryer.by
    v.press(); v.release()
    for _ in range(8): v.on_update(dt)
    shot("rule")
print(sorted(taken))
