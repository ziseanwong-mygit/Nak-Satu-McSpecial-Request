"""Headless check of the animation revamp (core/animator.py + the ANIM block in config.py). No window needed.

    python tests/anim_check.py            run every check, print PASS/FAIL, write strips to build/anim_review/
    python tests/anim_check.py --measure  also print the measured ANIM_FRAME_DX / ANIM_FRAME_SCALE values

For each character it drives an Animator (the same object Actor/CastActor use) through: walk right, walk
left, stand, talk (idle pose and talk-hold pose), blink, pose change, and logs which asset id is chosen.
Checks:
  walk     frames advance by DISTANCE (same px per frame at slow and fast speeds), follow the clip order,
           never show the same image twice in a row, and the two contact frames of a cycle differ
  facing   Sean is never mirrored (walking left = no frames, the old shuffle); Jayvee / Xue Xian are
           mirrored only when moving against their art's facing
  talk     the mouth flaps only between two images of the SAME body (< 8% pixels differ after normalising)
  blink    blink art only on the idle pose, only if it exists, never while walking or talking
  fade     a pose change gives two layers for ANIM_XFADE_S, then one
  fallback with the new frames hidden, everything falls back to the single pose PNGs
  align    every walk / mouth frame, after ANIM_FRAME_DX / _SCALE, has its head + chest within a few px of idle
Frame strips (as the game positions them, red = feet line, blue = idle centre line) go to build/anim_review/.
"""
import sys, pathlib, random
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
from PIL import Image, ImageDraw
from part3 import config as C
from part3.core import animator as A
from part3.core.assets import get_assets

OUT = ROOT / "build" / "anim_review"
OUT.mkdir(parents=True, exist_ok=True)
CHAR_DIR = C.GEN_DIR / "characters"
CAST = ("sean", "jayvee", "xuexian", "joshua")
WALK_POSE = {"sean": "idle", "jayvee": "idle", "xuexian": "run", "joshua": "idle"}
fails, notes = [], []


def check(ok, msg):
    (notes if ok else fails).append(("PASS " if ok else "FAIL ") + msg)
    print(("  PASS " if ok else "  FAIL ") + msg)


# ---------------------------------------------------------------- image measuring (PIL only)
_img = {}


def img(aid):
    if aid not in _img:
        _img[aid] = np.array(Image.open(CHAR_DIR / f"{aid}.png").convert("RGBA")).astype(int)
    return _img[aid]


def body_centre(aid):
    """x of the head + chest (top 60% of the figure, sweat drops ignored): steady while legs swing."""
    a = img(aid)
    op = (a[..., 3] > 128) & ~((a[..., 2] > 180) & (a[..., 0] < 150))
    ys, xs = np.nonzero(op)
    top, bot = ys.min(), ys.max()
    band = op[top:int(top + 0.6 * (bot - top))]
    return np.nonzero(band)[1].mean(), top, bot


def placed(aid, mirror=False):
    """The frame as the game draws it: frame scale about the canvas centre (feet line kept), + ANIM_FRAME_DX."""
    im = Image.open(CHAR_DIR / f"{aid}.png").convert("RGBA")
    if mirror:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    k = C.ANIM_FRAME_SCALE.get(aid, 1.0)
    W, H = im.size
    if k != 1.0:
        im = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
    dx = C.ANIM_FRAME_DX.get(aid, 0) * (-1 if mirror else 1)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # bottom of the scaled image stays on the canvas bottom (the Actor anchors the rectangle's bottom)
    canvas.paste(im, (round((W - im.width) / 2 + dx), H - im.height), im)
    return canvas


def measured_dx(aid, ref):
    """Canvas px to add so `aid` (after its frame scale) lines up with `ref`."""
    c, _, _ = body_centre(aid)
    W = img(aid).shape[1]
    k = C.ANIM_FRAME_SCALE.get(aid, 1.0)
    cref, _, _ = body_centre(ref)
    return cref - (W / 2 + (c - W / 2) * k)


