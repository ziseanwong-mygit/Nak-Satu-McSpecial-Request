"""
Scene 4 Fight Scene Ultimate Finisher & Chair Slam Mechanics.

Handles:
  - "McD-Chair Slam" finisher sequence & cinematic camera zoom
  - Flying chair projectile trajectory & motion blur afterimages
  - Hoisted & dropped chair drawing
  - Impact collision, screen flash, and particle detonation
  - Jayvee knockout launch physics (rotational arc off screen)
  - Speed lines during finisher activation
"""

import math
import random

import arcade

from ..common import img, lerp
from .config import (
    W, H, SEAN_X, JAY_X, GROUND_Y, FIGHT_SCALE, JAY_HIT_X, CHAIR_FLIGHT, ULT
)


class UltimateController:
    def __init__(self):
        self.chair = img("chair_tipped")
        self.ult_chair = None          # None or {"x0": float, "y0": float, "t": float}
        self.ult_fired = False
        self.jay_fly = None            # None or [x, y, angle, start_t]
        self.ko_t = None

    def reset(self):
        self.ult_chair = None
        self.ult_fired = False
        self.jay_fly = None
        self.ko_t = None

    def start(self, view):
        self.reset()
        view.lift_qte = None
        view.jay_heavy_hits = 0
        view.jay_exhaust = 0.0
        view.state = ULT
        view.state_t = 0.0
        for it in view.projectiles.items:
            view.fx.burst(it["x"], it["y"], 6, [(255, 255, 255)], speed=(80, 260))
        view.projectiles.clear()
        view.sfx.play("s4_meter_full", 0.9)

    def update(self, dt: float, view):
        t = view.state_t
        hx, hy = view.s_fight[5].hand(scale=FIGHT_SCALE)

        if t < 0.45:
            # Zoom into Sean hoisting the chair
            p = min(1.0, t / 0.20)
            view.camera.zoom = lerp(1.0, 1.35, p)
            view.cam_base = (lerp(W / 2, SEAN_X + 110, p), lerp(H / 2, GROUND_Y + 280, p))
        else:
            # Pull camera back smoothly as Sean hurls the chair
            q = min(1.0, (t - 0.45) / 0.25)
            view.camera.zoom = lerp(1.35, 1.0, q)
            view.cam_base = (lerp(SEAN_X + 110, W / 2, q), lerp(GROUND_Y + 280, H / 2, q))

        if view.shake <= 0:
            view.camera.position = view.cam_base

        if t >= 0.45 and not self.ult_fired:
            self.ult_fired = True
            self.ult_chair = {"x0": SEAN_X + hx, "y0": GROUND_Y + hy, "t": 0.0}
            view.sfx.play("s4_throw", 0.95)
            view.fx.burst(SEAN_X + hx, GROUND_Y + hy, 16, [(255, 255, 255), (255, 214, 80)], speed=(100, 360))

        if self.ult_chair is not None and self.jay_fly is None:
            c = self.ult_chair
            c["t"] += dt
            if c["t"] >= CHAIR_FLIGHT:
                self.impact(view)

        if self.jay_fly is not None:
            f = self.jay_fly
            f[0] += 980 * dt
            f[1] += (520 - 900 * (view.state_t - f[3])) * dt
            f[2] += 540 * dt

        if t >= 3.0 and view.leaving is None:
            if view.round == 1:
                view._win_round_1()
            else:
                view.leaving = "win"

    def impact(self, view):
        view.jay_hp = 0.0
        self.jay_fly = [JAY_X, GROUND_Y, 0.0, view.state_t]
        self.ult_chair = None
        view.flash = 1.0
        view.shake, view.shake_amp = 0.65, 28
        view.fx.burst(JAY_HIT_X, GROUND_Y + 260, 56,
                      [(255, 255, 255), (255, 214, 80), (210, 160, 90), (140, 90, 40), (255, 120, 40)],
                      speed=(260, 980), size=(6, 18), gravity=350)
        view.sfx.play("chair_smash_sound", 1.0)
        view.sfx.play("s4_ko", 0.8)
        self.ko_t = view.state_t

    def draw_chair(self, view):
        # 1. Flying chair during ULT
        c = self.ult_chair
        if c:
            p = min(1.0, c["t"] / CHAIR_FLIGHT)
            for g in range(4):
                q = max(0.0, p - g * 0.06)
                x = lerp(c["x0"], JAY_HIT_X, q)
                y = lerp(c["y0"], GROUND_Y + 250, q) + math.sin(q * math.pi) * 60
                self.chair.draw_center(x, y, 0.62, int(255 * (1 - g * 0.27)), -q * 720 - g * 8)
            return

        # 2. Hoisted overhead behind head during ULT windup (t < 0.45)
        if view.state == ULT and view.state_t < 0.45:
            self.chair.draw_center(SEAN_X + 45, GROUND_Y + 390, 0.62, 255, -35)
            return

        # 3. During Lifting QTE
        if view.lift_qte is not None:
            prog = view.lift_qte["prog"]
            if prog < 0.35:
                self.chair.draw_center(SEAN_X + 95, GROUND_Y + 85, 0.60, 255, -75)
            else:
                lift_f = (prog - 0.35) / 0.65
                cy = lerp(GROUND_Y + 85, GROUND_Y + 280, lift_f)
                cx = SEAN_X + 85 + random.uniform(-2, 2)
                ang = lerp(-75, 15, lift_f)
                self.chair.draw_center(cx, cy, 0.60, 255, ang)
            return

        # 4. Dropped on floor if Sean failed QTE
        if view.sean_exhaust > 0:
            self.chair.draw_center(SEAN_X + 105, GROUND_Y + 80, 0.60, 255, -80)
            return

    def draw_speed_lines(self, view):
        t = view.state_t
        if t > 2.0:
            return
        a = int(190 * min(1.0, t / 0.3) * (1 - max(0.0, (t - 1.5) / 0.5)))
        cx, cy = (W / 2, H / 2)
        for _ in range(44):
            ang = random.uniform(0, math.tau)
            r0 = random.uniform(420, 760)
            r1 = r0 + random.uniform(300, 700)
            arcade.draw_line(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * 0.7,
                             cx + math.cos(ang) * r1, cy + math.sin(ang) * r1 * 0.7, (255, 255, 255, a),
                             random.uniform(2, 6))
