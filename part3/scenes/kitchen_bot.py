"""Demo bot for S3 (python tools/record.py --scene 3 --demo). It is a stand-in PLAYER, not a cheat:
it only moves the shared Mouse object and calls scene.press()/release(), exactly what the OS mouse does.

Each task is a Python generator: every `yield` hands control back for one frame, so a task like
"grab the basket, drag it into the oil, let go" reads top to bottom.
"""
import math
from .. import config as C
from ..core.tween import clamp


class KitchenBot:
    def __init__(self, scene):
        self.s = scene
        self.gen = None
        self.dt = 1 / 60
        self.idle_t = 0.0

    def update(self, dt):
        self.dt = dt
        if self.gen is None:
            self.gen = self.choose()
        if self.gen is None:
            self.idle_t += dt                       # nothing to do: the hands hover over the counter
            self.s.mouse.x += math.sin(self.idle_t * 1.5) * 40 * dt
            return
        try:
            next(self.gen)
        except StopIteration:
            self.gen = None

    # ---- the decision list: urgent skills first ----
    def choose(self):
        s, f, g, so = self.s, self.s.fryer, self.s.griddle, self.s.soda
        lo, hi = C.S3_FRY_GOLD
        if f.loaded and f.state == "oil" and not f.held and f.done >= lo + 0.01:
            return self.free_hands(self.lift_fries())
        needs_spatula = any(p and p.mode == "cook" and p.dy == 0 and (p.s[p.down] >= 0.35) for p in g.patties)
        if needs_spatula and not g.has_spatula:
            return self.pick_spatula()
        for i, p in enumerate(g.patties):
            if p and p.mode == "cook" and p.dy == 0:
                if p.verdict == "cooked" and p.hi <= 0.80 and p.lo >= 0.505:
                    return self.collect(i)
        for i, p in enumerate(g.patties):
            if p and p.mode == "cook" and p.dy == 0 and p.flips == 0 and p.s[p.down] >= 0.45:
                return self.flip(i)
        if f.loaded and f.state == "oil" and f.stick >= 0.6 and not f.held:
            return self.free_hands(self.shake())
        if so.cup_ready and so.flavor and so.total < C.S3_SODA_OK[0] and not so.pouring:
            return self.free_hands(self.pour())
        if f.loaded and f.state == "rest" and not f.held:
            return self.free_hands(self.lower_fries())
        return None

    def urgent(self):
        """Something on another station is about to spoil: a good player drops the soda and rescues it."""
        f, g = self.s.fryer, self.s.griddle
        if f.loaded and f.state == "oil" and f.done >= 0.72:
            return True
        return any(p and p.mode == "cook" and (p.hi >= 0.74 or (p.verdict == "cooked" and p.hi >= 0.7)) for p in g.patties)

    # ---- helpers ----
    def goto(self, x, y, speed=None):
        speed = speed or C.S3_BOT_SPEED
        m = self.s.mouse
        while True:
            dx, dy = x - m.x, y - m.y
            dist = math.hypot(dx, dy)
            step = speed * self.dt
            if dist <= step:
                m.x, m.y = x, y
                return
            m.x += dx / dist * step
            m.y += dy / dist * step
            yield

    def wait(self, seconds):
        t = 0.0
        while t < seconds:
            t += self.dt
            yield

    def free_hands(self, task):
        """Same rule as the player: hang the spatula back on its hook before using another station."""
        if self.s.griddle.has_spatula:
            yield from self.pick_spatula()
        yield from task

    # ---- tasks ----
    def grip(self):
        """Where the basket handle's grip is (the only part the player can grab)."""
        f = self.s.fryer
        _, a, b = f.handle_pts(f.bx, f.by, f.bw, f.bh)
        return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2

    def lower_fries(self):
        f = self.s.fryer
        yield from self.goto(*self.grip())
        self.s.press()
        yield from self.wait(0.08)
        yield from self.goto(f.bx, f.y_oil - 12, 1700)
        yield from self.wait(0.1)
        self.s.release()

    def lift_fries(self):
        f = self.s.fryer
        yield from self.goto(*self.grip())
        self.s.press()
        yield from self.wait(0.05)
        yield from self.goto(f.bx, f.y_rest + 20, 1500)
        self.s.release()

    def shake(self):
        f = self.s.fryer
        gx, gy = self.grip()
        yield from self.goto(gx, gy)
        self.s.press()
        yield from self.wait(0.06)
        t, sign = 0.0, 1
        while t < 0.9 and f.stick > 0.15 and not self.urgent():               # wiggle until the fries come loose
            yield from self.goto(gx + sign * 38, gy, C.S3_BOT_SHAKE_SPEED)
            sign = -sign
            t += 0.07
        self.s.release()

    def pick_spatula(self):
        g = self.s.griddle
        yield from self.goto(*g.sp_rest)
        self.s.press()
        yield from self.wait(0.05)
        self.s.release()

    def flip(self, i):
        g = self.s.griddle
        x, y = g.slots[i]
        yield from self.goto(x, y)
        self.s.press()
        yield from self.wait(0.14)                      # the flick must start from rest, like a real wrist snap
        yield from self.goto(x, y + 110, C.S3_BOT_FLICK_SPEED)
        self.s.release()

    def collect(self, i):
        g = self.s.griddle
        x, y = g.slots[i]
        yield from self.goto(x, y)
        self.s.press()
        yield from self.wait(0.05)
        self.s.release()

    def pour(self):
        so = self.s.soda
        nx = so.nozzle_x()
        yield from self.goto(nx, so.base + 260)
        self.s.press()
        # slide right of the nozzle: that tilts the cup to the low-foam angle
        yield from self.goto(nx + C.S3_TILT_IDEAL * C.S3_TILT_RANGE_PX, so.base + 260, 1200)
        while so.pouring and so.flavor and so.total < 0.87 and not self.urgent():
            yield
        self.s.release()
