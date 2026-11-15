"""WalkCycle: frame-by-frame walk / run animation (like a sprite sheet with N poses in a row).

Where the frames come from, best first:
  1. a real sprite sheet from ChatGPT, e.g. id "sean_run_sheet": N equal poses side by side
  2. separate approved frames, e.g. "sean_run_a", "sean_run_b", ...
  3. BAKED frames: built once at load time from ONE approved standing pose with a leg rig.
     The pose is cut (in memory only, the file is never changed) into the body and the two legs
     below the shorts. For every frame the legs are rotated about the hip with opposite phases
     (one swings forward while the other pushes back), the back leg lifts at mid-swing, and the
     frame is lowered so the lowest shoe stays on the floor (that gives the natural up/down bob).
     This is the "rig, no redraw" walk from docs/03: the art is only cut, rotated and moved.

Usage:
    cycle = WalkCycle("sean", base_pose="sean_carry", frames=8)
    tex = cycle.frame(phase)        # phase 0..1 = one full stride (two steps)
"""
import json
import math
from PIL import Image
import arcade
from .. import config as C
from .assets import get_assets


def _feet_from_meta(sprite_id, img):
    """Feet point (x, y) of a prepared character pose, written by tools/prep_assets.py."""
    try:
        meta = json.loads((C.GEN_DIR / "characters" / "meta.json").read_text(encoding="utf-8"))
        return tuple(meta["sprites"][sprite_id]["feet"])
    except (OSError, KeyError, ValueError):
        return img.width / 2, img.height - C.WALK_SHEET_FEET_PAD


