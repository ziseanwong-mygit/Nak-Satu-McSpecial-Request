"""S5 tray physics (Pymunk).

The trick that keeps this small: the tray is simulated in ITS OWN frame of reference.
The tray never moves inside the physics space (it is a static line at y = 0). Instead, when
Sean accelerates, every item feels the opposite "inertial" force, exactly like a cup sliding
on a car dashboard when the car brakes. So:

    gravity.x = -(Sean's acceleration) * S5_INERTIA      (items slide back when he speeds up)
    gravity.y = -S5_TRAY_GRAVITY  (weaker while he is in the air: the food floats a little)
    landing   = an upward velocity kick on every item    (the food hops)

Items that leave the tray are reported by `pop_lost()`; the scene turns them into falling
sprites. On a slip, `spill()` removes the tray and lets everything crash to the floor.
"""
import math
import random
import pymunk
from .. import config as C
from .kitchen_stations import tex, rot


class TrayItem:
    def __init__(self, spec, space):
        self.spec = spec
        w, h = spec["box"]
        self.body = pymunk.Body(spec["mass"], pymunk.moment_for_box(spec["mass"], (w, h)))
        self.body.position = (spec["x"], h / 2 + 2)
        self.shape = pymunk.Poly.create_box(self.body, (w, h), radius=1.5)
        self.shape.friction = C.S5_ITEM_FRICTION
        self.shape.elasticity = 0.05
        space.add(self.body, self.shape)
        self.on_tray = True
        self.fly = 0.0          # intro only: extra height while the item drops onto the tray

    def draw(self, ox, oy, tilt, alpha=255):
        """Draw at tray origin (ox, oy) with the tray tilted by `tilt` degrees."""
        import arcade
        b = self.body
        ang = math.degrees(b.angle) + tilt
        _, h = self.spec["box"]
        y = -h / 2                                   # stack the textures from the bottom of the box upwards
        for i, tid in enumerate(self.spec["tex"]):
            t = tex(tid)
            tw, th = t.width * self.spec["scale"], t.height * self.spec["scale"]
            lx, ly = rot(0, y + th / 2, 0, 0, math.degrees(b.angle))      # inside the item
            wx, wy = rot(b.position.x + lx, b.position.y + ly + self.fly, ox, oy, tilt)
            arcade.draw_texture_rect(t, arcade.XYWH(wx, wy, tw, th), angle=-ang, alpha=alpha)
            y += th * 0.5                            # the next texture overlaps the one below (patty sits in the plate)


class Tray:
    def __init__(self):
        self.space = pymunk.Space()
        self.space.gravity = (0, -C.S5_TRAY_GRAVITY)
        self.half_w = tex("sean_carry_tray").width * C.S5_TRAY_SCALE / 2
        hw, lip = self.half_w, C.S5_TRAY_LIP
        st = self.space.static_body
        self.walls = [pymunk.Segment(st, (-hw, 0), (hw, 0), 3),          # the tray surface
                      pymunk.Segment(st, (-hw, 0), (-hw, lip), 3),       # rims
                      pymunk.Segment(st, (hw, 0), (hw, lip), 3)]
        for s in self.walls:
            s.friction = 1.0
        self.space.add(*self.walls)
        self.items = [TrayItem(spec, self.space) for spec in C.S5_ITEMS]
        self.spilled = False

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
        for _ in range(3):                           # 3 sub-steps: stable stacking at 60 FPS
            self.space.step(dt / 3)

    def kick(self, land_speed, brace):
        """Sean just landed: the food hops (much less when he braced)."""
        k = C.S5_BRACE_KICK if brace else C.S5_LAND_KICK
        for it in self.items:
            if it.on_tray:
                vx, vy = it.body.velocity
                it.body.velocity = (vx + random.uniform(-25, 25), vy + abs(land_speed) * k)

    def toss_one(self, vx, vy):
        """Last-chance catch: the top-most item is thrown off as the price of the save."""
        on = [it for it in self.items if it.on_tray]
        if on:
            it = max(on, key=lambda i: i.body.position.y)
            it.body.velocity = (vx, vy)
            it.body.angular_velocity = random.uniform(-8, 8)

    def pop_lost(self):
        """Items that slid or bounced off the tray since the last call."""
        lost = []
        for it in self.items:
            if it.on_tray and (abs(it.body.position.x) > self.half_w + 26 or it.body.position.y < -30):
                it.on_tray = False
                self.space.remove(it.body, it.shape)
                lost.append(it)
        return lost

    @property
    def left(self):
        return sum(1 for it in self.items if it.on_tray)

    # ---------------------------------------------------------------- slip
    def spill(self, vx, floor_dy):
        """Slip: the tray is gone, a floor appears `floor_dy` below it and everything is thrown."""
        self.spilled = True
        self.space.remove(*self.walls)
        floor = pymunk.Segment(self.space.static_body, (-4000, floor_dy), (4000, floor_dy), 4)
        floor.friction, floor.elasticity = 0.9, 0.35
        self.space.add(floor)
        self.space.gravity = (0, -C.S5_TRAY_GRAVITY)
        for it in self.items:
            if it.on_tray:
                it.body.velocity = (vx * 0.5 + random.uniform(-160, 260), random.uniform(620, 980))
                it.body.angular_velocity = random.uniform(-9, 9)
                it.shape.elasticity = 0.45
