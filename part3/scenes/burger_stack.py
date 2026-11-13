"""S6 burger stack physics (Pymunk).

Every ingredient is a Pymunk box (its physical "slab": a thin box for cheese, a thick one for a bun).
The picture is only drawn on top of the box, so tall pictures (the pickle pile) can be squashed
into a thin layer without changing the physics.

A dropped ingredient is "falling" until it has been slow for S6_SETTLE_S seconds. Then the scene
asks `judge()`: did it land ON the stack, and how far from the centre? Accepted layers join the
stack; missed ones are pulled out of the space a moment later.

`toppled()` watches the accepted layers: if one tips over or slides away, the tower collapsed.
"""
import math
import arcade
import pymunk
from .. import config as C
from ..core.tween import Spring, clamp
from .kitchen_stations import tex, rot


def item_tex(spec):
    """Layer picture; uses spec["fallback"] until the real art (e.g. bun_middle) has been delivered."""
    from ..core.assets import get_assets
    tid = spec["tex"]
    if spec.get("fallback") and not get_assets().has(tid):
        tid = spec["fallback"]
    return tex(tid)


class _Mat:
    """The burger mat as the 'layer below' the first ingredient: the target column on the table."""
    def __init__(self):
        self.body = pymunk.Body(body_type=pymunk.Body.STATIC)
        self.body.position = (C.S6_STACK_X, C.S6_SURFACE_Y)
        self.half_h = 0.0
        self.top = C.S6_SURFACE_Y
        self.sauce = []


class Layer:
    def __init__(self, kind, space, x, y, angle=0.0, vx=0.0):
        self.kind = kind
        self.spec = C.S6_ITEMS[kind]
        w, h = self.spec["box"]
        m = self.spec["mass"]
        self.body = pymunk.Body(m, pymunk.moment_for_box(m, (w, h)))
        self.body.position = (x, y)
        self.body.angle = math.radians(angle)
        self.body.velocity = (vx, 0)
        self.shape = pymunk.Poly.create_box(self.body, (w, h), radius=1.0)
        self.shape.friction = self.spec["friction"]
        self.shape.elasticity = 0.0
        space.add(self.body, self.shape)
        self.state = "falling"          # falling -> stacked | missed
        self.slow_t = 0.0               # how long it has been nearly still
        self.age = 0.0
        self.squash = Spring(0.0, 0.0, 320, 10)     # landing squash (visual)
        self.alpha = 255.0
        self.sauce = []                 # sauce line points in this layer's own frame (onions only)

    @property
    def half_h(self):
        return self.spec["box"][1] / 2

    @property
    def top(self):
        return self.body.position.y + self.half_h

    def size(self):
        """On-screen size of the picture (draw_h squashes piles into a layer)."""
        t = item_tex(self.spec)
        w = t.width * self.spec["scale"]
        h = self.spec["draw_h"] or t.height * self.spec["scale"]
        return w, h

    def draw(self, x=None, y=None, angle=None, extra_deg=0.0, pivot=None, pop=1.0):
        """Draw at the body (or at x, y for held items). extra_deg rotates about `pivot` (stack wobble)."""
        b = self.body
        x = b.position.x if x is None else x
        y = b.position.y if y is None else y
        ang = math.degrees(b.angle) if angle is None else angle
        if pivot is not None and extra_deg:
            x, y = rot(x - pivot[0], y - pivot[1], pivot[0], pivot[1], extra_deg)
            ang += extra_deg
        w, h = self.size()
        sq = self.squash.value * 0.06
        w, h = w * (1 + sq) * pop, h * (1 - sq) * pop
        # thin layers (draw_h set): picture bottom = box bottom, so the pile pokes UP like real toppings;
        # buns and patty: picture centred on the box
        dy = (-self.half_h + h / 2) if self.spec["draw_h"] else 0.0
        cx, cy = rot(0, dy, x, y, ang)
        arcade.draw_texture_rect(item_tex(self.spec), arcade.XYWH(cx, cy, w, h), angle=-ang, alpha=int(self.alpha))
        if self.sauce:
            pts = [rot(px, py, x, y, ang) for px, py in self.sauce]
            arcade.draw_line_strip(pts, (150, 80, 40), C.S6_SAUCE_WIDTH + 4)     # dark edge = cartoon outline
            arcade.draw_line_strip(pts, C.S6_SAUCE_COLOR, C.S6_SAUCE_WIDTH)