def measured_scale(aid, ref):
    _, t, b = body_centre(aid)
    _, tr, br = body_centre(ref)
    return (br - tr) / (b - t)


def diff_pct(a_id, b_id, slack=2):
    """% of figure pixels that differ, after the best shift of up to `slack` px (a 1 px nudge between two
    ChatGPT edits is invisible on screen but would otherwise count every outline pixel)."""
    a, b = np.array(placed(a_id)).astype(int), np.array(placed(b_id)).astype(int)
    d0 = np.abs(a - b).max(-1) > 40
    m0 = (a[..., 3] > 128) | (b[..., 3] > 128)
    best = 100 * d0[m0].mean()
    if best < 8.0:                     # already the same body without shifting: skip the slow search
        return best
    for sy in range(-slack, slack + 1):
        for sx in range(-slack, slack + 1):
            bb = np.roll(np.roll(b, sy, 0), sx, 1)
            d = np.abs(a - bb).max(-1) > 40
            m = (a[..., 3] > 128) | (bb[..., 3] > 128)
            best = min(best, 100 * d[m].mean())
    return best


# ---------------------------------------------------------------- driving the Animator
def drive(an, pose, frames, dx_per_frame=0.0, talking=False, dt=1 / 60):
    """Run `frames` updates; returns [(asset id, mirror, contact, n_layers)] as drawn each frame."""
    log = []
    for _ in range(frames):
        an.update(dt, dx_per_frame, talking)
        layers = an.layers(pose)
        aid, mirror, _ = layers[-1]
        log.append((aid, mirror, an.contact, len(layers)))
    return log


def runs(ids):
    """Collapse a per-frame id list into [(id, count)] (what was on screen, in order)."""
    out = []
    for i in ids:
        if out and out[-1][0] == i:
            out[-1][1] += 1
        else:
            out.append([i, 1])
    return out


def check_walk(name):
    pose = WALK_POSE[name]
    an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    clip = an._walk_clip(pose)
    frames = A.clip_frames(clip) if clip else []
    print(f"\n== {name}: walk clip {clip} = {frames}")
    if len(frames) < 2:
        log = drive(an, pose, 120, 8.0)
        check(all(not f[1] for f in log), f"{name}: no walk frames -> pose shown, never mirrored")
        return
    for direction in (1, -1):
        an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
        log = drive(an, pose, 240, 10.0 * direction)        # 600 px/s
        walking = [f for f in log if f[0] in frames]
        mir = {f[1] for f in walking}
        way = "right" if direction > 0 else "left"
        print(f"  walk {way}: {[(i, n) for i, n in runs([f[0] + ('~' if f[1] else '') for f in log])][:14]}")
        if name in C.NO_FLIP:
            if way != C.ANIM_FACING[name]:
                own = A.clip_frames(C.ANIM_LEFT_CLIPS.get(clip, "")) if clip else []   # its own drawn left-walk frames
                shown = [f for f in log if f[0] in own]
                if len(own) >= 2:
                    seq = [r[0] for r in runs([f[0] for f in shown])]
                    check(shown and not any(f[1] for f in log), f"{name} walking {way}: own left frames {own}, never mirrored")
                    check(all(a != b for a, b in zip(seq, seq[1:])), f"{name} walking {way}: never the same image twice in a row")
                else:
                    check(not any(f[1] for f in log), f"{name} walking {way}: no frames, never mirrored (shuffle)")
            else:
                check(walking and mir == {False}, f"{name} walking {way}: frames, not mirrored")
            continue
        want = way != C.ANIM_FACING.get(name, "front")
        check(walking and mir == {want}, f"{name} walking {way}: frames {'mirrored' if want else 'as drawn'}")
        seq = [r[0] for r in runs([f[0] for f in walking])]
        check(all(a != b for a, b in zip(seq, seq[1:])), f"{name} walking {way}: never the same image twice in a row")
        order = frames * 8
        k = order.index(seq[0])
        check(seq[:len(frames) * 2] == order[k:k + len(frames) * 2], f"{name} walking {way}: plays the clip order")
        contacts = [r[0] for r in runs([f[0] for f in walking if f[2]])]
        check(len(set(contacts[:2])) == 2, f"{name} walking {way}: the two contact frames differ {contacts[:2]}")
    # distance, not time: frames per px equal at 300 and 900 px/s
    per_px = []
    for v in (5.0, 15.0):
        an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
        log = drive(an, pose, int(1800 / v), v)
        per_px.append(len(runs([f[0] for f in log])) / 1800)
    check(abs(per_px[0] - per_px[1]) / per_px[0] < 0.2, f"{name}: frame changes per px slow/fast = {per_px[0]:.4f}/{per_px[1]:.4f}")
    strip(name, frames)


