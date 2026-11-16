"""
One-off: builds the ordering scene's assets from Josh's source pictures.
- cuts the Xue Xian, Jayvee and Sean pose sheets into transparent PNGs (<prefix>_<pose>.png)
- cuts the 20 sen coin, the menu's food photos and the Pay / Restart buttons out of their pictures
- synthesises the alarm, steam hiss, kiosk beep and coin clink
Run from the repo root: python tools/make_ordering_assets.py
"""

import os
import wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
IMG = os.path.join(ROOT, "assets", "images")
SND = os.path.join(ROOT, "assets", "sounds")
SR = 44100

# where each pose roughly sits on its sheet (pixels); every figure is matched to the nearest spot
SHEETS = {
    "xuexian": ("xuexian_sheet.jpg", {"run": (190, 270), "point": (610, 230), "idle": (380, 560),
                                      "cheer": (160, 770), "dab": (620, 760)}),
    "jayvee": ("jayvee_sheet.jpg", {"punch": (200, 470), "crossed": (510, 330), "pockets": (840, 560),
                                    "hop": (540, 820)}),
    "sean": ("sean_sheet.jpg", {"crossed": (240, 480), "lunge": (680, 290), "worried": (790, 720)}),
}
MIN_FIGURE = 20000      # pixels; smaller blobs (the sheet's label, stray marks) are ignored
WHITE_TOL = 40          # how far from pure white still counts as background

# food boxes (left, top, right, bottom) on order_food_source.jpg, a photo of a kiosk home screen
FOOD = {"bigmac": (334, 1034, 419, 1101),      # the three-layer burger; the burger below it starts at y 1101
        "qp": (383, 410, 484, 502),            # Quarter Pounder; its box trims the reward ring off the bun
        "wrap": (295, 928, 418, 998), "nuggets": (535, 428, 642, 502), "fries": (603, 862, 664, 986),
        "coke": (566, 1076, 624, 1172), "sprite": (539, 1032, 592, 1124), "fanta": (603, 1035, 655, 1124),
        "flurry": (238, 415, 298, 497)}
# areas (source px) wiped before cutting, where a neighbour touches the food: the second burger under the
# Big Mac, the end of the reward ring over the ketchup cup, the McFlurry and the tile border by the fries,
# and the glasses that overlap each other in the drinks tile
ERASE = {"nuggets": [(535, 428, 552, 469)],
         "fries": [(603, 940, 607, 986), (658, 983, 664, 986)],
         "coke": [(566, 1112, 571, 1130), (615, 1076, 624, 1130)]}
# the Coke glass stands in front of the bottom of the Sprite and Fanta glasses. A glass is symmetric, so the
# hidden area (source px) is rebuilt by mirroring the glass's other half across its centre line (x)
# (the Sprite's top-left is not hidden but too faint to find, so it is mirrored from its top-right as well)
MIRROR = {"sprite": [((570, 1080, 592, 1124), 565.5), ((540, 1032, 556, 1050), 565.5),
                     ((540, 1070, 556, 1080), 565.5)],          # rows 1050-1070 skipped: the logo's "S"
          "fanta": [((603, 1080, 621, 1124), 628.5)]}
CONTRAST = {"sprite": 20}   # how far from the screen's colour counts as food (default 28); the Sprite glass is pale
HULL = {"sprite", "flurry"}  # clear glass / speckled cup: fill the outline of what was found instead of holes
BUTTONS = {"restart": (296, 258), "pay": (277, 277)}   # centre of each button on its picture


def feather(alpha: Image.Image) -> Image.Image:
    """Softens a cut-out's edge by blurring its transparency mask a little, so it does not look jagged."""
    return alpha.filter(ImageFilter.GaussianBlur(0.7))


def cut_sheet(prefix: str, file: str, spots: dict) -> None:
    """Cuts each figure off a white character sheet: flood-fills the white background from the corners, finds
    each separate figure, names it by the nearest spot in SHEETS and saves it as a transparent PNG."""
    bgr = cv2.imread(os.path.join(IMG, file))
    h, w = bgr.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
    for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        cv2.floodFill(bgr, mask, seed, 0, (WHITE_TOL,) * 3, (WHITE_TOL,) * 3, flags)
    figure = (mask[1:-1, 1:-1] == 0).astype(np.uint8)
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(figure, connectivity=8)
    found = {}
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < MIN_FIGURE:
            continue
        cx, cy = centroids[i]
        name = min(spots, key=lambda s: (spots[s][0] - cx) ** 2 + (spots[s][1] - cy) ** 2)
        assert name not in found, f"{file}: two figures matched '{name}'"
        found[name] = i
    assert set(found) == set(spots), f"{file}: found {sorted(found)}, expected {sorted(spots)}"

    rgb = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    for name, i in found.items():
        x, y, bw, bh = stats[i, :4]
        box = (x - 2, y - 2, x + bw + 2, y + bh + 2)        # 2 px margin keeps the corners clear
        alpha = Image.fromarray(((labels == i) * 255).astype(np.uint8))
        out = rgb.crop(box)
        out.putalpha(feather(alpha.crop(box)))
        out.save(os.path.join(IMG, f"{prefix}_{name}.png"))
        print("wrote", f"{prefix}_{name}.png", out.size)


