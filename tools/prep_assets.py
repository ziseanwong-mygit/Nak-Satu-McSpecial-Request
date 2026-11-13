"""prep_assets.py - turn raw ChatGPT art (assets_gen/) into game-ready art (assets/gen/).   docs/13 section 7

    python tools/prep_assets.py                       approved characters + props + backgrounds -> assets/gen
    python tools/prep_assets.py --preview-unapproved  also process UNAPPROVED characters, but only into
                                                      build/review/preview (never assets/gen) so you can judge them
    python tools/prep_assets.py --selftest            synthetic-image test of keying/alignment (no real art needed)

Input : assets_gen/{characters,props,backgrounds}/<id>.png as a real transparent PNG (preferred since 12 Nov),
        or on flat magenta #FF00FF / green #00FF00 (still keyed as before). Fake checkerboards are reported.
Output: assets/gen/{characters,props,backgrounds}/<id>.png (+ assets/gen/characters/meta.json),
        build/review/gen_sheet.png (contact sheet) and build/review/prep_report.txt

Pipeline per image
 1. KEY    per-pixel unmixing of the key colour. A pixel is  P = t*C + (1-t)*K  (C = true colour, K = key).
           For magenta, t = 1 - (min(R,B) - G)/255, which is exact for black/white/skin/red/blue outlines, so
           anti-aliased edges (black AND white outlines) are recovered without any pink: C = (P-(1-t)K)/t.
           The matte is then choked (KEY_LO..KEY_HI) so soft halos around the subject disappear.
 2. DESPILL + EDGE CLEANUP  leftover key tint in the edge band is removed, and every non-solid edge pixel takes the
           colour of its nearest solid neighbour, so no fringe can survive.
 3. TRIM, then resize (premultiplied, so resizing cannot re-introduce fringes).
 Characters: only ids in assets_gen/APPROVED.txt. Standing poses share ONE scale (set by <name>_idle) and ONE feet
           baseline / feet-x anchor in a shared per-character canvas. Airborne poses (config.AIRBORNE_IDS) keep their
           ORIGINAL canvas position and scale (same resize factor as idle, no trim); their pivot goes to meta.json.
           Sean is never mirrored (meta.json says so, Rig honours config.NO_FLIP).
"""
import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from part3 import config as C  # noqa: E402

KEYS = {"magenta": (255, 0, 255), "green": (0, 255, 0)}
KINDS = ("characters", "props", "backgrounds")
DOC13 = ROOT / "docs" / "13_CHATGPT_ASSET_WORKFLOW_AND_PROMPTS.md"


# ====================================================================== keying
def detect_key(rgb: np.ndarray) -> str:
    """Nearest of magenta/green to the median colour of the 1px image border."""
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(np.float32)
    med = np.median(border, axis=0)
    return min(KEYS, key=lambda k: float(np.linalg.norm(med - np.array(KEYS[k]))))


def key_image(img: Image.Image, key: str | None = None) -> tuple[np.ndarray, str]:
    """Returns straight-alpha float RGBA (0..255, shape HxWx4) with the key removed, and the key used."""
    if key is None and has_real_alpha(img):            # transparent PNG from ChatGPT: nothing to key
        return clean_alpha(img), "alpha"
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    if key is None and looks_like_fake_checkerboard(rgb):
        print(f"!! {getattr(img, 'filename', '?')}: background looks like a FAKE grey/white checkerboard "
              "(not real transparency). Regenerate it: ask ChatGPT again for a real transparent PNG.")
    key = key or detect_key(rgb.astype(np.uint8))
    K = np.array(KEYS[key], dtype=np.float32)
    R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    m = (np.minimum(R, B) - G) if key == "magenta" else (G - np.maximum(R, B))
    t = 1.0 - np.clip(m, 0, 255) / 255.0                    # opacity estimate (1 = surely sprite)
    alpha = np.clip((t - C.KEY_LO) / (C.KEY_HI - C.KEY_LO), 0, 1)   # choke: halos (low t) vanish, interior = 1

    # unmix: true colour = (P - (1-t) K) / t   (only meaningful where t is not tiny)
    tt = np.maximum(t, 0.05)[..., None]
    col = np.clip((rgb - (1 - tt) * K) / tt, 0, 255)

    # despill: strip any remaining key tint in the edge band (2px around non-opaque pixels)
    band = _dilate(alpha < 0.999, 2) & (alpha > 0)
    if key == "magenta":
        ex = np.maximum(0, np.minimum(col[..., 0], col[..., 2]) - col[..., 1])
        col[..., 0] -= np.where(band, ex, 0); col[..., 2] -= np.where(band, ex, 0)
    else:
        ex = np.maximum(0, col[..., 1] - np.maximum(col[..., 0], col[..., 2]))
        col[..., 1] -= np.where(band, ex, 0)

    # edge cleanup: non-solid pixels take the colour of the nearest solid pixel (3px reach)
    solid = alpha >= 0.98
    col = _fill_from_solid(col, solid, alpha > 0, iters=3)
    out = np.dstack([np.clip(col, 0, 255), alpha * 255.0])
    return out, key


