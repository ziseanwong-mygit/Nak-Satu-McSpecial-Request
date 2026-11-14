"""Measure where Sean's palms and body are in every image that can hold the tray (tray carry animation).

    python tools/measure_hands.py            print the CARRY_ANCHORS table for part3/config.py
    python tools/measure_hands.py --check    also save build/anim_review/hands_<id>.png (red cross = palms,
                                             blue line = body centre, green line = feet point)

All values are in the PREPARED image's pixels (assets/gen/characters), measured from the image's feet
point (meta.json "feet", or "ground" for airborne poses), so the game can place the tray on the palms of
whatever frame is on screen:
    (palm x - feet x,  feet y - palm top,  body centre x - feet x)
Palms = the two outermost skin-coloured blobs in the 45-75% height band of the figure (Sean holds his
forearms forward, palms up); body centre = mean x of the head + chest (top 60% of the figure).
Pure Pillow + numpy: the art is only read, never changed.
"""
import json
import sys
import pathlib
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from part3 import config as C

CHARS = C.GEN_DIR / "characters"
IDS = ["sean_carry", "sean_run_a", "sean_run_b", "sean_run_c", "sean_run_d",
       "sean_carry_crouch", "sean_jump_carry", "sean_jump"]


def feet_point(meta, aid, img):
    m = meta.get(aid, {})
    return tuple(m.get("feet") or m.get("ground") or (img.width / 2, img.height))


def measure(aid, meta):
    img = Image.open(CHARS / f"{aid}.png").convert("RGBA")
    a = np.asarray(img).astype(int)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    opaque = al > 128
    ys, xs = np.nonzero(opaque)
    top, bot = ys.min(), ys.max()
    h = bot - top
    skin = (al > 200) & (r > 220) & (g > 170) & (g < 225) & (b > 120) & (b < 200) & (r - b > 40)
    skin[:int(top + 0.45 * h)] = False
    skin[int(top + 0.75 * h):] = False
    sy, sx = np.nonzero(skin)
    palms = []
    for side in "LR":
        edge = sx.min() if side == "L" else sx.max()
        m = np.abs(sx - edge) < 60
        palms.append((sx[m].mean(), sy[m].min()))
    palm_x = (palms[0][0] + palms[1][0]) / 2
    palm_top = (palms[0][1] + palms[1][1]) / 2
    band = opaque[top:int(top + 0.6 * h)]
    body_x = np.nonzero(band)[1].mean()
    fx, fy = feet_point(meta, aid, img)
    return img, (fx, fy), palms, body_x, (round(palm_x - fx), round(fy - palm_top), round(body_x - fx))


def save_check(aid, img, feet, palms, body_x):
    im = Image.new("RGBA", img.size, (236, 236, 226, 255))
    im.alpha_composite(img)
    d = ImageDraw.Draw(im)
    for x, y in palms:
        d.line([(x - 18, y), (x + 18, y)], fill=(255, 0, 0), width=3)
        d.line([(x, y - 18), (x, y + 18)], fill=(255, 0, 0), width=3)
    d.line([(body_x, 0), (body_x, img.height)], fill=(60, 90, 255), width=2)
    d.line([(0, feet[1]), (img.width, feet[1])], fill=(0, 170, 0), width=2)
    out = ROOT / "build" / "anim_review"
    out.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out / f"hands_{aid}.png")


def main():
    meta = json.loads((CHARS / "meta.json").read_text(encoding="utf-8"))["sprites"]
    rows = {}
    for aid in IDS:
        if not (CHARS / f"{aid}.png").exists():
            print(f"# {aid}: missing, skipped")
            continue
        img, feet, palms, body_x, row = measure(aid, meta)
        rows[aid] = row
        if "--check" in sys.argv:
            save_check(aid, img, feet, palms, body_x)
    print("CARRY_ANCHORS = {   # id: (palm x - feet x, feet y - palm top, body x - feet x), prepared px; tools/measure_hands.py")
    for aid, row in rows.items():
        print(f'    "{aid}": {row},')
    print("}")
    return rows


if __name__ == "__main__":
    main()
