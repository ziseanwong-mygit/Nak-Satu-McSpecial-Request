"""
One-off helper: cuts the 4x2 character sheets (black background, blue ground shadow)
into 8 transparent frames per character, all on the same canvas and aligned so the
ground-shadow centre sits at the same pixel in every frame.

Usage:  python tools/make_sprites.py <sean sheet> [<jayvee sheet>]
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

COLS = 4
INSET = 4
SOLID_MIN = 10          # brighter than this = part of the figure (outlines are just above black)
HAIR_W, HAIR_H, HAIR_DROP = 0.52, 0.62, 0.12   # hair dome size / centre, as fractions of face width
POCKET_MIN = 100        # a sealed black patch this big (and low on the body) is a gap, not a shoe
SEAL = 2                # outline gaps up to 2*SEAL px are treated as closed
BODY_H = 242
SHADOW_RGB = (66, 98, 143)

CANVAS_W = 230          # ground anchor sits at (CANVAS_W / 2, CANVAS_H - GROUND_PAD)
CANVAS_H = 340
GROUND_PAD = 20
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "images")


def _flood(binary: np.ndarray, seeds):
    """Returns the part of a boolean mask connected (4-way) to any of the seed points."""
    h, w = binary.shape
    seen = np.zeros_like(binary)
    stack = [(x, y) for x, y in seeds if binary[y, x]]
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h or seen[y, x] or not binary[y, x]:
            continue
        seen[y, x] = True
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return seen


def _fill_hair(rgb: np.ndarray, bg: np.ndarray) -> np.ndarray:
    """Sean's hair is black on the black sheet, so no outline separates it from the background.
    Paint a dome over the top of the face (largest skin patch) back into the figure."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    skin = (r > 170) & (g > 120) & (b > 90) & (r - b > 40) & (r - g < 80)
    best, remaining = None, skin.copy()
    while remaining.any():
        ys, xs = np.nonzero(remaining)
        comp = _flood(remaining, [(int(xs[0]), int(ys[0]))])
        remaining &= ~comp
        if best is None or comp.sum() > best.sum():
            best = comp
    ys, xs = np.nonzero(best)
    fw = xs.max() - xs.min()
    cx, top = (xs.min() + xs.max()) / 2, ys.min()
    yy, xx = np.mgrid[0:bg.shape[0], 0:bg.shape[1]]
    dome = (((xx - cx) / (HAIR_W * fw)) ** 2 + ((yy - (top + HAIR_DROP * fw)) / (HAIR_H * fw)) ** 2 <= 1.0) &            (yy < top + HAIR_DROP * fw + 0.1 * fw)
    return bg & ~dome


def cut_cell(cell: Image.Image, hair: bool = False):
    """Returns (rgba_cell, ground_x, ground_y) with the black background and blue shadow removed."""
    rgb = np.asarray(cell.convert("RGB")).astype(int)
    h, w = rgb.shape[:2]

    # black background: dark pixels connected to the cell edge. Hair and shoes are black too, so the
    # lighter outline pixels are thickened first to seal them off from the background.
    border = [(x, 0) for x in range(0, w, 4)] + [(x, h - 1) for x in range(0, w, 4)] +              [(0, y) for y in range(0, h, 4)] + [(w - 1, y) for y in range(0, h, 4)]
    solid = Image.fromarray(((rgb.max(axis=2) > SOLID_MIN) * 255).astype("uint8"))
    sealed = np.asarray(solid.filter(ImageFilter.MaxFilter(2 * SEAL + 1))) > 0
    bg = _flood(~sealed, border)
    bg = np.asarray(Image.fromarray((bg * 255).astype("uint8")).filter(ImageFilter.MaxFilter(2 * SEAL + 1))) > 0

    if hair:
        bg = _fill_hair(rgb, bg)

    # black pockets sealed in by the outline below the head (between the legs) are background too
    pockets = (rgb.max(axis=2) <= SOLID_MIN) & ~bg
    body_top = np.nonzero(~bg.all(axis=1))[0].min()
    low = np.arange(h)[:, None] > body_top + 0.45 * (h - body_top)
    left = pockets & low
    while left.any():
        ys, xs = np.nonzero(left)
        comp = _flood(pockets, [(int(xs[0]), int(ys[0]))])
        left &= ~comp
        if comp.sum() > POCKET_MIN and np.nonzero(comp)[0].min() > body_top + 0.45 * (h - body_top):
            bg |= comp

    # shadow: blue ellipse, found from the widest row of shadow-coloured pixels
    near = np.abs(rgb - np.array(SHADOW_RGB)).sum(axis=2) < 70
    shadow, remaining = None, near.copy()
    while remaining.any():                          # the shadow is the biggest blue patch (shoes are blue too)
        ys, xs = np.nonzero(remaining)
        comp = _flood(remaining, [(int(xs[0]), int(ys[0]))])
        remaining &= ~comp
        if shadow is None or comp.sum() > shadow.sum():
            shadow = comp
    ys, xs = np.nonzero(shadow)
    gx, gy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2

    gone = Image.fromarray((((bg | shadow)) * 255).astype("uint8"))
    gone = gone.filter(ImageFilter.MaxFilter(3))                      # eat the one-pixel fringe
    alpha = Image.fromarray((np.asarray(gone) == 0).astype("uint8") * 255).filter(ImageFilter.GaussianBlur(0.6))
    rgba = np.dstack([rgb.astype("uint8"), np.asarray(alpha)])
    return Image.fromarray(rgba), gx, gy


def process(sheet_path: str, name: str, hair: bool = False):
    sheet = Image.open(sheet_path).convert("RGB")
    cw = sheet.width // COLS
    row_bounds = [(0, sheet.height // 2), (sheet.height // 2, None)]   # the sheet is two equal rows
    os.makedirs(OUT_DIR, exist_ok=True)
    cells = []
    for i in range(COLS * len(row_bounds)):
        r, c = divmod(i, COLS)
        top, bottom = row_bounds[r]
        # inset a few pixels so the white grid lines of the sheet are not part of the cell
        cell = sheet.crop((c * cw + INSET, top + INSET, (c + 1) * cw - INSET, (bottom or sheet.height) - INSET))
        cells.append(cut_cell(cell, hair))
    # one scale per character so the standing figure is BODY_H tall, like the game expects
    bbox = cells[0][0].getbbox()
    k = BODY_H / (bbox[3] - bbox[1])
    for i, (rgba, gx, gy) in enumerate(cells):
        rgba = rgba.resize((round(rgba.width * k), round(rgba.height * k)), Image.LANCZOS)
        gx, gy = gx * k, gy * k
        canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        canvas.paste(rgba, (int(round(CANVAS_W / 2 - gx)), int(round(CANVAS_H - GROUND_PAD - gy))), rgba)
        print(f"{name}_{i}: scale={k:.2f} ground=({gx:.0f},{gy:.0f}) bbox={canvas.getbbox()}")
        canvas.save(os.path.join(OUT_DIR, f"{name}_{i}.png"))


if __name__ == "__main__":
    process(sys.argv[1], "sean", hair=True)
    if len(sys.argv) > 2:
        process(sys.argv[2], "jayvee")
