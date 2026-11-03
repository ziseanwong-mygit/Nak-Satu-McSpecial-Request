"""Gives the dining-table props a flat 'cartoon' look + dark outline so they match the chibi sprites.
Reads assets/images/s4/<name>.png, writes <name>_toon.png."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from scipy import ndimage as ndi

D = os.path.join(os.path.dirname(__file__), "..", "assets", "images", "s4")
NAMES = ["burger", "fries_pile", "fry_single", "fries_carton_full", "fries_carton_empty", "soda_cup", "nugget_box",
         "tray_brown"]
OUT = (46, 28, 22)


def toon(name, outline=5, levels=7):
    im = Image.open(os.path.join(D, name + ".png")).convert("RGBA")
    a = im.getchannel("A")
    rgb = im.convert("RGB")
    for _ in range(2):
        rgb = rgb.filter(ImageFilter.MedianFilter(5))
    rgb = ImageEnhance.Color(rgb).enhance(1.12)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.08)
    arr = np.asarray(rgb).astype(np.float32)
    step = 256 / levels
    arr = (np.floor(arr / step) + 0.5) * step                     # posterise -> flat cel colours
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    alpha = np.asarray(a) > 90
    pad = outline + 4
    alpha_p = np.pad(alpha, pad)
    arr_p = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)))
    grown = ndi.binary_dilation(alpha_p, structure=np.ones((3, 3)), iterations=outline)
    soft = np.asarray(Image.fromarray((grown * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)))
    inner = np.asarray(Image.fromarray((alpha_p * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)))
    out = np.zeros(alpha_p.shape + (4,), np.uint8)
    out[..., :3] = OUT
    out[..., 3] = soft
    t = inner[..., None] / 255.0
    out[..., :3] = (out[..., :3] * (1 - t) + arr_p * t).astype(np.uint8)
    Image.fromarray(out).save(os.path.join(D, name + "_toon.png"))


if __name__ == "__main__":
    for n in NAMES:
        toon(n)
        print("ok", n)