# ---- transparent input (docs/13: since 12 Nov we ask ChatGPT for real transparent PNGs; magenta still works)
def has_real_alpha(img: Image.Image) -> bool:
    """True when the PNG already has real transparency: most of its 1px border is see-through."""
    if img.mode not in ("RGBA", "LA", "PA") and not (img.mode == "P" and "transparency" in img.info):
        return False
    a = np.asarray(img.convert("RGBA"))[..., 3]
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return float(np.median(border)) < 16


def clean_alpha(img: Image.Image) -> np.ndarray:
    """Use the image's own alpha. Drops near-invisible dust and gives soft edge pixels the colour of the
    nearest solid pixel, so a white/grey halo left by the generator cannot show on dark backgrounds."""
    rgba = np.asarray(img.convert("RGBA"), dtype=np.float32)
    alpha = rgba[..., 3] / 255.0
    alpha = np.where(alpha < 0.03, 0.0, alpha)
    col = _fill_from_solid(rgba[..., :3], alpha >= 0.98, alpha > 0, iters=3)
    return np.dstack([np.clip(col, 0, 255), alpha * 255.0])


def looks_like_fake_checkerboard(rgb: np.ndarray) -> bool:
    """A 'transparent' image that is really a painted grey/white checkerboard: the border is light,
    unsaturated and made of exactly two grey levels."""
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(np.int32)
    sat = border.max(axis=1) - border.min(axis=1)
    lum = border.mean(axis=1)
    if (sat < 12).mean() < 0.9 or (lum > 150).mean() < 0.9:
        return False
    levels = np.unique((lum // 8).astype(int), return_counts=True)[1]
    top2 = np.sort(levels)[-2:]
    return len(levels) >= 2 and top2.sum() / len(lum) > 0.8 and top2.min() / len(lum) > 0.2


_SHIFTS = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)]


def _dilate(mask: np.ndarray, n: int) -> np.ndarray:
    m = mask.copy()
    for _ in range(n):
        nm = m.copy()
        for dy, dx in _SHIFTS:
            nm |= np.roll(m, (dy, dx), (0, 1))
        m = nm
    return m


def _fill_from_solid(col, solid, target, iters):
    col = col.copy()
    filled = solid.copy()
    for _ in range(iters):
        nf = filled.copy()
        for dy, dx in _SHIFTS:
            src_f = np.roll(filled, (dy, dx), (0, 1))
            take = src_f & ~nf
            if take.any():
                col[take] = np.roll(col, (dy, dx), (0, 1))[take]
                nf |= take
        filled = nf
    return col


def to_image(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8))


def bbox_of(alpha: np.ndarray, thr=8):
    ys, xs = np.where(alpha > thr)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1   # l, t, r, b (exclusive)