def check_talk(name):
    an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    drive(an, "idle", 30)
    log = drive(an, "idle", 180, talking=True)
    shown = [r[0] for r in runs([f[0] for f in log])]
    ids = sorted(set(f[0] for f in log[int(C.ANIM_XFADE_S * 60) + 2:]))
    print(f"\n== {name}: talk on idle -> {ids}  ({len(shown)} changes in 3 s)")
    check(not any(f[1] for f in log), f"{name} talking: never mirrored")
    if len(ids) == 2:
        d = diff_pct(*ids)
        check(d < 8.0, f"{name} talking: mouth pair {ids} is the same body ({d:.1f}% px differ)")
    else:
        check(len(ids) == 1, f"{name} talking: holds one pose {ids}")
    an.update(1 / 60, 0, False)


def check_blink(name):
    have = get_assets().has
    an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    seen = {"idle": set(), "walk": set(), "talk": set(), "other": set()}
    random.seed(1)
    for _ in range(60 * 12):
        for _ in drive(an, "idle", 1):
            pass
        seen["idle"].add(an.shown[0])
    an2 = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    seen["talk"] = {f[0] for f in drive(an2, "idle", 60 * 12, talking=True)}
    an3 = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    other = "think" if name == "sean" else "thumbs" if name != "jayvee" else "excited"
    seen["other"] = {f[0] for f in drive(an3, other, 60 * 12)}
    blink = f"{name}_idle_blink"
    print(f"\n== {name}: blink art {'exists' if have(blink) else 'missing'}; idle shows {sorted(seen['idle'])}")
    if have(blink) and blink in C.ANIM_BLINK_SKIP:
        check(blink not in seen["idle"], f"{name}: blink art switched off by ANIM_BLINK_SKIP")
    elif have(blink):
        check(blink in seen["idle"], f"{name}: blinks on idle")
        d = diff_pct(f"{name}_idle", blink)
        if d < 8.0:
            check(True, f"{name}: blink frame is the same body ({d:.1f}% px differ)")
        else:                    # approved by Sean, but more than the eyes changed: say so, don't fail
            print(f"  WARN {name}: blink frame changes more than the eyes ({d:.1f}% px differ) - check it on screen")
    check(blink not in seen["talk"] and blink not in seen["other"], f"{name}: no blink while talking or in other poses")


def check_fade(name):
    an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
    drive(an, "idle", 20)
    other = {"sean": "think", "jayvee": "excited", "xuexian": "thumbs", "joshua": "thumbs"}[name]
    log = drive(an, other, 20)
    two = sum(1 for f in log if f[3] == 2)
    want = int(C.ANIM_XFADE_S * 60)
    check(abs(two - want) <= 1 and log[-1][3] == 1, f"{name}: pose change cross-fades {two} frames (~{want}) then 1 layer")


