"""Convert every raw asset in assets_gen/ that still has a flat magenta/green background into a real
transparent PNG (in place, full size, same canvas), so prep_assets.py never needs to chroma-key again.

python tools/make_transparent.py            convert + back up the originals
python tools/make_transparent.py --check    only list which files still need converting

- characters/ and props/: every file. backgrounds/: only the layer ids in config.BG_KEYED (fg_table, title_card...);
  full scenes (bg_*) stay opaque on purpose.
- Uses the SAME keying maths as prep_assets.py (key_image: unmixing + despill + edge cleanup) and the same
  per-id key override (config.KEY_OVERRIDE, e.g. green for pink objects), so the game-ready result does not change.
- The canvas is NOT trimmed or resized: character alignment and airborne pivots keep working.
- Originals are copied to assets_gen/_keyed_originals/<kind>/<id>.png first (never overwritten if already there).
- Files that already have real transparency are skipped. Run it again any time a fallback magenta file arrives.
"""
import argparse
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prep_assets as P                                    # noqa: E402  (same keying code as the pipeline)
from prep_assets import C                                  # noqa: E402

SRC = Path(C.ASSET_SRC)


def candidates():
    for kind in ("characters", "props", "backgrounds"):
        for f in sorted((SRC / kind).glob("*.png")):
            if kind == "backgrounds" and f.stem not in C.BG_KEYED:
                continue                                  # full scene: stays opaque
            yield kind, f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--src", default=str(C.ASSET_SRC), help="raw art folder (default assets_gen)")
    a = ap.parse_args()
    global SRC
    SRC = Path(a.src)
    backup_dir = SRC / "_keyed_originals"
    done = keyed = 0
    for kind, f in candidates():
        img = Image.open(f)
        img.load()
        if P.has_real_alpha(img):
            done += 1
            continue
        keyed += 1
        if a.check:
            print(f"needs converting: {kind}/{f.name}")
            continue
        backup = backup_dir / kind / f.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(f, backup)
        arr, key = P.key_image(img, C.KEY_OVERRIDE.get(f.stem))
        P.to_image(arr).save(f, optimize=True)
        print(f"converted ({key:7s}) {kind}/{f.name}")
    print(f"{done} already transparent, {keyed} {'need converting' if a.check else 'converted'}")


if __name__ == "__main__":
    main()