def resize_rgba(img: Image.Image, size) -> Image.Image:
    """Premultiplied resize ('RGBa') so transparent pixels' colour cannot bleed into edges."""
    size = (max(1, int(round(size[0]))), max(1, int(round(size[1]))))
    out = np.asarray(img.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")).copy()
    out[out[..., 3] < 12] = 0           # LANCZOS ringing leaves alpha 1-11 specks next to edges: drop them
    return Image.fromarray(out)


def feet_anchor_x(alpha: np.ndarray, box) -> float:
    l, t, r, b = box
    band_h = max(8, int((b - t) * C.FEET_BAND))
    ys, xs = np.where(alpha[b - band_h:b, l:r] > 128)
    return float(l + xs.mean()) if len(xs) else (l + r) / 2


def centre_of_mass(alpha: np.ndarray):
    ys, xs = np.where(alpha > 128)
    return float(xs.mean()), float(ys.mean())


# ====================================================================== expected ids (docs/13)
def expected_ids() -> dict[str, list[str]]:
    """Parse the id tables of docs/13 sections 5 and 6. Returns {"characters": [...], "props": [...], "backgrounds": [...]}."""
    out = {k: [] for k in KINDS}
    if not DOC13.exists():
        return out
    text = DOC13.read_text(encoding="utf-8")
    sec = re.split(r"^## ", text, flags=re.M)
    kind = None
    for block in sec:
        if block.startswith("5."):
            kind = "characters"
        elif block.startswith("6."):
            kind = "props"
        else:
            continue
        for line in block.splitlines():
            if "**Backgrounds" in line:
                kind = "backgrounds"
            if not line.startswith("|") or line.startswith("|---") or line.startswith("| ID"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            first = cells[0]
            ids = []
            if "two ids" in line:                                    # fryer_basket row
                ids = re.findall(r"`([a-z0-9_]+)`", line)
            elif first == "tickets":
                ids = ["ticket_blank"]
            else:
                prev = ""
                for tok in [t.strip() for t in first.split("/")]:
                    if tok.startswith("_"):                          # "sean_walk_a / _b"
                        tok = re.sub(r"_[a-z]$", tok, prev)
                    if re.fullmatch(r"[a-z0-9_]+", tok):
                        ids.append(tok); prev = tok
            out[kind] += ids
    return out


# ====================================================================== processing
def read_approved(src: Path) -> set[str] | None:
    f = src / "APPROVED.txt"
    if not f.exists():
        return None
    return {l.strip().lower() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}


def char_of(cid: str) -> str:
    return cid.split("_")[0]


def process_characters(files: dict[str, Path], approved: set[str], out_dir: Path, preview: bool, log: list, pivots: dict):
    """files: id -> path. Returns (meta dict, {id: (Image, info)}). Unapproved ids are skipped unless `preview`."""
    keyed = {}
    status = {}
    for cid, path in sorted(files.items()):
        if cid not in approved and not preview:
            status[cid] = "skipped: not approved"
            continue
        arr, key = key_image(Image.open(path), C.KEY_OVERRIDE.get(cid))
        keyed[cid] = (arr, key)
        status[cid] = "ok" if cid in approved else "PREVIEW (unapproved)"

    results, meta_sprites, meta_chars = {}, {}, {}
    by_char: dict[str, list[str]] = {}
    for cid in keyed:
        by_char.setdefault(char_of(cid), []).append(cid)

    for name, ids in sorted(by_char.items()):
        parts = [i for i in ids if i.startswith("hand_")]
        ids = [i for i in ids if i not in parts]
        idle_id = f"{name}_idle"
        if idle_id not in keyed:
            for i in ids:
                status[i] = "skipped: no usable idle to align to"
            ids = []
        # ---- reference: idle sets the scale, baseline and anchor
        if ids:
            iarr = keyed[idle_id][0]
            ibox = bbox_of(iarr[..., 3])
            s = C.CHAR_STAND_H / (ibox[3] - ibox[1])
            ic = feet_anchor_x(iarr[..., 3], ibox)
            standing, air = [], []
            for i in ids:
                (air if i in C.AIRBORNE_IDS else standing).append(i)
            # ---- standing: extents around (anchor_x, baseline) in scaled px
            ext = {}
            for i in standing:
                a = keyed[i][0][..., 3]
                box = bbox_of(a)
                ax = feet_anchor_x(a, box)
                ext[i] = (box, ax, (ax - box[0]) * s, (box[2] - ax) * s, (box[3] - box[1]) * s)
            half = max(max(e[2], e[3]) for e in ext.values())
            up = max(e[4] for e in ext.values())
            cw = int(np.ceil(half)) * 2 + C.CHAR_PAD * 2
            ch = int(np.ceil(up)) + C.CHAR_PAD * 2
            base_y = ch - C.CHAR_PAD                       # feet baseline row, identical for every standing pose
            meta_chars[name] = dict(scale=round(s, 6), canvas=[cw, ch], baseline_y=base_y, anchor_x=cw / 2,
                                    flippable=name not in C.NO_FLIP)
            for i in standing:
                box, ax, *_ = ext[i]
                arr = keyed[i][0]
                crop = to_image(arr[box[1]:box[3], box[0]:box[2]])
                crop = resize_rgba(crop, (crop.width * s, crop.height * s))
                canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
                x = int(round(cw / 2 - (ax - box[0]) * s))
                y = int(round(base_y - crop.height))
                canvas.alpha_composite(crop, (max(0, x), max(0, y))) if x >= 0 and y >= 0 else canvas.paste(crop, (x, y))
                results[i] = (canvas, dict(kind="standing", size=[cw, ch], feet=[cw / 2, base_y]))
            # ---- airborne: original canvas, same resize factor as idle, NO trim, NO alignment
            ground = (ic * s, ibox[3] * s)                 # where the idle's feet are in the original canvas (scaled)
            for i in air:
                arr = keyed[i][0]
                h0, w0 = arr.shape[:2]
                img = resize_rgba(to_image(arr), (w0 * s, h0 * s))
                px, py = centre_of_mass(np.asarray(img)[..., 3])
                if i in pivots:
                    px, py = pivots[i][0] * img.width, pivots[i][1] * img.height
                results[i] = (img, dict(kind="airborne", size=list(img.size), scale=round(s, 6),
                                        pivot=[round(px, 1), round(py, 1)], ground=[round(ground[0], 1), round(ground[1], 1)],
                                        pivot_method="override" if i in pivots else "mask centre of mass (hip stand-in)"))
        # ---- body parts (hand_*): trim + resize like props
        for i in parts:
            arr = keyed[i][0]
            box = bbox_of(arr[..., 3])
            im = to_image(arr[box[1]:box[3], box[0]:box[2]])
            f = min(1.0, C.PROP_MAX.get(i, C.PROP_DEFAULT_MAX) / max(im.size))
            im = resize_rgba(im, (im.width * f, im.height * f))
            results[i] = (im, dict(kind="part", size=list(im.size)))
    for i, (img, info) in results.items():
        meta_sprites[i] = info
    return results, meta_sprites, meta_chars, status


def process_prop(cid, path):
    arr, _ = key_image(Image.open(path), C.KEY_OVERRIDE.get(cid))
    if cid in C.STRIP_IDS:      # full-width strip: trim vertically only, scale to scene width
        box = bbox_of(arr[..., 3])
        im = to_image(arr[box[1]:box[3], :])
        f = C.W / im.width
        return resize_rgba(im, (C.W, im.height * f))
    box = bbox_of(arr[..., 3])
    im = to_image(arr[box[1]:box[3], box[0]:box[2]])
    f = min(1.0, C.PROP_MAX.get(cid, C.PROP_DEFAULT_MAX) / max(im.size))
    return resize_rgba(im, (im.width * f, im.height * f))


def process_background(cid, path):
    if cid in C.BG_KEYED:
        return process_prop(cid, path)
    im = Image.open(path).convert("RGB")
    W, H = C.BG_SIZE
    f = max(W / im.width, H / im.height)                    # cover-fit, centre crop to 16:9
    im = im.resize((int(np.ceil(im.width * f)), int(np.ceil(im.height * f))), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((l, t, l + W, t + H)).convert("RGBA")


# ====================================================================== contact sheet
def contact_sheet(items, path: Path, title: str):
    """items: [(group, id, RGBA image, note, info)]. Each tile: black|white halves (shows any fringe),
    red baseline for standing poses, yellow cross at the pivot of airborne poses."""
    font = ImageFont.load_default(size=15)
    big = ImageFont.load_default(size=22)
    TW, TH = 250, 380
    cols = 8
    groups = []
    for g in ("characters", "props", "backgrounds"):
        gi = [it for it in items if it[0] == g]
        if gi:
            groups.append((g, gi))
    rows = sum((len(gi) + cols - 1) // cols for _, gi in groups)
    sheet = Image.new("RGB", (cols * TW, rows * TH + 50 + 40 * len(groups)), (40, 40, 48))
    d = ImageDraw.Draw(sheet)
    d.text((12, 10), title, fill=(255, 220, 90), font=big)
    y0 = 50
    for g, gi in groups:
        d.text((12, y0 + 6), g.upper(), fill=(150, 220, 255), font=big)
        y0 += 40
        for n, (_, cid, img, note, info) in enumerate(gi):
            x, y = (n % cols) * TW, y0 + (n // cols) * TH
            tile = Image.new("RGB", (TW - 8, TH - 8), (0, 0, 0))
            ImageDraw.Draw(tile).rectangle([(TW - 8) // 2, 0, TW - 8, TH - 8], fill=(255, 255, 255))
            pad_h = 52
            f = min((TW - 28) / img.width, (TH - 8 - pad_h - 10) / img.height)
            th = img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), Image.LANCZOS)
            px, py = (tile.width - th.width) // 2, 8 + (TH - 8 - pad_h - 10 - th.height)
            tile.paste(th, (px, py), th)
            td = ImageDraw.Draw(tile)
            if info and info.get("kind") == "standing":
                by = py + info["feet"][1] * f
                td.line([0, by, tile.width, by], fill=(255, 40, 40), width=1)
            if info and info.get("kind") == "airborne":
                cx, cy = px + info["pivot"][0] * f, py + info["pivot"][1] * f
                td.line([cx - 10, cy, cx + 10, cy], fill=(255, 220, 0), width=3)
                td.line([cx, cy - 10, cx, cy + 10], fill=(255, 220, 0), width=3)
                gx, gy = px + info["ground"][0] * f, py + info["ground"][1] * f
                td.line([gx - 14, gy, gx + 14, gy], fill=(255, 40, 40), width=1)
            bad = note and note != "ok"
            td.rectangle([0, TH - 8 - pad_h, tile.width, TH - 8], fill=(60, 20, 20) if bad else (24, 24, 30))
            td.text((6, TH - 8 - pad_h + 4), cid, fill=(255, 255, 255), font=font)
            td.text((6, TH - 8 - pad_h + 24), f"{img.width}x{img.height}  {info.get('kind', '') if info else ''}", fill=(170, 200, 255), font=font)
            if bad:
                td.text((6, TH - 8 - pad_h + 40 - 2), note, fill=(255, 170, 120), font=ImageFont.load_default(size=12))
            sheet.paste(tile, (x + 4, y + 4))
        y0 += ((len(gi) + cols - 1) // cols) * TH
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


# ====================================================================== main run
def run(src: Path, out: Path, review: Path, preview=False, selftest=False, only=None):
    approved = read_approved(src)
    lines = []
    files = {k: {p.stem.lower(): p for p in sorted((src / k).glob("*.png"))} if (src / k).exists() else {} for k in KINDS}
    if only:
        files = {k: {i: p for i, p in v.items() if i in only} for k, v in files.items()}
    # Round 4: single pictures that live in assets_gen/characters but are NOT a character with an idle pose
    # (a group shot, a kid) were skipped with "no usable idle to align to". They go through the prop path.
    for cid in sorted(C.STANDALONE_IDS):
        if cid in files["characters"] and (cid in (approved or set()) or preview):
            files["props"][cid] = files["characters"].pop(cid)
    if approved is None:
        lines.append(f"!! {src / 'APPROVED.txt'} not found: NO character is approved" + (" (preview mode processes them anyway)" if preview else ""))
        approved = set()
    out_dir = out
    if preview:
        out_dir = review / "preview"
    for k in KINDS:
        (out_dir / k).mkdir(parents=True, exist_ok=True)

    pivots = {}
    pf = src / "pivots.json"
    if pf.exists():
        pivots = json.loads(pf.read_text(encoding="utf-8"))

    sheet_items = []
    # --- characters
    results, sprites, chars, status = process_characters(files["characters"], approved, out_dir, preview, lines, pivots)
    for cid, (img, info) in results.items():
        img.save(out_dir / "characters" / f"{cid}.png")
        sheet_items.append(("characters", cid, img, status.get(cid, "ok"), info))
    meta = {
        "_notes": [
            "Standing poses share one canvas, scale and feet baseline per character (feet at baseline_y, centred on anchor_x).",
            "Airborne poses keep the ORIGINAL canvas position/scale (same factor as idle, untrimmed). To place one: put its 'ground' point at the "
            "character's feet position; 'pivot' is the hip stand-in (mask centre of mass, override via assets_gen/pivots.json).",
            "SEAN SPRITES ARE NOT FLIPPABLE: his polo is asymmetric (blue left / white / red right). Never mirror sean_*.",
        ],
        "flippable": {n: (n not in C.NO_FLIP) for n in sorted(set(chars) | {"sean"})},
        "characters": chars,
        "sprites": sprites,
        "preview_only": bool(preview),
    }
    (out_dir / "characters" / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # --- props + backgrounds
    for kind, fn in (("props", process_prop), ("backgrounds", process_background)):
        for cid, path in files[kind].items():
            img = fn(cid, path)
            img.save(out_dir / kind / f"{cid}.png")
            sheet_items.append((kind, cid, img, "ok", {"kind": kind[:-1]}))
    for cid, st in status.items():
        if st.startswith("skipped"):
            lines.append(f"{st:42s} characters/{cid}")

    # --- report
    exp = expected_ids()
    present = {i for k in KINDS for i in files[k]}
    missing = {k: [i for i in exp[k] if i not in files[k]] for k in KINDS}
    all_exp = {i for k in KINDS for i in exp[k]}
    extras = sorted(present - all_exp)
    skipped = [c for c, s in status.items() if s.startswith("skipped")]
    rep = ["PREP REPORT" + ("  (PREVIEW: unapproved characters processed into build/review/preview only)" if preview else ""),
           f"processed: {len(results)} characters, {len(files['props'])} props, {len(files['backgrounds'])} backgrounds -> {out_dir}",
           f"approved ids: {sorted(approved) if approved else 'none'}", "", *lines, ""]
    for k in KINDS:
        rep.append(f"MISSING {k} ({len(missing[k])} of {len(exp[k])} expected in docs/13):")
        rep.append("  " + (", ".join(missing[k]) if missing[k] else "none"))
    if extras:
        rep.append(f"unlisted (not in docs/13, processed anyway): {', '.join(extras)}")
    if skipped:
        rep.append(f"skipped characters ({len(skipped)}): {', '.join(skipped)}")
    review.mkdir(parents=True, exist_ok=True)
    (review / ("prep_report_selftest.txt" if selftest else "prep_report.txt")).write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep))
    sheet_path = review / ("selftest_sheet.png" if selftest else "gen_sheet.png")
    if sheet_items:
        contact_sheet(sheet_items, sheet_path, "gen_sheet" + ("  [PREVIEW - UNAPPROVED, NOT IN assets/gen]" if preview else "") +
                      "   tiles: black|white halves expose fringes; red line = feet baseline; yellow + = airborne pivot")
        print("contact sheet:", sheet_path)
    return results, sprites, chars, out_dir


# ====================================================================== self test (synthetic images)
def _figure(draw_scale=1.0, dx=0, dy=0, arms_up=False, outline=(10, 10, 10), white_ring=False, halo=True, air=0, noise=True, seed=0):
    """Synthetic character on magenta: head, torso, legs, optional raised arms. Drawn 2x then downsampled so
    edges are anti-aliased against magenta (the case that makes pink fringes). Optional white outline ring + soft pink halo."""
    rng = np.random.default_rng(seed)
    S = 2
    W, H = 1024 * S, 1536 * S
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)

    def body(d, grow):
        cx = (512 + dx) * S
        foot = (1382 - air + dy) * S                       # feet at ~90% height
        s = draw_scale * S
        d.ellipse([cx - 110 * s - grow, foot - 760 * s - grow, cx + 110 * s + grow, foot - 540 * s + grow], fill=255)   # head
        d.rounded_rectangle([cx - 120 * s - grow, foot - 560 * s - grow, cx + 120 * s + grow, foot - 220 * s + grow], 40, fill=255)  # torso
        d.rectangle([cx - 100 * s - grow, foot - 240 * s, cx - 20 * s + grow, foot + grow], fill=255)   # legs
        d.rectangle([cx + 20 * s - grow, foot - 240 * s, cx + 100 * s + grow, foot + grow], fill=255)
        if arms_up:
            d.rectangle([cx - 210 * s - grow, foot - 900 * s - grow, cx - 130 * s + grow, foot - 480 * s], fill=255)
            d.rectangle([cx + 130 * s - grow, foot - 900 * s - grow, cx + 210 * s + grow, foot - 480 * s], fill=255)

    ring = 22 * S if white_ring else 0
    layers = []
    if white_ring:
        m = Image.new("L", (W, H), 0); body(ImageDraw.Draw(m), 12 * S + ring); layers.append(("ring", m))
    m = Image.new("L", (W, H), 0); body(ImageDraw.Draw(m), 12 * S); layers.append(("out", m))
    m = Image.new("L", (W, H), 0); body(ImageDraw.Draw(m), 0); layers.append(("fill", m))
    img = Image.new("RGB", (W, H), (255, 0, 255))
    if halo:   # soft light-pink halo around the subject (what generators sometimes add)
        hm = layers[0][1].filter(ImageFilter.GaussianBlur(26 * S)).point(lambda v: int(v * 0.45))
        img.paste(Image.new("RGB", (W, H), (255, 190, 255)), (0, 0), hm)
    for name, m in layers:
        col = {"ring": (255, 255, 255), "out": outline, "fill": (60, 120, 210)}[name]
        img.paste(Image.new("RGB", (W, H), col), (0, 0), m)
    img = img.resize((1024, 1536), Image.LANCZOS)
    a = np.asarray(img).astype(np.int16)
    if noise:   # jpeg-like noise on the background like the real sean_talk.png (250,4,252)
        a += rng.integers(-5, 6, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _prop_green():
    img = Image.new("RGB", (800, 800), (0, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([150, 150, 650, 650], fill=(10, 10, 10)); d.ellipse([165, 165, 635, 635], fill=(235, 110, 140))   # pink patty on green
    return img.resize((800, 800), Image.LANCZOS)


def _prop_transparent():
    img = Image.new("RGBA", (600, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([60, 60, 540, 340], fill=(10, 10, 10, 255)); d.ellipse([75, 75, 525, 325], fill=(255, 0, 255, 255))  # magenta plate
    return img


def selftest() -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="prep_selftest_"))
    src = tmp / "assets_gen"
    for k in KINDS:
        (src / k).mkdir(parents=True)
    # sean: idle + talk shifted/arms up (must align) + jump (airborne). jayvee: white outline + halo.
    _figure(halo=True, seed=1).save(src / "characters" / "sean_idle.png")
    _figure(dx=70, dy=-45, arms_up=True, seed=2).save(src / "characters" / "sean_talk.png")
    _figure(air=300, dx=-40, seed=3).save(src / "characters" / "sean_jump.png")
    _figure(white_ring=True, outline=(10, 10, 10), halo=True, seed=4).save(src / "characters" / "jayvee_idle.png")
    _figure(white_ring=True, dx=-60, dy=30, draw_scale=1.0, seed=5).save(src / "characters" / "jayvee_talk.png")
    _figure(seed=6).save(src / "characters" / "joshua_idle.png")            # NOT approved -> must be skipped
    _prop_green().save(src / "props" / "patty_raw.png")
    _prop_transparent().save(src / "props" / "plate.png")
    (src / "APPROVED.txt").write_text("sean_idle\nsean_talk\nsean_jump\njayvee_idle\njayvee_talk\n", encoding="utf-8")

    out, review = tmp / "out", tmp / "review"
    results, sprites, chars, _ = run(src, out, review, selftest=True)
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("  PASS  " if cond else "  FAIL  ") + msg)
        ok &= bool(cond)

    print("\nSELFTEST checks")
    check("joshua_idle" not in results, "unapproved joshua_idle skipped")
    for cid in ("sean_idle", "sean_talk", "jayvee_idle", "jayvee_talk"):
        a = np.asarray(Image.open(out / "characters" / f"{cid}.png"))
        rgb, al = a[..., :3].astype(int), a[..., 3]
        vis = al > 0
        pink = (np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1] > 40) & vis
        if pink.sum():
            ys, xs = np.where(pink); print('     pink px', [(int(x), int(y), tuple(int(c) for c in a[y, x])) for x, y in list(zip(xs, ys))[:4]])
        check(pink.sum() == 0, f"{cid}: no pink/magenta fringe pixels ({int(pink.sum())})")
        solid = Image.fromarray(((al >= 250) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
        stray = ((al > 0) & (al < 250) & (np.asarray(solid) == 0)).sum()
        check(stray == 0, f"{cid}: no halo / stray semi-transparent pixels away from the subject ({int(stray)})")
    # alignment: same canvas + identical feet baseline + same scale
    ims = {i: np.asarray(Image.open(out / "characters" / f"{i}.png"))[..., 3] for i in ("sean_idle", "sean_talk")}
    check(ims["sean_idle"].shape == ims["sean_talk"].shape, "sean idle/talk share one canvas size")
    bottoms = {i: int(np.where(a.max(axis=1) > 128)[0].max()) for i, a in ims.items()}
    check(len(set(bottoms.values())) == 1, f"standing poses: feet baseline identical {bottoms}")
    # airborne
    jump = Image.open(out / "characters" / "sean_jump.png")
    s = chars["sean"]["scale"]
    check(jump.size == (round(1024 * s), round(1536 * s)), f"sean_jump keeps original canvas, scaled by idle factor {s:.3f}: {jump.size}")
    ja = np.asarray(jump)[..., 3]
    jb = int(np.where(ja.max(axis=1) > 128)[0].max())
    check(jb < sprites["sean_jump"]["ground"][1] - 100, "sean_jump feet stay ABOVE the idle ground line (not baseline-aligned)")
    check("pivot" in sprites["sean_jump"] and "ground" in sprites["sean_jump"], f"sean_jump pivot in meta: {sprites['sean_jump']['pivot']}")
    meta = json.loads((out / "characters" / "meta.json").read_text(encoding="utf-8"))
    check(meta["flippable"]["sean"] is False and meta["flippable"]["jayvee"] is True, "meta.json: sean not flippable, jayvee flippable")
    check(any("NOT FLIPPABLE" in n for n in meta["_notes"]), "meta.json carries the Sean no-mirror note")
    # green-key prop
    p = np.asarray(Image.open(out / "props" / "patty_raw.png")).astype(int)
    gsp = ((p[..., 1] - np.maximum(p[..., 0], p[..., 2]) > 40) & (p[..., 3] > 0)).sum()
    check(gsp == 0, f"green-key prop: no green fringe ({int(gsp)})")
    check(p[p[..., 3] > 250][:, 0].mean() > 150 and p.shape[2] == 4, "pink patty kept its pink (not keyed out by the green key)")
    # transparent-PNG prop: alpha used as is (no keying), magenta inside the object survives
    q = np.asarray(Image.open(out / "props" / "plate.png")).astype(int)
    check(q.shape[2] == 4 and q[0, 0, 3] == 0, "transparent prop: corners stay transparent")
    check(((q[..., 0] > 200) & (q[..., 1] < 60) & (q[..., 2] > 200) & (q[..., 3] > 250)).sum() > 100,
          "transparent prop: magenta INSIDE the object is kept (not keyed)")
    chk = np.indices((64, 64)).sum(axis=0) // 8 % 2
    fake = np.where(chk[..., None] == 1, 255, 204).repeat(3, axis=2).astype(np.float32)
    check(looks_like_fake_checkerboard(fake), "fake grey/white checkerboard is detected")
    check(not looks_like_fake_checkerboard(np.full((64, 64, 3), (255, 0, 255), np.float32)), "magenta is not a checkerboard")
    shutil.rmtree(tmp, ignore_errors=True) if ok else print("kept for inspection:", tmp)
    print("SELFTEST", "PASSED" if ok else "FAILED")
    # keep the sheet for the user
    sheet = review / "selftest_sheet.png"
    if sheet.exists() and ok:
        dst = ROOT / "build" / "review" / "selftest_sheet.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(sheet, dst) if sheet.exists() else None
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default=str(C.ASSET_SRC))
    ap.add_argument("--out", default=str(C.GEN_DIR))
    ap.add_argument("--review", default=str(C.REVIEW_DIR))
    ap.add_argument("--preview-unapproved", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--only", help="comma separated ids")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)
    run(Path(a.src), Path(a.out), Path(a.review), preview=a.preview_unapproved,
        only={s.strip() for s in a.only.split(",")} if a.only else None)


if __name__ == "__main__":
    main()
