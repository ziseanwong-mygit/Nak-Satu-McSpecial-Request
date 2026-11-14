"""Frame strips of every scene moment the animation revamp touches, for eyeballing pops, floating feet,
size jumps and the S5 tray: python tests/anim_shots.py [scene ...]   (default: 1 2 3 4 5)

Plays each scene in demo mode and, while a character walks (Animator.walking) or talks, saves every
STEP-th frame. Each moment becomes one strip in build/anim_review/shots/<scene>_<who>_<what>.png
(frames left to right, the asset id the Animator chose printed under each frame)."""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pyglet
pyglet.options["audio"] = ("silent",)
import arcade
from PIL import Image, ImageDraw
from part3 import config as C
C.S2_BOT_CHOICE = 0                       # S2: the run gag (Sean's walk frames)
from main_dev import build

OUT = ROOT / "build" / "anim_review" / "shots"
OUT.mkdir(parents=True, exist_ok=True)
STEP, PER_STRIP, CELL = 3, 10, (300, 400)
SCENES = [int(a) for a in sys.argv[1:]] or [1, 2, 3, 4, 5]
NAMES = {"seathuntscene": "S1", "recruitmentscene": "S2", "kitchenscene": "S3", "specialrequestscene": "S4",
         "trayrunscene": "S5"}


def actors(view):
    found = {}
    for attr in ("sean", "xue", "jayvee", "joshua"):
        a = getattr(view, attr, None)
        if a is not None and getattr(a, "anim", None):
            found[attr] = a
    for k, a in (getattr(view, "cast", None) or {}).items():
        if getattr(a, "anim", None):
            found.setdefault(k, a)
    return found


def grab(window, view, at=None, height=None):
    """Screenshot, cropped around `at` = (world x, world feet y) when given (the character in close-up)."""
    window.switch_to()
    view.on_draw()
    im = arcade.get_image().convert("RGB")
    if at is None:
        return im.resize(CELL)
    cam = view.camera                           # world -> screen px by hand (the camera looks at cam.position)
    k = im.width / C.W * cam.zoom
    sx = (at[0] - cam.position[0]) * k + im.width / 2
    sy = (at[1] - cam.position[1]) * k + im.height / 2
    hh = (height or 700) * k * 1.15
    ww = hh * CELL[0] / CELL[1]
    top = im.height - sy - hh * 0.92            # feet near the bottom of the crop
    box = [int(sx - ww / 2), int(top), int(sx + ww / 2), int(top + hh)]
    return im.crop(box).resize(CELL)


def save(key, cells):
    w = Image.new("RGB", (CELL[0] * len(cells), CELL[1] + 20), (20, 20, 20))
    d = ImageDraw.Draw(w)
    for i, (im, label) in enumerate(cells):
        w.paste(im, (i * CELL[0], 0))
        d.text((i * CELL[0] + 4, CELL[1] + 4), label, fill=(255, 255, 0))
    w.save(OUT / f"{key}.png")
    print("  saved", key)


def s5_label(view):
    key = view._frame_key() if C.ANIM_ON else ("pose", view.pose)
    aid = view._key_id(key) if C.ANIM_ON else key[1]
    tx, ty = view._tray_pos()
    hx, hy = view._hands_pos()
    return f"{(aid or '?').replace('sean_', '')} lag {tx - hx:+.0f},{ty - hy:+.0f}"


def s5_shots(window, view, i, strips, done):
    """S5: a carry-walk strip and a strip of the first jump (push-off, air, landing crouch). True = all done."""
    at = (view.x, C.S5_FLOOR_Y + view.y * 0.5)
    for key, on, step in (("S5_sean_carrywalk", view._walking() and view.on_ground, STEP),
                          ("S5_sean_jump", (not view.on_ground) or getattr(view, "land_t", 0) > 0, 3)):
        if key in done:
            continue
        cells = strips.setdefault(key, [])
        if on and i % step == 0:
            shot = grab(window, view, at, 1700 * C.S5_SEAN_SCALE)
            cells.append((shot, s5_label(view)))
        limit = PER_STRIP if key.endswith("walk") else 24
        if len(cells) >= limit or (cells and not on and key.endswith("jump") and len(cells) > 4):
            save(key, strips.pop(key))
            done.add(key)
    return {"S5_sean_carrywalk", "S5_sean_jump"} <= done


def run_scene(n):
    window, flow = build(n, demo=True, size=(1280, 720), visible=False)
    flow.audio.master = 0.0
    dt = 1 / 60
    strips, done = {}, set()
    first = type(window.current_view).__name__.lower()
    for i in range(60 * 150):
        view = window.current_view
        view.on_update(dt)
        name = type(view).__name__.lower()
        if name != first:
            break
        tag = NAMES.get(name, name)
        if tag == "S4" and getattr(view, "state", "") == "ready" and "S4_sean_catch" not in done:
            cells = strips.setdefault("S4_sean_catch", [])
            if i % 3 == 0:
                x, y, g = view._tray_frame()
                cells.append((grab(window, view, (view.sean.x, view.sean.feet_y), view.sean.scale * 1100),
                              f"lift {view.tray_lift.v:.2f} dip {view.tray_spring.off[1]:+.0f}"))
            if len(cells) >= 24:
                save("S4_sean_catch", strips.pop("S4_sean_catch"))
                done.add("S4_sean_catch")
        if tag == "S5" and getattr(view, "state", "") == "play":
            if s5_shots(window, view, i, strips, done):
                break
        for who, a in actors(view).items():
            an = a.anim
            vis = getattr(a, "visible", True)
            for what, on in (("walk", an.walking and vis), ("talk", a.talking and vis)):
                key = f"{tag}_{who}_{what}_{a.pose}" + ("_left" if what == "walk" and an.dir < 0 else "")
                if key in done:
                    continue
                cells = strips.setdefault(key, [])
                if on and i % STEP == 0:
                    shot = grab(window, view, (a.x, getattr(a, "feet_y", getattr(a, "bottom", 0))), a.scale * 950)   # draws -> an.shown = this frame
                    shown = an.shown[0] if an.shown else "-"
                    cells.append((shot, f"{shown}{' MIRROR' if an.shown and an.shown[1] else ''}"))
                if (len(cells) >= PER_STRIP) or (cells and not on):
                    save(key, cells)
                    done.add(key)
                    strips.pop(key)
    for key, cells in strips.items():
        if cells:
            save(key, cells)
    window.close()


if __name__ == "__main__":
    for n in SCENES:
        print("scene", n)
        run_scene(n)