def make_coin() -> None:
    """Cuts the coin out of its photo with a smooth round mask (drawn 4x larger, then shrunk, for a clean edge)."""
    im = Image.open(os.path.join(IMG, "order_coin.jpg")).convert("RGB")
    dark = im.convert("L").point(lambda v: 255 if v < 230 else 0)
    coin = im.crop(dark.getbbox())
    k = 4                                                   # draw the mask 4x larger for a smooth edge
    big = Image.new("L", (coin.width * k, coin.height * k), 0)
    ImageDraw.Draw(big).ellipse((2 * k, 2 * k, (coin.width - 2) * k, (coin.height - 2) * k), fill=255)
    coin.putalpha(big.resize(coin.size, Image.LANCZOS))
    coin.save(os.path.join(IMG, "order_coin.png"))
    print("wrote order_coin.png", coin.size)


def make_food() -> None:
    """Cuts each food item out of the kiosk photo: crops its box, rebuilds hidden glass by mirroring, keeps only
    pixels that differ from the screen's background, drops bits of neighbours (ERASE, biggest piece, or
    outline fill), softens the edge and saves it."""
    src = Image.open(os.path.join(IMG, "order_food_source.jpg")).convert("RGB")
    for name, box in FOOD.items():
        crop = src.crop(box)
        if name in MIRROR:
            px = np.asarray(crop).copy()
            for (l, t_, r, b), axis in MIRROR[name]:
                for x in range(l, r):
                    px[t_ - box[1]:b - box[1], x - box[0]] = px[t_ - box[1]:b - box[1], round(2 * axis - x) - box[0]]
            crop = Image.fromarray(px)
        a = np.asarray(crop).astype(int)
        corners = np.array([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]])
        bg = np.median(corners, axis=0)                     # the screen's own off-white
        solid = np.abs(a - bg).max(axis=2) > CONTRAST.get(name, 28)
        if name == "coke":      # the Fanta glass behind it touches the Coke glass; drop its orange
            solid &= ~((a[..., 0] > 180) & (a[..., 1] > 90) & (a[..., 2] < 110))
        for l, t_, r, b in ERASE.get(name, []):
            solid[t_ - box[1]:b - box[1], l - box[0]:r - box[0]] = False
        n, labels, stats, _ = cv2.connectedComponentsWithStats(solid.astype(np.uint8), connectivity=8)
        if name in HULL:            # every blob bigger than speckle noise, wrapped in one outline
            pts = np.argwhere(np.isin(labels, [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 20]))
            mask = np.zeros(solid.shape, np.uint8)
            cv2.fillConvexPoly(mask, cv2.convexHull(pts[:, ::-1].astype(np.int32)), 255)
        else:                       # keep only the biggest blob: drops bits of neighbours the box still catches
            mask = ((labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))) * 255).astype(np.uint8)
        for l, t_, r, b in ERASE.get(name, []):      # again: the outline fill can reach back into them
            mask[t_ - box[1]:b - box[1], l - box[0]:r - box[0]] = 0
        crop.putalpha(feather(Image.fromarray(mask)))
        out = Image.new("RGBA", (crop.width + 4, crop.height + 4), (0, 0, 0, 0))
        out.paste(crop, (2, 2))                      # 2 px clear border keeps the edges soft
        out.save(os.path.join(IMG, f"order_food_{name}.png"))
        print("wrote", f"order_food_{name}.png", out.size)


def make_jayvee_blips() -> None:
    """Jayvee's talk blips, made with Sean's own generator (part3/core/synth.py) at his usual pitches, but as a
    square wave like Sean's and Xue Xian's: Sean's 170 Hz triangle has almost nothing above 400 Hz, so it is
    inaudible on laptop speakers."""
    import pathlib
    import sys
    sys.path.insert(0, ROOT)
    from part3 import config as C
    from part3.core import synth
    for i in range(3):
        path = pathlib.Path(SND) / "blip_sounds" / f"blip_Jayvee_{i}.wav"
        synth.write_wav(path, synth.blip(C.SPEAKERS["Jayvee"]["pitch"] * (1 + 0.09 * (i - 1)), "sq"))
        print("wrote", path.name)


def write_wav(name: str, sig: np.ndarray) -> None:
    """Saves a sound (numbers between -1 and 1) as a 16-bit mono WAV file in assets/sounds."""
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(SND, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", name, f"{len(sig) / SR:.2f}s")


def t(secs: float) -> np.ndarray:
    """The time of every sample in a sound `secs` long, used to build the sounds below."""
    return np.arange(int(SR * secs)) / SR


def make_sounds() -> None:
    """Makes the scene's sound effects with maths: a two-tone alarm, a fading hiss of steam noise, a short kiosk
    beep and a metallic coin clink."""
    half = t(0.25)
    write_wav("order_alarm.wav", 0.4 * np.sign(np.sin(2 * np.pi * np.concatenate([880 * half, 660 * half]))))
    rng = np.random.default_rng(3)
    x = t(1.6)
    write_wav("order_hiss.wav", 0.5 * rng.uniform(-1, 1, x.size) * np.minimum(1, x / 0.05) * np.exp(-x / 0.5))
    x = t(0.09)
    fade = np.minimum(1, np.minimum(x, x[-1] - x) / 0.01)
    write_wav("order_beep.wav", 0.5 * np.sin(2 * np.pi * 1320 * x) * fade)
    x = t(0.25)
    write_wav("order_clink.wav", 0.35 * (np.sin(2 * np.pi * 4186 * x) + np.sin(2 * np.pi * 6272 * x)) * np.exp(-x / 0.06))


if __name__ == "__main__":
    for prefix, (file, spots) in SHEETS.items():
        cut_sheet(prefix, file, spots)
    for name, centre in BUTTONS.items():
        cut_sheet("order_btn", f"order_btn_{name}_src.jpg", {name: centre})
    make_coin()
    make_food()
    make_sounds()
    make_jayvee_blips()
