"""
One-off helper: makes smooth high-resolution copies (sean_hd_*.png, jayvee_hd_*.png) of the
character frames for the big cutscene portraits. The frames are enlarged 4x with Lanczos, the
cut-out edge is re-smoothed so it no longer looks stair-stepped, and the colours are sharpened.

Usage:  python tools/upscale_sprites.py
"""

import os

import numpy as np
from PIL import Image, ImageFilter

IMG_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "images")
FACTOR = 4
FRAMES = (0, 6)     # idle / walk pose and the cheer pose


def upscale(img: Image.Image) -> Image.Image:
    big = img.resize((img.width * FACTOR, img.height * FACTOR), Image.LANCZOS)
    rgb = big.convert("RGB").filter(ImageFilter.UnsharpMask(radius=3, percent=70, threshold=2))
    # smooth, anti-aliased silhouette: blur the mask then steepen it around 50%
    a = np.asarray(big.getchannel("A")).astype(float) / 255.0
    a = np.asarray(Image.fromarray((a * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(FACTOR * 0.7))) / 255.0
    a = np.clip((a - 0.5) * 3.2 + 0.5, 0.0, 1.0)
    out = rgb.convert("RGBA")
    out.putalpha(Image.fromarray((a * 255).astype("uint8")))
    return out


def main():
    for name in ("sean", "jayvee"):
        for i in FRAMES:
            src = Image.open(os.path.join(IMG_DIR, f"{name}_{i}.png")).convert("RGBA")
            dst = upscale(src)
            dst.save(os.path.join(IMG_DIR, f"{name}_hd_{i}.png"))
            print(f"{name}_hd_{i}.png", dst.size)


if __name__ == "__main__":
    main()
