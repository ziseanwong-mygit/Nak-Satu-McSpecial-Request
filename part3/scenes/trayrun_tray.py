"""S5 tray physics (Pymunk).

The trick that keeps this small: the tray is simulated in ITS OWN frame of reference.
The tray never moves inside the physics space (it is static). Instead, when Sean accelerates,
every item feels the opposite "inertial" force, exactly like a cup sliding on a car dashboard
when the car brakes. So:

    gravity.x = -(Sean's acceleration) * S5_INERTIA      (items slide back when he speeds up)
    gravity.y = -S5_TRAY_GRAVITY  (weaker while he is in the air: the food floats a little)
    landing   = an upward velocity kick on every item    (the food hops)

The load is the SAME as at the end of S4: the orange tray (tray.png) and the S4_ITEMS layout
(fries, sauce, Coke at the back; bun plate in the middle; patty plate and topping plate in front),
just scaled to Sean's hands. The tray is drawn in perspective, so items stand in three ROWS
(back / middle / front). Every row has its own floor line in the physics space, and a collision
filter makes items touch only things in their own row, so a front plate never bumps a back bottle.

Every piece is its own Pymunk body (each bun, each patty, each plate...), so any of them can slide
or bounce off. The thin topping slices of one heap (3 cheese slices etc.) move as one body.
Items that leave the tray are reported by `pop_lost()`; the scene turns them into falling sprites.
On a slip, `spill()` removes the tray and lets everything crash to the floor.
"""
import math
import random
import arcade
import pymunk
from .. import config as C
from .kitchen_stations import tex, rot

SPILL_BIT = 1 << 20                  # collision category of the floor that appears on a slip


def carry_scale():
    """Group scale g of the loaded tray in S5: the same size S4 puts in Sean's hands
    (S4_CARRY_TRAY_W at S4's character scale), adjusted for S5's character scale."""
    w = C.S4_CARRY_TRAY_W * C.S5_SEAN_SCALE / C.S4_CAST_SCALE
    return w / (tex(C.S5_TRAY_TEX).width * C.S4_TRAY[1])


def _keep(aid):
    return C.S4_PILE_KEEP.get(aid, 0.92)


def build_pieces(g):
    """Turn S4_ITEMS (the S4 layout, counter size) into S5 pieces at group scale g.
    Same maths as SpecialRequestScene._make_items, so every piece sits exactly where S4 left it.
    Returns a list of dicts: id, label, gy (row), floor (row floor y), layers (texture, x, y, w, h)."""
    lys, top = [], {}
    for spec in C.S4_ITEMS:                                  # 1. resting height of every piece (S4 rules)
        aid, lx, sc = spec[0], spec[1], spec[3]
        if len(spec) > 5:                                    # rests ON an earlier item
            low = C.S4_ITEMS[spec[5]]
            ly = lys[spec[5]] + tex(low[0]).height * low[3] * _keep(low[0])
        else:                                                # same x = one pile
            ly = top.get(lx, 0.0)
        lys.append(ly)
        top[lx] = ly + tex(aid).height * sc * _keep(aid)

    pieces, owner = [], {}
    for i, spec in enumerate(C.S4_ITEMS):                    # 2. group heaps: an unlabelled slice joins the piece below
        aid, lx, gy, sc, label = spec[:5]
        t = tex(aid)
        layer = dict(tid=aid, x=lx * g, y=lys[i] * g, w=t.width * sc * g, h=t.height * sc * g, keep=_keep(aid))
        if not label and len(spec) > 5:
            owner[i] = owner[spec[5]]
            owner[i]["layers"].append(layer)
        else:
            owner[i] = dict(id=aid, label=label, gy=gy, floor=-gy * C.S4_TRAY[1] * g, layers=[layer])
            pieces.append(owner[i])
    return pieces


