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
import sys

import arcade
import numpy as np
from PIL import Image
import pyglet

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


# --------------------------------------------------------------------------- window management
WINDOW_PRESETS = [(960, 540), (1280, 720), (1600, 900), (1920, 1080)]


def work_area():
    """Free desktop area (x, y, w, h) in pixels, top-left origin: screen minus Windows taskbar."""
    scr = pyglet.display.get_display().get_default_screen()
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):   # SPI_GETWORKAREA
                return r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            pass
    return scr.x, scr.y, scr.width, scr.height


def fit_size(fraction: float = 0.75) -> tuple:
    """Largest standard 16:9 preset that fits comfortably on the desktop, title bar included."""
    _, _, aw, ah = work_area()
    avail_h = ah - 60
    for pw, ph in reversed(WINDOW_PRESETS):
        if pw <= aw * fraction and ph <= avail_h * fraction:
            return pw, ph
    for pw, ph in reversed(WINDOW_PRESETS):
        if pw <= aw and ph <= avail_h:
            return pw, ph
    return 960, 540


def center_window(window):
    """Put the window in the middle of the free desktop area."""
    try:
        ax, ay, aw, ah = work_area()
        w, h = window.get_size()
        window.set_location(ax + max(0, (aw - w) // 2), ay + 40 + max(0, (ah - 60 - h) // 2))
    except Exception:
        pass


def fit_view_camera(window):
    """Keep the 16:9 game area centered with letterboxing when window size changes."""
    fit_fn = getattr(window, "_fit_camera", None)
    if callable(fit_fn):
        fit_fn()
    else:
        view = getattr(window, "current_view", None)
        cam = getattr(view, "camera", None)
        if cam is not None and hasattr(cam, "match_window"):
            cam.match_window(viewport=True, projection=False, scissor=True, aspect=SCREEN_WIDTH / SCREEN_HEIGHT)


def leave_fullscreen(window):
    """Exit fullscreen back to a centered windowed size (Esc / F11)."""
    window.set_fullscreen(False)
    try:
        window.set_size(*fit_size())
        center_window(window)
    except Exception:
        pass
    fit_view_camera(window)


def handle_window_key(window, symbol: int) -> bool:
    """Standard window controls matching Part 3 / docs:
    - F11: Full screen on / off
    - Esc: Leave fullscreen
    - F6: Window smaller preset (960x540, 1280x720, 1600x900, 1920x1080)
    - F7: Window bigger preset
    Returns True if handled.
    """
    if symbol == arcade.key.F11:
        if window.fullscreen:
            leave_fullscreen(window)
        else:
            window.set_fullscreen(True)
        fit_view_camera(window)
        return True
    elif symbol == arcade.key.ESCAPE and window.fullscreen:
        leave_fullscreen(window)
        return True
    elif symbol in (arcade.key.F6, arcade.key.F7):
        sizes = WINDOW_PRESETS
        w = window.get_size()[0]
        i = min(range(len(sizes)), key=lambda k: abs(sizes[k][0] - w))
        i = max(0, min(len(sizes) - 1, i + (1 if symbol == arcade.key.F7 else -1)))
        if window.fullscreen:
            window.set_fullscreen(False)
        window.set_size(*sizes[i])
        center_window(window)
        fit_view_camera(window)
        return True
    return False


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
    """Tuples -> arcade Color (draw_texture_rect needs a Color object). Strictly clamped to [0, 255]."""
    if not c:
        return arcade.color.WHITE
    r = int(max(0, min(255, c[0])))
    g = int(max(0, min(255, c[1])))
    b = int(max(0, min(255, c[2])))
    a = int(max(0, min(255, c[3]))) if len(c) > 3 else 255
    return arcade.types.Color(r, g, b, a)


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
                                 color=_col(tint), angle=angle, alpha=int(max(0, min(255, alpha))))

    def draw_center(self, cx, cy, scale=1.0, alpha=255, angle=0.0, flip=False, tint=None):
        arcade.draw_texture_rect(self.tex_flip if flip else self.tex,
                                 arcade.rect.XYWH(cx, cy, self.w * scale, self.h * scale),
                                 color=_col(tint), angle=angle, alpha=int(max(0, min(255, alpha))))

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
    """Enhanced particle system for Scene 4 with smooth visuals:
    - Velocity-stretched spark lines for high-speed clash, parry, lightning, and impact explosions.
    - Soft, wispy translucent steam for hot burgers, fries, and meals (expanding gently with sine fade).
    - Part 3 style cartoon bubbles (clean outline, top-left specular highlight, and sinusoidal wobble).
    - 3D tumbling paper flutter rotation for celebration confetti.
    - Aerodynamic air drag for natural kinetic deceleration.
    """

    def __init__(self):
        self.items = []

    def burst(self, x, y, n, colors, speed=(150, 520), life=(0.35, 0.9), size=(5, 12), gravity=900.0,
              spread=(0, 360), kind=None):
        # Auto-classify kind if not explicitly specified
        if kind is None:
            if gravity <= -80 and any(len(c) >= 3 and c[2] > 200 and c[0] < 220 for c in colors):
                kind = "bubble"
            elif gravity < 0 and any(len(c) >= 3 and c[0] > 230 and c[1] > 230 and c[2] > 220 for c in colors):
                kind = "steam"
            elif gravity < 0:
                kind = "aura"
            else:
                kind = "burst"

        for _ in range(n):
            a = math.radians(random.uniform(*spread))
            v = random.uniform(*speed)
            vx = math.cos(a) * v
            vy = math.sin(a) * v
            l = random.uniform(*life)
            sz = random.uniform(*size)
            col = random.choice(colors)
            rot = random.uniform(0, 360)
            vr = random.uniform(-360, 360)
            # [x, y, vx, vy, life, age, size, col, gravity, kind, rot, vr]
            self.items.append([x, y, vx, vy, l, 0.0, sz, col, gravity, kind, rot, vr])

    def confetti(self, n, colors):
        for _ in range(n):
            vx = random.uniform(-60, 60)
            vy = random.uniform(-380, -180)
            l = random.uniform(3.5, 6.0)
            sz = random.uniform(8, 16)
            col = random.choice(colors)
            rot = random.uniform(0, 360)
            vr = random.uniform(-500, 500)
            self.items.append([random.uniform(0, SCREEN_WIDTH), SCREEN_HEIGHT + random.uniform(0, 300),
                               vx, vy, l, 0.0, sz, col, 0.0, "confetti", rot, vr])

    def update(self, dt):
        for p in self.items:
            kind = p[9]
            # Air drag: fast particles smoothly decelerate
            drag = 0.8 if kind == "confetti" else (0.5 if abs(p[2]) + abs(p[3]) > 100 else 0.2)
            damp = max(0.0, 1.0 - drag * dt)
            p[2] *= damp
            p[3] *= damp

            # Motion
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] -= p[8] * dt
            p[5] += dt

            # Whimsical wobble / gentle mist drift / confetti flutter sway
            if kind == "bubble":
                p[0] += math.sin(p[10] + p[5] * 6.0) * 18.0 * dt
            elif kind == "steam":
                p[0] += math.sin(p[10] + p[5] * 2.2) * 7.0 * dt
            elif kind == "confetti":
                p[0] += math.sin(p[5] * 2.4 + p[0] * 0.008) * 32.0 * dt

            if len(p) > 11:
                p[10] += p[11] * dt
        self.items = [p for p in self.items if p[5] < p[4]]

    def draw(self):
        for p in self.items:
            x, y, vx, vy, life, age, size, col, grav = p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8]
            if life <= 0:
                continue
            k = max(0.0, min(1.0, age / life))
            kind = p[9] if len(p) > 9 else "burst"

            if kind == "confetti":
                # Smooth 3D flutter rotation
                rot = p[10] if len(p) > 10 else 0.0
                flip = abs(math.cos(math.radians(rot)))
                w = size
                h = size * 0.55 * (0.2 + 0.8 * flip)
                a = int(max(0, min(255, 255 * (1.0 - k) * 1.5)))
                c = (*col[:3], a)
                # Rotated rectangle polygon
                rad = math.radians(rot * 0.5)
                ca, sa = math.cos(rad), math.sin(rad)
                hw, hh = w / 2, h / 2
                pts = [
                    (x - hw * ca - (-hh) * sa, y - hw * sa + (-hh) * ca),
                    (x + hw * ca - (-hh) * sa, y + hw * sa + (-hh) * ca),
                    (x + hw * ca - hh * sa,     y + hw * sa + hh * ca),
                    (x - hw * ca - hh * sa,     y - hw * sa + hh * ca),
                ]
                arcade.draw_polygon_filled(pts, c)

            elif kind == "bubble":
                # Part 3 signature cartoon bubble: outlined circle + cute white specular glint
                fade = max(0.0, min(1.0, math.sin(k * math.pi)))
                a = int(max(0, min(255, 210 * fade)))
                cur_size = size
                arcade.draw_circle_outline(x, y, cur_size, (*col[:3], a), 2, num_segments=14)
                arcade.draw_circle_filled(x - cur_size * 0.35, y + cur_size * 0.35, max(1.0, cur_size * 0.22),
                                          (255, 255, 255, a), num_segments=6)

            elif kind == "steam":
                # Soft wispy steam (never dark/harsh smoke): gentle expansion, soft translucent alpha
                fade = max(0.0, min(1.0, math.sin(k * math.pi)))
                a = int(max(0, min(255, 85 * fade)))  # Part 3 uses alpha=90
                cur_size = size * (1.0 + 1.2 * k)
                arcade.draw_circle_filled(x, y, cur_size, (*col[:3], a), num_segments=14)

            elif grav < 0:
                # Upward floating auras / embers
                fade = max(0.0, min(1.0, math.sin(k * math.pi)))
                base_a = col[3] if len(col) > 3 else 180
                a = int(max(0, min(255, base_a * fade)))
                cur_size = size * (1.0 + 0.5 * k)
                arcade.draw_circle_filled(x, y, cur_size, (*col[:3], a))

            else:
                spd = math.hypot(vx, vy)
                if spd > 120:
                    # High-speed sparks (lightning clash, parry, bash, impact explosions):
                    # Directional velocity streak with glowing core
                    a = int(max(0, min(255, 255 * (1.0 - k ** 1.5))))
                    tail_t = min(0.045, 18.0 / spd)
                    x_tail = x - vx * tail_t
                    y_tail = y - vy * tail_t
                    line_w = max(2.0, size * (1.0 - k * 0.7) * 0.45)
                    arcade.draw_line(x, y, x_tail, y_tail, (*col[:3], a), line_w)
                    # Bright spark head
                    arcade.draw_circle_filled(x, y, line_w * 0.8, (*col[:3], a))
                else:
                    # Debris, crumbs, slow sparks:
                    # Smooth circle that shrinks as it decays
                    a = int(max(0, min(255, 255 * (1.0 - k))))
                    cur_size = max(1.0, size * (1.0 - k * 0.6) * 0.5)
                    arcade.draw_circle_filled(x, y, cur_size, (*col[:3], a))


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