class WalkCycle:
    def __init__(self, name, base_pose, frames=None):
        self.name, self.base_pose = name, base_pose
        self.n = frames or C.WALK_FRAMES
        self.baked = False
        self.ids = None                      # asset id per frame (separate frames only): the tray finds the palms by id
        self.drops = None                    # per frame: how far the body sank (px), baked frames only
        self.textures = self._from_sheet() or self._from_frames() or self._bake()
        self.n = len(self.textures)
        self.drops = self.drops or [0.0] * self.n
        self.source = self._source

    def feet(self):
        """Where the shoes touch the floor inside a frame (texture px from the top-left)."""
        return self._feet

    def index(self, phase) -> int:
        """Frame number for `phase` (0..1 = one stride; a decreasing phase plays it backwards)."""
        return int((phase % 1.0) * self.n) % self.n

    def frame(self, phase) -> arcade.Texture:
        return self.textures[self.index(phase)]

    def body_offset(self, phase) -> float:
        """Extra px to lower the WHOLE sprite (drawn frames; baked frames have the drop in the image)."""
        return 0.0 if self.baked else self.drops[self.index(phase)]

    def drop(self, phase) -> float:
        """How far the body is lowered in this frame (so things held in the hands can follow)."""
        return self.drops[self.index(phase)]

    # ---------------------------------------------------------------- 1. real sprite sheet
    def _from_sheet(self):
        a = get_assets()
        sid = f"{self.name}_run_sheet"
        if not a.has(sid):
            return None
        img = Image.open(a._index[sid]).convert("RGBA")
        n = C.WALK_SHEET_FRAMES.get(sid, self.n)
        fw = img.width // n
        self._source = sid
        self._feet = (fw / 2, img.height - C.WALK_SHEET_FEET_PAD)
        return [arcade.Texture(img.crop((i * fw, 0, (i + 1) * fw, img.height)), hash=f"{sid}:{i}") for i in range(n)]

    # ---------------------------------------------------------------- 2. separate frames
    def _from_frames(self):
        a = get_assets()
        ids = [f"{self.name}_run_{c}" for c in "abcdefgh"]
        ids = [i for i in ids if a.has(i)]
        if len(ids) < 2:
            return None
        self._source = ",".join(ids)
        self.ids = ids
        frames = [a.texture(i) for i in ids]
        self._feet = _feet_from_meta(ids[0], frames[0].image)
        # drawn frames keep the upper body still: add a small bob, lower on the contact
        # frames (a, c: both feet down) than on the passing frames (b, d: one knee up)
        self.drops = [C.WALK_FRAME_BOB if i % 2 == 0 else 0.0 for i in range(len(frames))]
        return frames

    # ---------------------------------------------------------------- 3. baked leg rig
    def _bake(self):
        a = get_assets()
        self._source = f"baked from {self.base_pose}"
        self.baked = True
        if not a.has(self.base_pose):
            self._feet = (150, 600)
            return [a.texture(self.base_pose, (300, 600))]           # placeholder, still runs
        img = Image.open(a._index[self.base_pose]).convert("RGBA")
        spec = C.WALK_RIG[self.base_pose]
        # x positions in WALK_RIG are relative to the feet point from meta.json, so a re-prepped
        # image with a wider canvas still cuts in the right place
        fx0, feet_y = _feet_from_meta(self.base_pose, img)
        cut, split = spec["hem_y"], int(fx0 + spec["split_dx"])
        overlap = spec["overlap"]
        body = img.crop((0, 0, img.width, cut + overlap))
        legs = []
        for side, (x0, x1) in (("left", (0, split)), ("right", (split, img.width))):
            leg = Image.new("RGBA", img.size)
            leg.paste(img.crop((x0, cut - overlap, x1, img.height)), (x0, cut - overlap))
            hip = (fx0 + spec["hip_dx"][side], cut)
            legs.append((leg, hip))

        pad = spec["pad"]                                  # room for the feet swinging out
        W, H = img.width + 2 * pad, img.height + pad
        self._feet = (fx0 + pad, feet_y)
        frames, self.drops = [], []
        for i in range(self.n):
            ph = i / self.n * math.tau
            canvas = Image.new("RGBA", (W, H))
            lowest = 0
            parts = []
            for k, (leg, hip) in enumerate(legs):
                # The sprite faces the camera, so a stride reads best as a JOG: the legs take turns.
                # up = 0..1 while this leg is in the air (the other one is planted and carries Sean).
                s = math.sin(ph + k * math.pi)             # the two legs are half a stride apart
                up, push = max(0.0, s), max(0.0, -s)
                ang = spec["swing_deg"] * up - spec["push_deg"] * push      # + = shoe forward (right)
                lift = spec["lift_px"] * up
                fold = 1.0 - spec["fold"] * up             # knee bends: the lifted leg looks shorter
                if fold < 0.999:                           # squash the leg towards the hip
                    lw, lh = leg.size
                    top = hip[1] - overlap
                    part = leg.crop((0, top, lw, lh)).resize((lw, max(1, int((lh - top) * fold))), Image.BICUBIC)
                    leg = Image.new("RGBA", leg.size)
                    leg.paste(part, (0, top))
                rl = leg.rotate(ang, resample=Image.BICUBIC, center=hip)
                parts.append((rl, -lift))
                leg_len = (feet_y - hip[1]) * fold         # lowest point of this shoe after the moves
                lowest = max(lowest, hip[1] + leg_len * math.cos(math.radians(ang)) - lift)
            drop = feet_y - lowest                         # keep the planted shoe on the floor
            self.drops.append(drop)
            for rl, dy in parts:                           # legs first, the shorts cover the seam
                canvas.alpha_composite(rl, (pad, int(round(drop + dy))))
            canvas.alpha_composite(body, (pad, int(round(drop))))
            frames.append(arcade.Texture(canvas, hash=f"walk:{self.base_pose}:{i}"))
        return frames

    def save_preview(self, path):
        """Write all frames side by side (like a sprite sheet) for review."""
        imgs = [t.image for t in self.textures]
        sheet = Image.new("RGBA", (sum(i.width for i in imgs), max(i.height for i in imgs)), (200, 200, 200, 255))
        x = 0
        for im in imgs:
            sheet.alpha_composite(im, (x, 0))
            x += im.width
        sheet.save(path)
