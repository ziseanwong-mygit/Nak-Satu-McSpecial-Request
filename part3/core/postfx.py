"""PostFX: vignette + pulsing warm glow + subtle colour grade, drawn as screen overlays.

Pre-baked with numpy once (cheap per frame). Real GLSL bloom is a later upgrade
(docs/12 cut-list); this already gives the 'lit' look and a moving highlight.
"""
import math
import numpy as np
import arcade
from PIL import Image
from .. import config as C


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
        # glow: soft warm blob, drawn additively
        g = _radial(w, h, lambda r: np.clip(1 - r, 0, 1) ** 2)
        gl = np.full((h, w, 4), 255, dtype=np.uint8)
        # additive blending ignores alpha, so the falloff is baked into RGB (premultiplied)
        gl[..., :3] = (g[..., None] * np.array([255, 200, 120])).astype(np.uint8)
        self.glow = arcade.Texture(Image.fromarray(gl, "RGBA"), hash="p3_glow")
        self.t = 0.0
        self.enabled = True
        self.glow_pos = (C.W * 0.5, C.H * 0.78)   # scenes can move this to a lamp/fryer

    def update(self, dt): self.t += dt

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
        ctx.blend_func = ctx.BLEND_DEFAULT
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, C.GRADE_TINT)        # colour grade
        arcade.draw_texture_rect(self.vignette, full)
