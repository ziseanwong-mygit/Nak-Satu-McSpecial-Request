"""Make bg_counter_back_v2 = the ORIGINAL counter background with only its right edge taken from a ChatGPT edit
(front self-order kiosk removed). Everything left of the seam stays pixel-identical to the original.

    python tools/merge_bg_patch.py                      # default paths below
    python tools/merge_bg_patch.py EDITED.png --seam 0.89 --feather 0.015

Input : assets_gen/_bg_edit/bg_counter_back_nokiosk.png  (ChatGPT's edited picture, any size; stretched to the original)
Output: assets_gen/backgrounds/bg_counter_back_v2.png      (then run python tools/prep_assets.py)
The edit lives outside assets_gen/backgrounds on purpose, so prep_assets does not turn it into a background too.
"""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ORIG = ROOT / "assets_gen" / "backgrounds" / "bg_counter_back.png"
EDIT = ROOT / "assets_gen" / "_bg_edit" / "bg_counter_back_nokiosk.png"
OUT = ROOT / "assets_gen" / "backgrounds" / "bg_counter_back_v2.png"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edited", nargs="?", default=str(EDIT))
    ap.add_argument("--seam", type=float, default=0.89, help="share of the width where the edit starts (left of the small kiosk)")
    ap.add_argument("--feather", type=float, default=0.015, help="soft blend width, share of the width")
    a = ap.parse_args()

    orig = Image.open(ORIG).convert("RGB")
    edit = Image.open(a.edited).convert("RGB").resize(orig.size, Image.LANCZOS)
    o = np.asarray(orig).astype(np.float32)
    e = np.asarray(edit).astype(np.float32)
    w = orig.width
    x = np.arange(w) / w
    m = np.clip((x - (a.seam - a.feather)) / a.feather, 0, 1)[None, :, None]    # 0 = original, 1 = edit
    out = o * (1 - m) + e * m
    Image.fromarray(out.round().astype(np.uint8)).save(OUT)

    # alignment check: did ChatGPT keep the picture in place? compare a strip just left of the seam
    x0, x1 = int((a.seam - a.feather - 0.08) * w), int((a.seam - a.feather) * w)
    diff = np.abs(o[:, x0:x1] - e[:, x0:x1]).mean()
    print(f"wrote {OUT.relative_to(ROOT)}  ({w}x{orig.height}); seam at {a.seam:.3f} of the width")
    print(f"edit vs original next to the seam: mean difference {diff:.1f}/255 "
          + ("(OK, lines up)" if diff < 18 else "(HIGH: the edit moved or recoloured the picture, the seam may show)"))


if __name__ == "__main__":
    main()