class TrayItem:
    """One piece on the tray: a Pymunk box + the texture layer(s) drawn on it."""

    def __init__(self, piece, space, row_bit):
        self.id, self.label, self.gy, self.floor = piece["id"], piece["label"], piece["gy"], piece["floor"]
        self.counted = self.id not in C.S5_UNCOUNTED          # plates are not ingredients
        lay = piece["layers"]
        x0 = min(l["x"] - l["w"] / 2 for l in lay)
        x1 = max(l["x"] + l["w"] / 2 for l in lay)
        y0 = min(l["y"] for l in lay)
        y1 = max(l["y"] + l["h"] * l["keep"] for l in lay)     # the box top = where the next piece rests
        cx = (x0 + x1) / 2
        self.w, self.h = (x1 - x0) * C.S5_PIECE_BOX_W, y1 - y0
        # each layer relative to the box's bottom centre (drawn from its own bottom upwards)
        self.layers = [(l["tid"], l["x"] - cx, l["y"] - y0, l["w"], l["h"]) for l in lay]
        mass = C.S5_PIECE_MASS.get(self.id, C.S5_PIECE_MASS_DEFAULT)
        self.body = pymunk.Body(mass, pymunk.moment_for_box(mass, (self.w, self.h)))
        self.body.position = (cx, self.floor + y0 + self.h / 2 + 0.5)
        self.shape = pymunk.Poly.create_box(self.body, (self.w, self.h), radius=0.5)
        self.shape.friction = C.S5_ITEM_FRICTION
        self.shape.elasticity = 0.05
        self.shape.filter = pymunk.ShapeFilter(categories=row_bit, mask=row_bit | SPILL_BIT)
        space.add(self.body, self.shape)
        self.on_tray = True
        self.fly = 0.0          # intro only: extra height while the item drops onto the tray

    @property
    def icon(self):
        return self.layers[-1][0]

    def draw_at(self, x, y, deg, alpha=255):
        """Draw the piece with its box centre at world (x, y), rotated `deg` (counter-clockwise)."""
        for tid, dx, dy, w, h in self.layers:
            px, py = rot(dx, -self.h / 2 + dy + h / 2, x, y, deg)
            arcade.draw_texture_rect(tex(tid), arcade.XYWH(px, py, w, h), angle=-deg, alpha=alpha)

    def draw(self, ox, oy, tilt, alpha=255):
        """Draw at tray origin (ox, oy) with the tray tilted by `tilt` degrees."""
        b = self.body
        wx, wy = rot(b.position.x, b.position.y + self.fly, ox, oy, tilt)
        self.draw_at(wx, wy, math.degrees(b.angle) + tilt, alpha)


