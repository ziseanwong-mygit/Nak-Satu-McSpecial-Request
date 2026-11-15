"""
Scene 4 shared helpers (dining + QTE, fight, results).

* Img      - a PNG from assets/images/s4 plus a "feet" anchor, so poses of different sizes stand on
             the same spot and can be mirrored for the left-facing character.
* Sfx      - loads the .wav files that exist and silently skips the ones that do not.
* Particles- tiny confetti / spark system.
* DialogueBar - the same text_bar.png layout the intro cutscene uses, with a typewriter effect.
"""

import math
import os
import random

import arcade
import numpy as np
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_DIR = os.path.join(BASE_DIR, "assets")
IMAGE_DIR = os.path.join(ASSET_DIR, "images")
S4_DIR = os.path.join(IMAGE_DIR, "s4")
SOUND_DIR = os.path.join(ASSET_DIR, "sounds")

INK = (34, 38, 56)


def make_camera() -> arcade.Camera2D:
    """Same camera setup as every other scene (1920x1080 game space, centred)."""
    return arcade.Camera2D(
        projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
        position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
    )


def ease_back(t: float) -> float:
    """0 -> 1 with a small overshoot (used for pop-in banners)."""
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


# --------------------------------------------------------------------------- images
_IMG = {}


def _col(c):
    """Tuples -> arcade Color (draw_texture_rect needs a Color object)."""
    return arcade.color.WHITE if not c else arcade.types.Color(*c[:3], c[3] if len(c) > 3 else 255)


class Img:
    """Transparent PNG with a feet anchor.  draw(x, y) puts the feet (lowest opaque point) at (x, y)."""

    def __init__(self, name: str):
        pil = Image.open(os.path.join(S4_DIR, name + ".png")).convert("RGBA")
        alpha = np.asarray(pil)[..., 3] > 40
        ys, xs = np.where(alpha)
        self.name = name
        self.w, self.h = pil.size
        self.body_h = int(ys.max() - ys.min() + 1)
        low = ys > ys.max() - max(2, int(0.08 * self.body_h))
        self.ax = float(xs[low].mean())                 # feet centre, px from the left edge
        self.ay = float(self.h - 1 - ys.max())          # px from the bottom edge up to the feet line
        # far-right point of the figure (a hand / thrown-item origin), relative to the feet, y up
        right = xs > xs.max() - 6
        self.reach_dx = float(xs.max() - self.ax)
        self.reach_dy = float((self.h - 1 - ys[right].mean()) - self.ay)
        self.tex = arcade.Texture(pil)
        self.tex_flip = arcade.Texture(pil.transpose(Image.FLIP_LEFT_RIGHT))

    def draw(self, x, y, scale=1.0, alpha=255, flip=False, angle=0.0, feet=None, tint=None):
        ax, ay = feet if feet else (self.ax, self.ay)
        if flip:
            ax = self.w - 1 - ax
        rect = arcade.rect.LBWH(x - ax * scale, y - ay * scale, self.w * scale, self.h * scale)
        arcade.draw_texture_rect(self.tex_flip if flip else self.tex, rect,
                                 color=_col(tint), angle=angle, alpha=int(alpha))

    def draw_center(self, cx, cy, scale=1.0, alpha=255, angle=0.0, flip=False, tint=None):
        arcade.draw_texture_rect(self.tex_flip if flip else self.tex,
                                 arcade.rect.XYWH(cx, cy, self.w * scale, self.h * scale),
                                 color=_col(tint), angle=angle, alpha=int(alpha))

    def hand(self, flip=False, scale=1.0):
        """Offset (dx, dy) of the far-right point from the feet; mirrored when flipped."""
        return (-self.reach_dx if flip else self.reach_dx) * scale, self.reach_dy * scale


def img(name: str) -> Img:
    if name not in _IMG:
        _IMG[name] = Img(name)
    return _IMG[name]