def check_fallback():
    """Hide every revamp frame: the game must look like before (single PNGs)."""
    print("\n== fallback with the new frames hidden")
    a = get_assets()
    hidden = {k: v for k, v in a._index.items() if any(k.startswith(p) for p in (
        "sean_walk_c", "sean_walk_d", "jayvee_walk_c", "jayvee_walk_d", "xuexian_run_", "xuexian_idle_open",
        "xuexian_talk_shut", "joshua_idle_open")) or k.endswith("_blink")}
    for k in hidden:
        del a._index[k]
    try:
        for name in CAST:
            an = A.Animator(name, C.ANIM_STRIDE_REF_SCALE)
            ids = {f[0] for f in drive(an, WALK_POSE[name], 120, 10.0)} | {f[0] for f in drive(an, "idle", 180, talking=True)}
            check(all(a.has(i) for i in ids), f"{name}: only existing art without the new frames {sorted(ids)}")
    finally:
        a._index.update(hidden)


def check_align(measure):
    print("\n== frame alignment against <name>_idle (head + chest centre, canvas px)")
    ids = sorted(set(sum((A.clip_frames(c) for c in C.ANIM_CLIPS), [])) | set(C.ANIM_FRAME_DX) | set(C.ANIM_FRAME_SCALE))
    for aid in ids:
        if not get_assets().has(aid):
            continue
        ref = aid.split("_")[0] + "_idle"
        dx = measured_dx(aid, ref) - C.ANIM_FRAME_DX.get(aid, 0)
        sc = measured_scale(aid, ref) if aid in C.ANIM_FRAME_SCALE or "_open" in aid or "_shut" in aid else 1.0
        if measure:
            print(f"    {aid:20s} measured ANIM_FRAME_DX = {measured_dx(aid, ref) + 0:6.0f}   height ratio {measured_scale(aid, ref):.3f}")
        check(abs(dx) <= C.ANIM_ALIGN_TOL_PX, f"{aid}: body {dx:+.0f} px from idle after ANIM_FRAME_DX")
    for aid, k in C.ANIM_FRAME_SCALE.items():
        ref = aid.split("_")[0] + "_idle"
        r = measured_scale(aid, ref) / k
        check(abs(r - 1) < 0.02, f"{aid}: height after ANIM_FRAME_SCALE = {r * 100:.1f}% of idle")


def strip(name, frames):
    """Frames placed as the game places them, side by side, with the feet line and the idle centre line."""
    ref = f"{name}_idle"
    W = img(ref).shape[1]
    s = 300 / img(ref).shape[0]
    cells = [placed(ref)] + [placed(f) for f in frames]
    cells = [c.resize((int(c.width * s), int(c.height * s))) for c in cells]
    out = Image.new("RGB", (sum(c.width + 8 for c in cells), cells[0].height + 18), (236, 236, 226))
    d = ImageDraw.Draw(out)
    x = 0
    cx_ref = body_centre(ref)[0] * s
    for c, label in zip(cells, ["idle"] + frames):
        out.paste(c, (x, 0), c)
        d.line([(x + cx_ref, 0), (x + cx_ref, c.height)], fill=(60, 90, 255), width=1)
        d.text((x + 2, c.height + 4), label.replace(name + "_", ""), fill=(0, 0, 0))
        x += c.width + 8
    fy = (body_centre(ref)[2]) * s
    d.line([(0, fy), (out.width, fy)], fill=(255, 0, 0), width=1)
    out.save(OUT / f"strip_{name}.png")
    gif = [placed(f).resize((int(W * s), int(img(ref).shape[0] * s))) for f in frames]
    bg = [Image.alpha_composite(Image.new("RGBA", g.size, (236, 236, 226, 255)), g).convert("P") for g in gif]
    bg[0].save(OUT / f"walk_{name}.gif", save_all=True, append_images=bg[1:], duration=110, loop=0)


def shoe_centres(aid):
    """x centres of the blue shoes in the bottom of a frame (Sean's sneakers)."""
    a = img(aid)
    op = a[..., 3] > 128
    bot = np.nonzero(op)[0].max()
    shoe = op & (a[..., 2] > 120) & (a[..., 2] - a[..., 0] > 40)
    shoe[:int(bot - 140)] = False
    cols = np.nonzero(np.bincount(np.nonzero(shoe)[1], minlength=a.shape[1]) > 3)[0]
    groups = np.split(cols, np.nonzero(np.diff(cols) > 15)[0] + 1)
    return sorted(g.mean() for g in groups if len(g))


