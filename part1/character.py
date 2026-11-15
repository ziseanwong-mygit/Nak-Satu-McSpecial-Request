"""
Sprite character used in every scene (Sean = protagonist, Jayvee = antagonist).
Frames come from assets/images/<name>_0..7.png (made by tools/make_sprites.py):
0-5 run cycle, 6 jump / cheer, 7 crouch. Frames face right; left-facing copies are pre-flipped.
"""

import math
import os

import arcade
from PIL import Image

IMAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "images")
FRAME_W, FRAME_H = 230, 340     # canvas size written by make_sprites.py
GROUND_PAD = 20                 # pixels below the feet on that canvas
BODY_H = 242                    # head-to-feet height of the figure on that canvas

ACCEL = 14.0                    # how quickly velocity eases to the wanted speed (1/s)

WALK_FRAMES = [0, 1, 2, 3, 4, 5]
IDLE_FRAME = 0
JUMP_FRAME = 6
CROUCH_FRAME = 7


def load_frames(name: str):
    """Returns (facing_right, facing_left) lists of 8 textures."""
    right, left = [], []
    for i in range(8):
        img = Image.open(os.path.join(IMAGE_DIR, f"{name}_{i}.png")).convert("RGBA")
        right.append(arcade.Texture(img))
        left.append(arcade.Texture(img.transpose(Image.FLIP_LEFT_RIGHT)))
    return right, left


class Character:
    def __init__(self, name: str, x: float, y: float, scale_fn, speed: float = 300.0):
        """x, y = feet position in world pixels. scale_fn(y) -> sprite scale at that depth."""
        self.name = name
        self.x = x
        self.y = y
        self.scale_fn = scale_fn
        self.speed = speed
        self.facing_right = True
        self.moving = False
        self.anim_time = 0.0
        self.idle_time = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.step_flag = False      # True for one update when a foot lands (footstep sound)
        self._last_cycle = 0
        self._right, self._left = load_frames(name)

    @property
    def scale(self) -> float:
        return self.scale_fn(self.y)

    def step(self, dir_x: float, dir_y: float, dt: float, bounds=None, speed_mul: float = 1.0):
        """Walk in a direction (unit-ish vector); depth speed is slower, and shrinks with distance.
        Velocity eases toward the target so starting/stopping is smooth instead of snapping."""
        self.step_flag = False
        length = math.hypot(dir_x, dir_y)
        if length > 0:
            s = self.scale
            want_x = dir_x / length * self.speed * s * speed_mul
            want_y = dir_y / length * self.speed * s * 0.55 * speed_mul
        else:
            want_x = want_y = 0.0
        k = 1.0 - math.exp(-ACCEL * dt)
        self.vx += (want_x - self.vx) * k
        self.vy += (want_y - self.vy) * k
        speed = math.hypot(self.vx, self.vy)
        if speed < 4.0 and length == 0:
            self.vx = self.vy = 0.0
            self.moving = False
            self.idle_time += dt
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        if bounds:
            left, right, bottom, top = bounds
            self.x = max(left, min(right, self.x))
            self.y = max(bottom, min(top, self.y))
        if abs(self.vx) > 8.0:
            self.facing_right = self.vx > 0
        self.moving = True
        # stride rate follows how fast the feet actually travel
        self.anim_time += dt * max(0.5, min(1.3, speed / (self.speed * max(self.scale, 0.01) * 0.9)))
        cycle = int(self.anim_time * 11) // 3        # a foot lands every 3 frames
        if cycle != self._last_cycle:
            self._last_cycle = cycle
            self.step_flag = True

    def face(self, x: float):
        self.facing_right = x >= self.x

    def draw(self, alpha: int = 255):
        frames = self._right if self.facing_right else self._left
        if self.moving:
            frame = WALK_FRAMES[int(self.anim_time * 11) % len(WALK_FRAMES)]
            bob = 0.0
        else:
            frame = IDLE_FRAME
            bob = math.sin(self.idle_time * 3.0) * 2.0
        s = self.scale
        # soft ground shadow
        arcade.draw_ellipse_filled(self.x, self.y, 110 * s, 26 * s, (0, 0, 0, int(70 * alpha / 255)))
        arcade.draw_texture_rect(
            frames[frame],
            arcade.rect.LBWH(self.x - FRAME_W * s / 2, self.y - GROUND_PAD * s + bob * s,
                             FRAME_W * s, FRAME_H * s),
            alpha=alpha,
        )