# --------------------------------------------------------------------------- sound
class Sfx:
    def __init__(self, *files):
        self.snd = {}
        for f in files:
            try:
                self.snd[os.path.splitext(f)[0]] = arcade.load_sound(os.path.join(SOUND_DIR, f))
            except Exception:
                pass

    def play(self, key: str, volume: float = 0.8):
        s = self.snd.get(key)
        if s is None:
            return None
        try:
            return arcade.play_sound(s, volume=volume)
        except Exception:
            return None

    def loop(self, key: str, volume: float = 0.4):
        s = self.snd.get(key)
        if s is None:
            return None
        try:
            return arcade.play_sound(s, volume=volume, loop=True)
        except Exception:
            return None

    @staticmethod
    def stop(player):
        if player is not None:
            try:
                arcade.stop_sound(player)
            except Exception:
                pass


# --------------------------------------------------------------------------- particles
class Particles:
    def __init__(self):
        self.items = []

    def burst(self, x, y, n, colors, speed=(150, 520), life=(0.35, 0.9), size=(5, 12), gravity=900.0,
              spread=(0, 360)):
        for _ in range(n):
            a = math.radians(random.uniform(*spread))
            v = random.uniform(*speed)
            self.items.append([x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(*life), 0.0,
                               random.uniform(*size), random.choice(colors), gravity])

    def confetti(self, n, colors):
        for _ in range(n):
            self.items.append([random.uniform(0, SCREEN_WIDTH), SCREEN_HEIGHT + random.uniform(0, 300),
                               random.uniform(-60, 60), random.uniform(-380, -180), random.uniform(3.5, 6.0), 0.0,
                               random.uniform(8, 16), random.choice(colors), 0.0])

    def update(self, dt):
        for p in self.items:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] -= p[8] * dt
            p[5] += dt
        self.items = [p for p in self.items if p[5] < p[4]]

    def draw(self):
        for x, y, _, _, life, age, size, col, _ in self.items:
            a = int(255 * max(0.0, 1 - age / life))
            arcade.draw_lbwh_rectangle_filled(x - size / 2, y - size / 2, size, size, (*col[:3], a))


# --------------------------------------------------------------------------- dialogue
try:
    from talk_blips import TalkBlips
except ImportError:
    TalkBlips = None


class DialogueBar:
    """The intro cutscene's text_bar.png layout: name plate on the left, typewriter body text, and character talk blips."""
    CHARS_PER_SEC = 55

    def __init__(self):
        self.bar = arcade.load_texture(os.path.join(IMAGE_DIR, "text_bar.png"))
        bar_w = 1240
        self.s = bar_w / self.bar.width
        self.rect = arcade.rect.LBWH((SCREEN_WIDTH - bar_w) / 2, 10, bar_w, self.bar.height * self.s)
        s, bl, bb = self.s, self.rect.left, self.rect.bottom
        self.name_txt = arcade.Text("", bl + 210 * s, bb + (self.bar.height - 50) * s, (120, 16, 10), font_size=26,
                                    font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.body_txt = arcade.Text("", bl + 70 * s, bb + (self.bar.height - 100) * s, INK, font_size=28,
                                    font_name=FONT, width=1060 * s, multiline=True, anchor_y="top")
        self.hint = arcade.Text("Space / Click", self.rect.right - 105 * s, bb + 62 * s, (150, 100, 70),
                                font_size=16, font_name=FONT_BOLD, anchor_x="right", anchor_y="center")
        self.line = ""
        self.shown = 0.0
        self.t = 0.0
        self.pause = 0.0
        self.talk = TalkBlips() if TalkBlips is not None else None

    def say(self, name: str, line: str):
        self.name_txt.text = name
        self.line = line
        self.shown = 0.0
        self.pause = 0.0
        self.body_txt.text = ""
        if self.talk:
            self.talk.start()

    @property
    def typing(self) -> bool:
        return self.shown < len(self.line)

    def finish(self):
        self.shown = len(self.line)
        self.body_txt.text = self.line
        self.pause = 0.0

    def update(self, dt):
        self.t += dt
        if self.pause > 0:
            self.pause = max(0.0, self.pause - dt)
            return
        if self.typing:
            self.shown = min(len(self.line), self.shown + dt * self.CHARS_PER_SEC)
            self.body_txt.text = self.line[:int(self.shown)]
            if self.talk:
                self.pause = self.talk.typed(self.name_txt.text, self.line, self.shown)

    def draw(self):
        arcade.draw_texture_rect(self.bar, self.rect)
        self.name_txt.draw()
        self.body_txt.draw()
        if not self.typing and int(self.t * 2) % 2 == 0:
            self.hint.draw()