def check_carry():
    """Tray carry (S4/S5): the palm table matches the art, the body alignment holds, the stride matches."""
    print("\n== tray carry (CARRY_ANCHORS vs tools/measure_hands.py)")
    sys.path.insert(0, str(ROOT / "tools"))
    import json
    import measure_hands as M
    meta = json.loads((CHAR_DIR / "meta.json").read_text(encoding="utf-8"))["sprites"]
    ref = C.CARRY_ANCHORS[C.CARRY_BODY_REF]
    for aid, want in C.CARRY_ANCHORS.items():
        if not get_assets().has(aid):
            print(f"  (skip {aid}: no art)")
            continue
        got = M.measure(aid, meta)[-1]
        check(all(abs(g - w) <= 3 for g, w in zip(got, want)), f"{aid}: anchors {want} = measured {got}")
        body_after = got[2] + (ref[2] - want[2])
        check(abs(body_after - ref[2]) <= C.ANIM_ALIGN_TOL_PX, f"{aid}: body {body_after - ref[2]:+d} px from sean_carry after alignment")
        palm_dx = got[0] + (ref[2] - want[2]) - ref[0]
        if aid == "sean_jump":         # old art, arms out to one side: only used if sean_jump_carry is missing
            print(f"  NOTE sean_jump (fallback only): palms {palm_dx:+d} px sideways; the tray follows them there")
            continue
        check(abs(palm_dx) <= 20, f"{aid}: palms {palm_dx:+d} px sideways from sean_carry's (the tray follows them)")
    # stride: the planted shoe travels (front shoe of run_a -> back shoe of run_c) = one world step
    if all(get_assets().has(f"sean_run_{c}") for c in "ac"):
        a, c = shoe_centres("sean_run_a"), shoe_centres("sean_run_c")
        sa = C.CARRY_ANCHORS["sean_run_a"][2]
        sc_ = C.CARRY_ANCHORS["sean_run_c"][2]
        travel = (a[-1] - sa) - (c[0] - sc_)                  # relative to the body, sprite px
        step = travel * C.S5_SEAN_SCALE
        slide = step - C.CARRY_STEP_LEN
        check(abs(slide) <= 6, f"S5 stride: planted shoe moves {step:.0f} px per step, CARRY_STEP_LEN {C.CARRY_STEP_LEN:.0f} (slide {slide:+.0f})")
    check("sean" in C.NO_FLIP, "Sean is in NO_FLIP (the S5 code never flips him)")


def check_mouth_pairs():
    """Every ANIM_MOUTH pair (incl. the emotion poses) is the same body: only the mouth changes."""
    print("\n== mouth pairs (ANIM_MOUTH)")
    for pose, (shut, opened) in sorted(C.ANIM_MOUTH.items()):
        if not (get_assets().has(shut) and get_assets().has(opened)):
            print(f"  (skip {pose}: art missing, the pose keeps the nod)")
            continue
        d = diff_pct(shut, opened)
        check(d < 8.0, f"{pose}: {shut} / {opened} same body ({d:.1f}% px differ)")


def main():
    measure = "--measure" in sys.argv
    random.seed(0)
    print("ANIM_ON =", C.ANIM_ON, "(this check drives the Animator directly; the flag only switches the actors)")
    for name in CAST:
        check_walk(name)
        check_talk(name)
        check_blink(name)
        check_fade(name)
    check_fallback()
    check_align(measure)
    check_carry()
    check_mouth_pairs()
    print(f"\n{len(notes)} passed, {len(fails)} failed")
    for f in fails:
        print("  " + f)
    print(f"strips + GIFs: {OUT}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
