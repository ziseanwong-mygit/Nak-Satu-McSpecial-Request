"""Rig: a character built from a body sprite (pose swap) + two swinging legs.

The art itself comes from assets/gen by id (e.g. "sean_idle", "sean_talk", "sean_panic").
No art yet -> labelled placeholder box. We never edit or invent character art (rule 5);
the rig only moves/scales/rotates the approved images.

Acting tools (Quality Bar 2):
  set_pose("talk")       swap the body image          (poses: idle / talk / emotion ...)
  talking = True         mouth flaps by alternating the 'talk' and 'idle' poses
  walk(speed)            legs swing, body bobs
  squash(amount)         spring-driven squash & stretch (tall = +, flat = -)
  breathe + blink        always on, so a character is never frozen
"""
import math
import random
import arcade
from .. import config as C
from .assets import get_assets
from .draw import rotated_rect
from .tween import Spring, squash_stretch


class Rig:
    def __init__(self, name, x, y, height=520, poses=("idle",), flip=False, color=None, leg_len=0.22):
        self.name, self.x, self.y, self.height = name, x, y, height
        self.flip = flip and name not in C.NO_FLIP   # Sean's polo is asymmetric: never mirrored
        self.color = color or (200, 200, 200)
        self.poses = list(poses)
        self.pose = poses[0]
        self.leg_len = leg_len              # fraction of height drawn as legs
        self.talking = False
        self.walk_speed = 0.0               # 0 = standing
        self.squash_spring = Spring(0.0, 0.0, stiffness=260, damping=11)
        self.rot = 0.0
        self.alpha = 255
        self._t = random.random() * 10
        self._blink = random.uniform(*C.RIG_BLINK_EVERY)
        self._blink_t = 0.0
        self._gait = 0.0
        self._mouth = 0.0

    # ---- acting commands ----
    def set_pose(self, pose): self.pose = pose
    def squash(self, amount): self.squash_spring.kick(amount * 14)   # impulse -> wobble that settles
    def jump_squash(self): self.squash(+0.5)
    def land_squash(self): self.squash(-0.6)

    # ---- per frame ----
    def update(self, dt):
        self._t += dt
        self.squash_spring.update(dt)
        self._blink -= dt
        if self._blink <= 0:
            self._blink_t = 0.12
            self._blink = random.uniform(*C.RIG_BLINK_EVERY)
        self._blink_t = max(0.0, self._blink_t - dt)
        if self.walk_speed > 0:
            self._gait += dt * C.RIG_STEP_RATE * self.walk_speed * math.tau
        else:                                   # ease legs back to standing
            self._gait *= max(0.0, 1 - 8 * dt)
        self._mouth += dt * 11 if self.talking else 0

    @property
    def mouth_open(self): return self.talking and math.sin(self._mouth) > 0

    @property
    def blinking(self): return self._blink_t > 0

    # ---- draw ----
    def draw(self):
        tex_h = self.height
        sq = self.squash_spring.value
        sx, sy = squash_stretch(sq)
        breathe = 1 + math.sin(self._t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        bob = abs(math.sin(self._gait * 0.5)) * 14 if self.walk_speed > 0 else 0
        leg_h = tex_h * self.leg_len
        body_h = (tex_h - leg_h) * sy * breathe
        body_w = tex_h * 0.55 * sx * (1 / breathe)
        base_y = self.y + leg_h + bob

        # legs: two rotated capsules hanging from the hips, swinging in opposition
        swing = math.sin(self._gait) * C.RIG_LEG_SWING_DEG
        for i, ang in enumerate((swing, -swing)):
            a = math.radians(ang)
            hip_x = self.x + (-1 if i == 0 else 1) * body_w * 0.16
            foot_x = hip_x + math.sin(a) * leg_h * 0.5
            foot_y = base_y - math.cos(a) * leg_h * 0.5
            rotated_rect(foot_x, foot_y, body_w * 0.16, leg_h, -ang, (60, 50, 70, self.alpha))
            arcade.draw_ellipse_filled(foot_x + math.sin(a) * leg_h * 0.5, base_y - math.cos(a) * leg_h, body_w * 0.26, body_w * 0.1, (30, 24, 36, self.alpha))

        pose = self.pose
        if self.talking and self.mouth_open and "talk" in self.poses:
            pose = "talk"
        tex = get_assets().texture(f"{self.name}_{pose}", size=(int(body_w), int(body_h)), color=self.color)
        w = tex.width / tex.height * body_h if tex.height else body_w
        arcade.draw_texture_rect(tex, arcade.XYWH(self.x, base_y + body_h / 2, -w if self.flip else w, body_h),
                                 angle=self.rot + math.sin(self._t * 1.3) * 0.8, alpha=self.alpha)
        if self.blinking:   # placeholder blink bar (real art swaps in a closed-eye pose by id)
            arcade.draw_lbwh_rectangle_filled(self.x - 30, base_y + body_h * 0.78, 60, 5, (20, 16, 24, 200))
