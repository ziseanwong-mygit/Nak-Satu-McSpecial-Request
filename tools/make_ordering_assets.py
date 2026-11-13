"""
One-off: builds the ordering scene's assets from Josh's source pictures.
- cuts the Xue Xian, Jayvee and Sean pose sheets into transparent PNGs (<prefix>_<pose>.png)
- cuts the 20 sen coin out of its photo
(the menu's order_food_*.png are copies of the group's drawn props, not made here)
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


def feather(alpha: Image.Image) -> Image.Image:
    return alpha.filter(ImageFilter.GaussianBlur(0.7))


def cut_sheet(prefix: str, file: str, spots: dict) -> None:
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
    im = Image.open(os.path.join(IMG, "order_coin.jpg")).convert("RGB")
    dark = im.convert("L").point(lambda v: 255 if v < 230 else 0)
    coin = im.crop(dark.getbbox())
    k = 4                                                   # draw the mask 4x larger for a smooth edge
    big = Image.new("L", (coin.width * k, coin.height * k), 0)
    ImageDraw.Draw(big).ellipse((2 * k, 2 * k, (coin.width - 2) * k, (coin.height - 2) * k), fill=255)
    coin.putalpha(big.resize(coin.size, Image.LANCZOS))
    coin.save(os.path.join(IMG, "order_coin.png"))
    print("wrote order_coin.png", coin.size)


def write_wav(name: str, sig: np.ndarray) -> None:
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(SND, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", name, f"{len(sig) / SR:.2f}s")


def t(secs: float) -> np.ndarray:
    return np.arange(int(SR * secs)) / SR


def make_sounds() -> None:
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
    make_coin()
    make_sounds()
