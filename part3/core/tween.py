"""Tweening, easing, springs and squash/stretch.

Everything that moves in the game goes through here so no state change is instant
(Quality Bar 6). A Tween animates ONE numeric attribute of ANY object.
"""
import math

# ---------------- easing functions: t in 0..1 -> eased 0..1 (may overshoot) ----------------
def linear(t): return t
def in_quad(t): return t * t
def out_quad(t): return 1 - (1 - t) ** 2
def in_out_quad(t): return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2
def out_cubic(t): return 1 - (1 - t) ** 3
def in_cubic(t): return t ** 3
def in_out_cubic(t): return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2

def out_back(t, s=1.70158):
    """Overshoots then settles: the classic 'pop' for bubbles and cards."""
    t -= 1
    return t * t * ((s + 1) * t + s) + 1

def in_back(t, s=1.70158): return t * t * ((s + 1) * t - s)

def out_bounce(t):
    n, d = 7.5625, 2.75
    if t < 1 / d: return n * t * t
    if t < 2 / d: t -= 1.5 / d; return n * t * t + 0.75
    if t < 2.5 / d: t -= 2.25 / d; return n * t * t + 0.9375
    t -= 2.625 / d; return n * t * t + 0.984375

def out_elastic(t):
    """Springy wobble that rings out; great for squash-stretch landings."""
    if t in (0, 1): return t
    c4 = (2 * math.pi) / 3
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * c4) + 1

def in_elastic(t):
    if t in (0, 1): return t
    c4 = (2 * math.pi) / 3
    return -(2 ** (10 * t - 10)) * math.sin((t * 10 - 10.75) * c4)

EASINGS = {f.__name__: f for f in (
    linear, in_quad, out_quad, in_out_quad, out_cubic, in_cubic, in_out_cubic,
    out_back, in_back, out_bounce, out_elastic, in_elastic)}


def get_ease(e):
    return e if callable(e) else EASINGS[e]


def lerp(a, b, t): return a + (b - a) * t
def clamp(v, lo=0.0, hi=1.0): return max(lo, min(hi, v))
def smoothstep(t): t = clamp(t); return t * t * (3 - 2 * t)


# ---------------- tweens ----------------
class Tween:
    __slots__ = ("obj", "attr", "start", "end", "dur", "delay", "ease", "on_done", "t", "alive")

    def __init__(self, obj, attr, end, dur, ease, delay, on_done):
        self.obj, self.attr, self.end = obj, attr, end
        self.start = getattr(obj, attr)
        self.dur, self.delay, self.on_done = max(dur, 1e-6), delay, on_done
        self.ease = get_ease(ease)
        self.t = 0.0
        self.alive = True

    def update(self, dt):
        if self.delay > 0:                      # waiting; start value captured late
            self.delay -= dt
            if self.delay > 0:
                return
            dt, self.delay = -self.delay, 0
            self.start = getattr(self.obj, self.attr)
        self.t = min(1.0, self.t + dt / self.dur)
        setattr(self.obj, self.attr, lerp(self.start, self.end, self.ease(self.t)))
        if self.t >= 1.0:
            self.alive = False
            if self.on_done:
                self.on_done()


class TweenManager:
    """Owns all tweens + delayed calls of a scene. Call update(dt) every frame."""

    def __init__(self):
        self.tweens: list[Tween] = []
        self.calls: list[list] = []     # [time_left, fn]

    def to(self, obj, attr, end, dur, ease="out_cubic", delay=0.0, on_done=None) -> Tween:
        # a new tween on the same attribute replaces the old one (no fighting)
        for tw in self.tweens:
            if tw.obj is obj and tw.attr == attr:
                tw.alive = False
        tw = Tween(obj, attr, end, dur, ease, delay, on_done)
        self.tweens.append(tw)
        return tw

    def after(self, delay, fn):
        self.calls.append([delay, fn])

    def cancel(self, obj):
        for tw in self.tweens:
            if tw.obj is obj:
                tw.alive = False

    def clear(self):
        self.tweens.clear(); self.calls.clear()

    def update(self, dt):
        for tw in list(self.tweens):
            if tw.alive:
                tw.update(dt)
        self.tweens = [t for t in self.tweens if t.alive]
        due = []
        for c in self.calls:
            c[0] -= dt
            if c[0] <= 0:
                due.append(c)
        if due:
            self.calls = [c for c in self.calls if c not in due]
            for c in due:
                c[1]()


class Value:
    """A tweenable float, e.g. v = Value(0); tweens.to(v, 'v', 1, .4)."""
    def __init__(self, v=0.0): self.v = v


# ---------------- spring (for squash/stretch, wobble, juicy HUD pops) ----------------
class Spring:
    """Damped spring pulled toward `target`. kick() adds an impulse -> wobble that settles."""

    def __init__(self, value=0.0, target=0.0, stiffness=220.0, damping=14.0):
        self.value, self.target, self.vel = value, target, 0.0
        self.k, self.d = stiffness, damping

    def kick(self, impulse): self.vel += impulse

    def update(self, dt):
        # semi-implicit Euler, sub-stepped so big dt cannot explode
        steps = max(1, int(dt / 0.008))
        h = dt / steps
        for _ in range(steps):
            self.vel += (-self.k * (self.value - self.target) - self.d * self.vel) * h
            self.value += self.vel * h
        return self.value


def squash_stretch(amount: float):
    """amount > 0 stretches tall (jump/anticipation), < 0 squashes flat (landing).
    Area is preserved so the character looks like it has volume. Returns (scale_x, scale_y)."""
    amount = clamp(amount, -0.6, 0.9)
    sy = 1.0 + amount
    return 1.0 / sy, sy