class Tray:
    def __init__(self):
        self.space = pymunk.Space()
        self.space.gravity = (0, -C.S5_TRAY_GRAVITY)
        self.g = carry_scale()
        t = tex(C.S5_TRAY_TEX)
        self.w, self.h = t.width * C.S4_TRAY[1] * self.g, t.height * C.S4_TRAY[1] * self.g   # drawn size
        self.half_w = C.S5_TRAY_FLOOR_HALF * C.S4_TRAY[1] * self.g                          # usable floor
        pieces = build_pieces(self.g)
        rows = sorted({p["gy"] for p in pieces})
        bits = {gy: 1 << k for k, gy in enumerate(rows)}
        self.items = [TrayItem(p, self.space, bits[p["gy"]]) for p in pieces]
        self.walls = []
        st = self.space.static_body
        for gy in rows:                                       # one floor + two rims per row
            mine = [it for it in self.items if it.gy == gy]
            fy = mine[0].floor
            hw = max([self.half_w] + [abs(it.body.position.x) + it.w / 2 + 2 for it in mine])
            lip = C.S5_TRAY_LIP
            for a, b in (((-hw, fy), (hw, fy)), ((-hw, fy), (-hw, fy + lip)), ((hw, fy), (hw, fy + lip))):
                s = pymunk.Segment(st, a, b, 3)
                s.friction = 1.0
                s.filter = pymunk.ShapeFilter(categories=bits[gy], mask=bits[gy])
                self.walls.append(s)
        self.space.add(*self.walls)
        self.spilled = False
        for _ in range(C.S5_SETTLE_STEPS):                    # let the piles settle before the run starts
            self.space.step(1 / 180)
        for it in self.items:
            it.body.velocity, it.body.angular_velocity = (0, 0), 0

    def draw_order(self):
        """Back row first, then front; inside a row in S4 order (a pile from the bottom up)."""
        return sorted(self.items, key=lambda it: it.gy)

    # ---------------------------------------------------------------- per frame
    def step(self, dt, accel_x, airborne, brace):
        """Advance the items. accel_x = Sean's horizontal acceleration (px/s^2)."""
        if dt <= 0:
            return
        if not self.spilled:
            k = C.S5_BRACE_INERTIA if brace else C.S5_INERTIA
            g = C.S5_TRAY_GRAVITY * (C.S5_AIR_GRAVITY if airborne else 1.0)
            self.space.gravity = (-accel_x * k, -g)
        self.space.damping = 0.35 if (brace and not self.spilled) else 0.9   # bracing hands steady the food
        for _ in range(C.S5_SUBSTEPS):               # sub-steps: stable piles at 60 FPS
            self.space.step(dt / C.S5_SUBSTEPS)

    def kick(self, land_speed, brace):
        """Sean just landed: the food hops (much less when he braced)."""
        k = C.S5_BRACE_KICK if brace else C.S5_LAND_KICK
        for it in self.items:
            if it.on_tray:
                vx, vy = it.body.velocity
                it.body.velocity = (vx + random.uniform(-25, 25), vy + abs(land_speed) * k)

    def jiggle(self, kick):
        """Animation revamp: one of Sean's footfalls. Every piece still on the tray gets a tiny upward
        velocity (no sideways push, so steps alone never throw food off)."""
        if self.spilled:
            return
        for it in self.items:
            if it.on_tray:
                vx, vy = it.body.velocity
                it.body.velocity = (vx, vy + kick)

    def toss_one(self, vx, vy):
        """Last-chance catch: the top-most ingredient is thrown off as the price of the save."""
        on = [it for it in self.items if it.on_tray and it.counted]
        if on:
            it = max(on, key=lambda i: i.body.position.y + i.h / 2)
            it.body.velocity = (vx, vy)
            it.body.angular_velocity = random.uniform(-8, 8)

    def pop_lost(self):
        """Items that slid or bounced off the tray since the last call."""
        lost = []
        for it in self.items:
            if it.on_tray and (abs(it.body.position.x) > self.half_w + 26 or it.body.position.y < it.floor - 30):
                it.on_tray = False
                self.space.remove(it.body, it.shape)
                lost.append(it)
        return lost

    @property
    def counted(self):
        return [it for it in self.items if it.counted]

    @property
    def left(self):
        return sum(1 for it in self.counted if it.on_tray)

    # ---------------------------------------------------------------- slip
    def spill(self, vx, floor_dy):
        """Slip: the tray is gone, a floor appears `floor_dy` below it and everything is thrown."""
        self.spilled = True
        self.space.remove(*self.walls)
        floor = pymunk.Segment(self.space.static_body, (-4000, floor_dy), (4000, floor_dy), 4)
        floor.friction, floor.elasticity = 0.9, 0.35
        floor.filter = pymunk.ShapeFilter(categories=SPILL_BIT)
        self.space.add(floor)
        self.space.gravity = (0, -C.S5_TRAY_GRAVITY)
        for it in self.items:
            if it.on_tray:
                it.body.velocity = (vx * 0.5 + random.uniform(-160, 260), random.uniform(620, 980))
                it.body.angular_velocity = random.uniform(-9, 9)
                it.shape.elasticity = 0.45