class Stack:
    def __init__(self):
        self.space = pymunk.Space()
        self.space.gravity = (0, -C.S6_GRAVITY)
        self.space.iterations = C.S6_ITERATIONS
        table = pymunk.Segment(self.space.static_body, (-400, C.S6_SURFACE_Y), (C.W + 400, C.S6_SURFACE_Y), 2)
        table.friction = 1.0
        self.space.add(table)
        self.mat = _Mat()               # nothing on the mat yet: the player drops the bottom bun too
        self.layers = []                # accepted layers, bottom to top
        self.loose = []                 # falling or missed layers

    # ---------------------------------------------------------------- per frame
    def step(self, dt):
        if dt <= 0:
            return
        for _ in range(C.S6_SUBSTEPS):
            self.space.step(dt / C.S6_SUBSTEPS)
        for l in self.layers + self.loose:
            l.squash.update(dt)
            l.age += dt
        for l in self.loose:
            speed = abs(l.body.velocity.x) + abs(l.body.velocity.y)
            l.slow_t = l.slow_t + dt if speed < C.S6_SETTLE_SPEED else 0.0
            if l.state == "missed":
                l.alpha = max(0.0, l.alpha - 400 * dt) if l.age > 0.6 else l.alpha
        for l in [l for l in self.loose if l.state == "missed" and l.alpha <= 0]:
            self.space.remove(l.body, l.shape)
            self.loose.remove(l)

    # ---------------------------------------------------------------- dropping and judging
    @property
    def top_layer(self):
        return self.layers[-1] if self.layers else self.mat

    def drop(self, kind, x, y, vx, angle):
        l = Layer(kind, self.space, x, y, angle, vx)
        self.loose.append(l)
        return l

    def settled(self, l):
        return l.slow_t >= C.S6_SETTLE_S or l.age > 3.0 or l.body.position.y < -200

    def judge(self, l):
        """-> ("perfect" | "good" | "miss", dx). On the stack = its bottom is near the old top."""
        prev = self.top_layer
        dx = l.body.position.x - prev.body.position.x
        bottom = l.body.position.y - l.half_h
        on_stack = bottom > prev.top - 18 and abs(math.degrees(l.body.angle)) < 30
        if on_stack and abs(dx) <= C.S6_ACCEPT_DX:
            self.loose.remove(l)
            l.state = "stacked"
            self.layers.append(l)
            return ("perfect" if abs(dx) <= C.S6_PERFECT_DX else "good"), dx
        l.state = "missed"
        l.age = 0.0
        l.shape.sensor = True           # it stops pushing the stack while it fades out
        return "miss", dx

    def danger(self):
        """0 = rock solid .. 1 = about to topple: the worst layer's tilt or sideways drift, as a
        fraction of the topple limits. Drives the creak sound and the red warning glow."""
        worst = 0.0
        for l in self.layers:
            worst = max(worst, abs(math.degrees(l.body.angle)) / C.S6_TOPPLE_DEG,
                        abs(l.body.position.x - C.S6_STACK_X) / C.S6_TOPPLE_DX)
        return min(1.0, worst)

    def toppled(self):
        for l in self.layers:
            if abs(math.degrees(l.body.angle)) > C.S6_TOPPLE_DEG or abs(l.body.position.x - C.S6_STACK_X) > C.S6_TOPPLE_DX:
                return True
        return False

    def shove(self, vx):
        """Jayvee knocks the table: every layer gets the same sideways kick (bigger at the top)."""
        for i, l in enumerate(self.layers, 1):
            l.body.velocity = (l.body.velocity.x + vx * (0.4 + 0.15 * i), l.body.velocity.y + 60)

    def collapse(self, push):
        """The tower falls: loosen everything and give it a push so the fall reads clearly."""
        for i, l in enumerate(self.layers, 1):
            l.shape.friction = 0.3
            l.body.velocity = (l.body.velocity.x + push * (0.5 + 0.2 * i), l.body.velocity.y + 120)
            l.body.angular_velocity += clamp(push / 200, -4, 4) * (0.5 + 0.2 * i)
