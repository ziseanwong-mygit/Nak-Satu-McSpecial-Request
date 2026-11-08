"""Particle system: smoke, steam, bubbles, sparks, dust, confetti (look = config.PARTICLES).

burst(kind, x, y, n)      one-shot puff
Emitter(kind, x, y, rate) continuous source (fryer steam, ambient dust...) - ambient
                          emitters are how scenes stay alive when nothing else happens.
"""
import math
import random
import arcade
from .. import config as C
from .draw import rotated_rect


class _P:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "spec", "rot", "vr", "wob")


class Emitter:
    def __init__(self, kind, x, y, rate, spread=(0, 0), **overrides):
        self.kind, self.x, self.y, self.rate = kind, x, y, rate     # rate = particles/second
        self.spread, self.overrides, self.on, self._acc = spread, overrides, True, 0.0


class ParticleSystem:
    def __init__(self):
        self.ps: list[_P] = []
        self.emitters: list[Emitter] = []

    # ---- spawning ----
    def emitter(self, kind, x, y, rate, **kw) -> Emitter:
        e = Emitter(kind, x, y, rate, **kw)
        self.emitters.append(e)
        return e

    def burst(self, kind, x, y, n=12, **overrides):
        for _ in range(n):
            self._spawn(kind, x, y, overrides)

    def _spawn(self, kind, x, y, ov):
        if len(self.ps) >= C.PARTICLE_CAP:
            return
        spec = {**C.PARTICLES[kind], **ov}
        p = _P()
        p.spec = spec
        p.x, p.y = x, y
        ang = math.radians(random.uniform(*spec["angle"]))
        spd = random.uniform(*spec["speed"])
        p.vx, p.vy = math.cos(ang) * spd, math.sin(ang) * spd
        p.max_life = p.life = random.uniform(*spec["life"])
        p.size = random.uniform(*spec["size"])
        p.color = random.choice(spec["colors"])
        p.rot, p.vr = random.uniform(0, 360), random.uniform(-540, 540)
        p.wob = random.uniform(0, 6.28)
        self.ps.append(p)

    # ---- per frame ----
    def update(self, dt):
        for e in self.emitters:
            if not e.on:
                continue
            e._acc += e.rate * dt
            while e._acc >= 1:
                e._acc -= 1
                self._spawn(e.kind, e.x + random.uniform(-e.spread[0], e.spread[0]),
                            e.y + random.uniform(-e.spread[1], e.spread[1]), e.overrides)
        alive = []
        for p in self.ps:
            p.life -= dt
            if p.life <= 0:
                continue
            s = p.spec
            # gravity > 0 pulls down (sparks, confetti); gravity < 0 is buoyancy (smoke, steam, bubbles)
            p.vy -= s["gravity"] * dt
            damp = max(0.0, 1.0 - s["drag"] * dt)
            p.vx *= damp
            p.vy *= damp
            if s["shape"] == "bubble":
                p.x += math.sin(p.wob + p.life * 6) * 20 * dt   # wobble sideways
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rot += p.vr * dt
            alive.append(p)
        self.ps = alive

    def clear(self):
        self.ps.clear(); self.emitters.clear()

    # ---- drawing ----
    def draw(self):
        for p in self.ps:
            s = p.spec
            k = p.life / p.max_life                   # 1 -> 0
            a = int(s["alpha"] * (k if s["shape"] != "bubble" else min(1, k * 2)))
            size = p.size * (1 + (s["grow"] - 1) * (1 - k))
            col = (*p.color, a)
            shape = s["shape"]
            if shape == "circle":
                arcade.draw_circle_filled(p.x, p.y, size, col, num_segments=12)
            elif shape == "bubble":
                arcade.draw_circle_outline(p.x, p.y, size, col, 2, num_segments=14)
                arcade.draw_circle_filled(p.x - size * .35, p.y + size * .35, size * .22, (255, 255, 255, a), num_segments=6)
            elif shape == "spark":
                arcade.draw_line(p.x, p.y, p.x - p.vx * 0.03, p.y - p.vy * 0.03, col, max(2, size))
            elif shape == "confetti":
                flip = abs(math.cos(math.radians(p.rot)))        # fake 3D flutter
                rotated_rect(p.x, p.y, size, size * 0.55 * (0.2 + flip), p.rot * 0.3, col)

    @property
    def count(self): return len(self.ps)
