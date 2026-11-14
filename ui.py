"""
Shared UI kit: pre-rendered (PIL) rounded panels, buttons, gradients and a vignette, so every screen
has the same polished look. Textures are cached by their parameters; drawing is a single quad each.
"""

import math

import arcade
from PIL import Image, ImageDraw, ImageFilter

from constants import SCREEN_WIDTH, SCREEN_HEIGHT

FONT = ("Segoe UI Semibold", "Segoe UI", "Calibri", "Arial")
FONT_BOLD = ("Segoe UI Black", "Segoe UI Bold", "Segoe UI", "Arial")

RED = (218, 41, 28)
RED_HI = (255, 78, 58)
GOLD = (255, 199, 44)
GOLD_HI = (255, 226, 130)
NAVY = (14, 18, 32)
WHITE = (255, 255, 255)
MUTED = (200, 208, 222)

_cache = {}
SS = 2          # supersampling factor for smooth rounded corners


def _cached(key, build):
    if key not in _cache:
        _cache[key] = build()
    return _cache[key]


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def _vgradient(w, h, top, bottom):
    col = Image.new("RGBA", (1, h))
    for y in range(h):
        col.putpixel((0, y), _lerp(top, bottom, y / max(1, h - 1)))
    return col.resize((w, h))


def panel(w, h, radius=26, top=(255, 255, 255, 236), bottom=(246, 238, 232, 236), border=None,
          border_w=3, shadow=True, accent=None, pad=28):
    """Rounded card with soft drop shadow, vertical gradient, thin border and optional accent strip.
    Returns (texture, pad): draw it at (x - pad, y - pad) with size (w + 2*pad, h + 2*pad)."""
    key = ("panel", w, h, radius, top, bottom, border, border_w, shadow, accent, pad)

    def build():
        W, H = (w + 2 * pad) * SS, (h + 2 * pad) * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        box = (pad * SS, pad * SS, (pad + w) * SS, (pad + h) * SS)
        if shadow:
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((box[0], box[1] + 8 * SS, box[2], box[3] + 8 * SS),
                                                 radius * SS, fill=(0, 0, 0, 120))
            img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(11 * SS)))
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius * SS, fill=255)
        fill = _vgradient(W, H, top, bottom)
        body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        body.paste(fill, (0, 0), mask)
        if accent:
            strip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(strip).rectangle((box[0], box[1], box[0] + 12 * SS, box[3]), fill=accent)
            clip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            clip.paste(strip, (0, 0), mask)
            body.alpha_composite(clip)
        img.alpha_composite(body)
        if border:
            ImageDraw.Draw(img).rounded_rectangle(box, radius * SS, outline=border, width=border_w * SS)
        return arcade.Texture(img.resize((W // SS, H // SS), Image.LANCZOS))

    return _cached(key, build), pad


def draw_panel(x, y, w, h, **kw):
    tex, pad = panel(int(w), int(h), **kw)
    arcade.draw_texture_rect(tex, arcade.rect.LBWH(x - pad, y - pad, w + 2 * pad, h + 2 * pad))


def pill(w, h, top, bottom, border=None, glow=None, border_w=3):
    """Fully rounded button background; glow adds a coloured halo (used for the selected state)."""
    return panel(int(w), int(h), radius=int(h // 2), top=top, bottom=bottom, border=border,
                 border_w=border_w, shadow=True, pad=34 if glow else 28) if not glow else _glow_pill(
        int(w), int(h), top, bottom, border, glow, border_w)


def _glow_pill(w, h, top, bottom, border, glow, border_w):
    key = ("glow", w, h, top, bottom, border, glow, border_w)
    pad = 40

    def build():
        W, H = (w + 2 * pad) * SS, (h + 2 * pad) * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        box = (pad * SS, pad * SS, (pad + w) * SS, (pad + h) * SS)
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(halo).rounded_rectangle(box, (h // 2) * SS, fill=glow)
        img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(14 * SS)))
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, (h // 2) * SS, fill=255)
        body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        body.paste(_vgradient(W, H, top, bottom), (0, 0), mask)
        # glossy highlight on the upper half
        gloss = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(gloss).rounded_rectangle((box[0] + 6 * SS, box[1] + 4 * SS, box[2] - 6 * SS,
                                                 box[1] + (h // 2) * SS), (h // 2) * SS, fill=(255, 255, 255, 46))
        body.alpha_composite(gloss)
        img.alpha_composite(body)
        if border:
            ImageDraw.Draw(img).rounded_rectangle(box, (h // 2) * SS, outline=border, width=border_w * SS)
        return arcade.Texture(img.resize((W // SS, H // SS), Image.LANCZOS)), pad

    return _cached(key, build)


def draw_pill(cx, cy, w, h, top, bottom, border=None, glow=None, scale=1.0, border_w=3):
    tex, pad = pill(w, h, top, bottom, border, glow, border_w)
    W, H = (w + 2 * pad) * scale, (h + 2 * pad) * scale
    arcade.draw_texture_rect(tex, arcade.rect.XYWH(cx, cy, W, H))


def vignette():
    def build():
        w, h = 480, 270
        img = Image.new("RGBA", (w, h))
        px = img.load()
        for y in range(h):
            for x in range(w):
                dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
                d = min(1.0, math.sqrt(dx * dx * 0.8 + dy * dy * 1.1))
                px[x, y] = (6, 8, 18, int(190 * max(0.0, d - 0.35) ** 1.6 / 0.65 ** 1.6))
        return arcade.Texture(img)
    return _cached("vignette", build)


def draw_vignette():
    arcade.draw_texture_rect(vignette(), arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))


def gradient_bar(w, h, top, bottom):
    return _cached(("bar", w, h, top, bottom), lambda: arcade.Texture(_vgradient(w, h, top, bottom)))


def draw_gradient(x, y, w, h, top, bottom):
    """top / bottom are RGBA tuples; (x, y) is the lower-left corner."""
    if int(w) < 1 or h <= 0:
        return
    arcade.draw_texture_rect(gradient_bar(int(w), 64, top, bottom), arcade.rect.LBWH(x, y, w, h))


def key_cap(label: str, size=32):
    """Small keyboard-key badge, returned as (texture, width)."""
    def build():
        f_h = size * SS
        from PIL import ImageFont
        try:
            font = ImageFont.truetype("segoeuib.ttf", int(f_h * 0.52))
        except Exception:
            font = ImageFont.load_default()
        tw = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(label, font=font))
        W = max(f_h, tw + int(f_h * 0.7))
        img = Image.new("RGBA", (W, f_h + 6 * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 5 * SS, W - 1, f_h + 5 * SS), 9 * SS, fill=(18, 22, 34, 255))
        d.rounded_rectangle((0, 0, W - 1, f_h), 9 * SS, fill=(255, 255, 255, 240), outline=(170, 178, 196, 255),
                            width=2 * SS)
        d.text((W / 2, f_h / 2 + 1 * SS), label, font=font, fill=(30, 36, 52, 255), anchor="mm")
        return arcade.Texture(img.resize((W // SS, img.height // SS), Image.LANCZOS))
    tex = _cached(("key", label, size), build)
    return tex, tex.width


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3
