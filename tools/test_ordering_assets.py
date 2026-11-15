"""
Self-check for tools/make_ordering_assets.py: the files the ordering scene needs exist and are usable.
Run from the repo root: python tools/test_ordering_assets.py
"""

import os
import wave

from PIL import Image

IMG = os.path.join(os.path.dirname(__file__), "..", "assets", "images")
SND = os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")

POSES = {"xuexian": ["run", "point", "idle", "cheer", "dab"],
         "jayvee": ["crossed", "punch", "pockets", "hop"],
         "sean": ["lunge", "crossed", "worried"]}


def cut_out(name):
    """Opens a cut-out PNG and checks its corners are see-through and its middle is solid."""
    im = Image.open(os.path.join(IMG, name))
    assert im.mode == "RGBA", f"{name} has no alpha channel"
    w, h = im.size
    a = im.getchannel("A")
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        assert a.getpixel(corner) == 0, f"{name}: corner {corner} is not transparent"
    assert a.getpixel((w // 2, h // 2)) == 255, f"{name}: centre is not opaque"
    return im


def test_pose_cutouts():
    for prefix, names in POSES.items():
        for n in names:
            im = cut_out(f"{prefix}_{n}.png")
            assert im.height >= 250, f"{prefix}_{n}.png is only {im.height} px tall"


def test_pose_has_no_white_rim():
    """Background white must be gone: almost no near-white pixels may sit on the cut-out's edge."""
    for prefix, names in POSES.items():
        for n in names:
            if (prefix, n) == ("jayvee", "hop"):
                continue        # the white box he hops over is part of the drawing

            im = Image.open(os.path.join(IMG, f"{prefix}_{n}.png"))
            px, (w, h) = im.load(), im.size
            edge = white = 0
            for y in range(1, h - 1):
                for x in range(1, w - 1):
                    r, g, b, a = px[x, y]
                    if a > 128 and min(px[x - 1, y][3], px[x + 1, y][3], px[x, y - 1][3], px[x, y + 1][3]) < 128:
                        edge += 1
                        white += min(r, g, b) > 215
            assert white < edge * 0.05, f"{prefix}_{n}.png: {white} of {edge} edge pixels are white"


def test_coin():
    cut_out("order_coin.png")


FOOD = ["bigmac", "qp", "wrap", "nuggets", "fries", "coke", "sprite", "fanta", "flurry"]


def test_food():
    for f in FOOD:
        cut_out(f"order_food_{f}.png")


def test_food_is_one_piece():
    """Neighbouring items on the kiosk photo (reward ring, McFlurry, other glasses) must not survive the cut."""
    import cv2
    import numpy as np
    for f in FOOD:
        a = np.asarray(Image.open(os.path.join(IMG, f"order_food_{f}.png")).getchannel("A"))
        n = cv2.connectedComponents((a > 128).astype(np.uint8), connectivity=8)[0]
        assert n == 2, f"order_food_{f}.png has {n - 1} separate pieces"


def test_hidden_glass_is_rebuilt():
    """The Coke glass hides the bottom of the Sprite and Fanta glasses in the photo; that part must be filled
    in (mirrored from the glass's other half), not left as a notch. Boxes are in each picture's own pixels."""
    for name, box in (("sprite", (33, 50, 51, 92)), ("sprite", (5, 5, 15, 30)), ("fanta", (9, 50, 22, 80))):
        a = Image.open(os.path.join(IMG, f"order_food_{name}.png")).getchannel("A").crop(box)
        mean = sum(a.getdata()) / (a.width * a.height)
        assert mean > 200, f"order_food_{name}.png: hidden part is only {mean:.0f}/255 opaque"


def test_buttons():
    for b in ("pay", "restart"):
        im = cut_out(f"order_btn_{b}.png")
        assert im.width > 2 * im.height, f"order_btn_{b}.png is {im.size}, expected a wide button"




def test_sounds():
    for name, secs in (("order_alarm.wav", 0.5), ("order_hiss.wav", 1.6),
                       ("kiosk_touchscreen_sound.wav", 0.09), ("order_clink.wav", 0.25)):
        with wave.open(os.path.join(SND, name)) as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 44100), name
            assert abs(w.getnframes() / 44100 - secs) < 0.01, f"{name} is {w.getnframes() / 44100:.2f}s"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
