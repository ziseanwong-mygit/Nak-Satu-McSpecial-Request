"""Save a few S3 screenshots for review: python tests/s3_shots.py OUTDIR"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from main_dev import build
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
window, flow = build(3, demo=True, size=(1280, 720)); flow.audio.master = 0.0
dt = 1/30; taken = set()
def shot(name):
    v = window.current_view; window.switch_to(); v.on_draw()
    arcade.get_image().convert("RGB").resize((1280, 720)).save(out / f"{name}.png"); taken.add(name)
for i in range(30*45):
    v = window.current_view; v.on_update(dt)
    if v.state == "intro" and v.dialogue.cur and "intro_b5" not in taken and v.dialogue.cur.speaker == "Xue Xian" and v.dialogue.cur.done_typing: shot("intro_b5")
    if v.state == "intro" and v.dialogue.cur and "intro_nar" not in taken and v.dialogue.cur.style == "narration" and v.dialogue.cur.done_typing and v.dialogue.cur.text.startswith("Xue"): shot("intro_nar")
    if v.state == "card" and v.state_t > 0.8 and "card" not in taken: shot("card")
    if v.state == "play":
        if v.fryer.state == "oil" and v.fryer.done > 0.66 and "fry_gold" not in taken: shot("fry_gold")
        if v.fryer.state == "oil" and 0.2 < v.fryer.done < 0.3 and "fry_early" not in taken: shot("fry_early")
        if v.soda.pouring and v.soda.total > 0.5 and "soda" not in taken: shot("soda")
        if v.griddle.has_spatula and any(p and p.dy==0 for p in v.griddle.patties) and "spat" not in taken and v.time>15: shot("spat")
    if len(taken) >= 7: break
print(sorted(taken))
