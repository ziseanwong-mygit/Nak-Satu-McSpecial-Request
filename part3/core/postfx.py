"""PostFX: vignette + pulsing warm glow + subtle colour grade, drawn as screen overlays.

Pre-baked with numpy once (cheap per frame). No GLSL shaders: every effect is a full-screen
texture or rectangle, so it runs the same on any laptop.

Wow pass 2 adds:
  set_mood(name)   a look per scene: grade tint, vignette strength, glow position, extra light pools
  pulse(colour)    a coloured flash around the screen edge that fades (red = danger, gold = success)
  cinema(on)       black bars slide in at the top and bottom for dramatic lines
"""
import math
import numpy as np
import arcade
from PIL import Image
from .. import config as C
from .tween import TweenManager, Value


def _radial(w, h, fn):
    ys, xs = np.mgrid[0:h, 0:w]
    nx = (xs - w / 2) / (w / 2)
    ny = (ys - h / 2) / (h / 2)
    return fn(np.sqrt(nx * nx + ny * ny))


class PostFX:
    def __init__(self):
        w, h = 960, 540   # half-res gradients (smooth, no banding), baked once
        # vignette: transparent centre, dark corners (smooth quadratic ramp)
        a = _radial(w, h, lambda r: np.clip((r - 0.45) / 0.95, 0, 1) ** 2)
        v = np.zeros((h, w, 4), dtype=np.uint8)
        v[..., 3] = (a * 255 * C.VIGNETTE_STRENGTH).astype(np.uint8)
        v[..., :3] = (18, 10, 24)
        self.vignette = arcade.Texture(Image.fromarray(v, "RGBA"), hash="p3_vignette")
        # edge: the same shape in white, tinted at draw time -> coloured pulses
        e = np.full((h, w, 4), 255, dtype=np.uint8)
        e[..., 3] = (np.clip(a * 1.6, 0, 1) * 255).astype(np.uint8)
        self.edge = arcade.Texture(Image.fromarray(e, "RGBA"), hash="p3_edge")
        # glow: soft warm blob, drawn additively
        g = _radial(w, h, lambda r: np.clip(1 - r, 0, 1) ** 2)
        gl = np.full((h, w, 4), 255, dtype=np.uint8)
        # additive blending ignores alpha, so the falloff is baked into RGB (premultiplied)
        gl[..., :3] = (g[..., None] * np.array([255, 200, 120])).astype(np.uint8)
        self.glow = arcade.Texture(Image.fromarray(gl, "RGBA"), hash="p3_glow")
        self.t = 0.0
        self.enabled = True
        self.glow_pos = (C.W * 0.5, C.H * 0.78)   # scenes can move this to a lamp/fryer
        # ---- Wow pass 2 state ----
        self.tw = TweenManager()
        self.grade = C.GRADE_TINT
        self.vig = 1.0                             # vignette strength multiplier (0..1)
        self.lights = ()                           # extra light pools of the current mood
        self.pulse_color = (255, 255, 255)
        self.pulse_v = Value(0.0)                  # 1 -> 0
        self.bars = Value(0.0)                     # 0 = no cinema bars, 1 = fully in

    # ---- commands ----
    def set_mood(self, name):
        """Look of a scene (config W2_MOODS). None = neutral defaults, glow position untouched."""
        m = C.W2_MOODS.get(name)
        self.pulse_v.v = 0.0
        self.bars.v = 0.0
        if not m:
            self.grade, self.vig, self.lights = C.GRADE_TINT, 1.0, ()
            return
        self.grade, self.vig = m["grade"], m["vignette"]
        self.glow_pos = m["glow_pos"]
        self.lights = tuple(m.get("lights", ()))[:C.W2_MAX_LIGHTS]

    def pulse(self, color=(255, 60, 50), strength=0.6, seconds=0.5):
        """One coloured flash around the screen edge, fading out."""
        self.pulse_color = color
        self.pulse_v.v = strength
        self.tw.to(self.pulse_v, "v", 0.0, seconds, "out_quad")

    def cinema(self, on):
        self.tw.to(self.bars, "v", 1.0 if on else 0.0, C.W2_BARS_S, "in_out_cubic")

    def update(self, dt):
        self.t += dt
        self.tw.update(dt)

    def draw(self):
        if not self.enabled:
            return
        full = arcade.LBWH(0, 0, C.W, C.H)
        ctx = arcade.get_window().ctx
        pulse = 0.75 + 0.25 * math.sin(self.t * C.GLOW_PULSE_SPEED * math.tau)
        ctx.blend_func = ctx.BLEND_ADDITIVE         # glow adds light instead of covering
        gx, gy = self.glow_pos
        k = int(255 * C.GLOW_STRENGTH * pulse)       # tint multiplies the baked RGB = intensity
        arcade.draw_texture_rect(self.glow, arcade.XYWH(gx, gy, C.W * 1.1, C.H * 1.0), color=arcade.types.Color(k, k, k, 255))
        for i, (lx, ly, lw, lh, strength) in enumerate(self.lights):      # light pools breathe out of step
            k = int(255 * strength * (0.8 + 0.2 * math.sin(self.t * 1.3 + i * 2.1)))
            arcade.draw_texture_rect(self.glow, arcade.XYWH(lx, ly, lw, lh), color=arcade.types.Color(k, k, k, 255))
        ctx.blend_func = ctx.BLEND_DEFAULT
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, self.grade)          # colour grade
        arcade.draw_texture_rect(self.vignette, full, alpha=int(255 * min(1.0, self.vig)))
        if self.pulse_v.v > 0.01:
            arcade.draw_texture_rect(self.edge, full, color=arcade.types.Color(*self.pulse_color, int(255 * min(1.0, self.pulse_v.v))))
        if self.bars.v > 0.005:
            bh = C.W2_BARS_H * self.bars.v
            arcade.draw_lbwh_rectangle_filled(0, C.H - bh, C.W, bh + 2, (8, 6, 12))
            arcade.draw_lbwh_rectangle_filled(0, -2, C.W, bh + 2, (8, 6, 12))
