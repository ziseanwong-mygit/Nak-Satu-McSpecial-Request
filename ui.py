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


# --------------------------------------------------------------------------- procedural 16-bit retro arcade pixel font
PIXEL_FONT = {
    '0': (" 111 ", "1   1", "1  11", "1 1 1", "11  1", "1   1", " 111 "),
    '1': ("  1  ", " 11  ", "  1  ", "  1  ", "  1  ", "  1  ", " 111 "),
    '2': (" 111 ", "1   1", "    1", "  11 ", " 1   ", "1    ", "11111"),
    '3': ("1111 ", "    1", "   1 ", " 111 ", "    1", "1   1", " 111 "),
    '4': ("   1 ", "  11 ", " 1 1 ", "1  1 ", "11111", "   1 ", "   1 "),
    '5': ("11111", "1    ", "1111 ", "    1", "    1", "1   1", " 111 "),
    '6': ("  11 ", " 1   ", "1    ", "1111 ", "1   1", "1   1", " 111 "),
    '7': ("11111", "    1", "   1 ", "  1  ", " 1   ", " 1   ", " 1   "),
    '8': (" 111 ", "1   1", "1   1", " 111 ", "1   1", "1   1", " 111 "),
    '9': (" 111 ", "1   1", "1   1", " 1111", "    1", "   1 ", " 11  "),
    'A': (" 111 ", "1   1", "1   1", "11111", "1   1", "1   1", "1   1"),
    'B': ("1111 ", "1   1", "1   1", "1111 ", "1   1", "1   1", "1111 "),
    'C': (" 1111", "1    ", "1    ", "1    ", "1    ", "1    ", " 1111"),
    'D': ("1111 ", "1   1", "1   1", "1   1", "1   1", "1   1", "1111 "),
    'E': ("11111", "1    ", "1    ", "1111 ", "1    ", "1    ", "11111"),
    'F': ("11111", "1    ", "1    ", "1111 ", "1    ", "1    ", "1    "),
    'G': (" 1111", "1    ", "1    ", "1 111", "1   1", "1   1", " 1111"),
    'H': ("1   1", "1   1", "1   1", "11111", "1   1", "1   1", "1   1"),
    'I': ("11111", "  1  ", "  1  ", "  1  ", "  1  ", "  1  ", "11111"),
    'J': ("    1", "    1", "    1", "    1", "1   1", "1   1", " 111 "),
    'K': ("1   1", "1  1 ", "1 1  ", "11   ", "1 1  ", "1  1 ", "1   1"),
    'L': ("1    ", "1    ", "1    ", "1    ", "1    ", "1    ", "11111"),
    'M': ("1   1", "11 11", "1 1 1", "1   1", "1   1", "1   1", "1   1"),
    'N': ("1   1", "11  1", "1 1 1", "1  11", "1   1", "1   1", "1   1"),
    'O': (" 111 ", "1   1", "1   1", "1   1", "1   1", "1   1", " 111 "),
    'P': ("1111 ", "1   1", "1   1", "1111 ", "1    ", "1    ", "1    "),
    'Q': (" 111 ", "1   1", "1   1", "1   1", "1 1 1", "1  1 ", " 11 1"),
    'R': ("1111 ", "1   1", "1   1", "1111 ", "1  1 ", "1   1", "1   1"),
    'S': (" 1111", "1    ", "1    ", " 111 ", "    1", "    1", "1111 "),
    'T': ("11111", "  1  ", "  1  ", "  1  ", "  1  ", "  1  ", "  1  "),
    'U': ("1   1", "1   1", "1   1", "1   1", "1   1", "1   1", " 111 "),
    'V': ("1   1", "1   1", "1   1", "1   1", " 1 1 ", " 1 1 ", "  1  "),
    'W': ("1   1", "1   1", "1   1", "1 1 1", "1 1 1", "11 11", "1   1"),
    'X': ("1   1", "1   1", " 1 1 ", "  1  ", " 1 1 ", "1   1", "1   1"),
    'Y': ("1   1", "1   1", " 1 1 ", "  1  ", "  1  ", "  1  ", "  1  "),
    'Z': ("11111", "    1", "   1 ", "  1  ", " 1   ", "1    ", "11111"),
    '!': ("  1  ", "  1  ", "  1  ", "  1  ", "  1  ", "     ", "  1  "),
    '.': ("     ", "     ", "     ", "     ", "     ", " 11  ", " 11  "),
    ':': ("     ", " 11  ", " 11  ", "     ", " 11  ", " 11  ", "     "),
    '-': ("     ", "     ", "     ", "11111", "     ", "     ", "     "),
    '+': ("     ", "  1  ", "  1  ", "11111", "  1  ", "  1  ", "     "),
    'x': ("     ", "     ", "1   1", " 1 1 ", "  1  ", " 1 1 ", "1   1"),
    '/': ("    1", "   1 ", "   1 ", "  1  ", " 1   ", " 1   ", "1    "),
    '(': ("  11 ", " 1   ", "1    ", "1    ", "1    ", " 1   ", "  11 "),
    ')': (" 11  ", "   1 ", "    1", "    1", "    1", "   1 ", " 11  "),
    '[': (" 111 ", " 1   ", " 1   ", " 1   ", " 1   ", " 1   ", " 111 "),
    ']': (" 111 ", "   1 ", "   1 ", "   1 ", "   1 ", "   1 ", " 111 "),
    '<': ("   1 ", "  1  ", " 1   ", "1    ", " 1   ", "  1  ", "   1 "),
    '>': (" 1   ", "  1  ", "   1 ", "    1", "   1 ", "  1  ", " 1   "),
    ' ': ("     ", "     ", "     ", "     ", "     ", "     ", "     ")
}

PIXEL_PALETTES = {
    'gold': ((255, 255, 200), (255, 214, 60), (220, 140, 20), (32, 18, 6, 255)),
    'cyan': ((220, 255, 255), (120, 230, 255), (40, 140, 220), (6, 24, 48, 255)),
    'fire': ((255, 240, 120), (255, 110, 40), (200, 40, 20), (48, 12, 10, 255)),
    'red':  ((255, 170, 170), (255, 70, 60), (180, 20, 20), (40, 10, 10, 255)),
    'white':((255, 255, 255), (235, 235, 245), (180, 185, 205), (14, 16, 26, 255)),
    'green':((210, 255, 210), (100, 240, 120), (30, 160, 60), (8, 36, 16, 255)),
}


def pixel_text(text: str, pal_name: str = 'gold', scale: int = 3) -> arcade.Texture:
    key = ("pixel_txt", text.upper(), pal_name, scale)

    def build():
        text_up = text.upper()
        pal = PIXEL_PALETTES.get(pal_name, PIXEL_PALETTES['gold'])
        c_top, c_mid, c_bot, c_shad = pal

        char_w = 6
        w = max(1, len(text_up) * char_w + 3)
        h = 11
        raw = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        px = raw.load()

        # 1. 3D drop shadow & border
        for i, ch in enumerate(text_up):
            pat = PIXEL_FONT.get(ch, PIXEL_FONT[' '])
            ox = 1 + i * char_w
            for r in range(7):
                row_str = pat[r]
                for c in range(5):
                    if row_str[c] == '1':
                        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1)):
                            nx, ny = ox + c + sx, 2 + r + sy
                            if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] == 0:
                                px[nx, ny] = c_shad

        # 2. Main glyph body with 3-tier vertical gradient
        for i, ch in enumerate(text_up):
            pat = PIXEL_FONT.get(ch, PIXEL_FONT[' '])
            ox = 1 + i * char_w
            for r in range(7):
                row_str = pat[r]
                col = c_top if r < 2 else (c_mid if r < 5 else c_bot)
                for c in range(5):
                    if row_str[c] == '1':
                        px[ox + c, 2 + r] = col

        out = raw.resize((w * scale, h * scale), Image.NEAREST)
        return arcade.Texture(out)

    return _cached(key, build)


def draw_pixel_text(text: str, cx: float, cy: float, pal_name: str = 'gold', scale: int = 3,
                    anchor_x: str = "center", anchor_y: str = "center"):
    tex = pixel_text(text, pal_name, scale)
    x = cx if anchor_x == "center" else (cx + tex.width / 2 if anchor_x == "left" else cx - tex.width / 2)
    y = cy if anchor_y == "center" else (cy + tex.height / 2 if anchor_y == "bottom" else cy - tex.height / 2)
    arcade.draw_texture_rect(tex, arcade.rect.XYWH(x, y, tex.width, tex.height))


def draw_retro_plate(cx, cy, w, h, border_col, cut=8, bg_color=(16, 20, 34, 245)):
    """Draws an authentic 16-bit arcade display plate with beveled corners and scanlines."""
    hw, hh = w / 2, h / 2
    alpha = border_col[3] if len(border_col) > 3 else 255
    sh_a = int(140 * (alpha / 255))
    # 1. Shadow
    sh_pts = [
        (cx - hw + cut + 4, cy - hh - 4), (cx + hw - cut + 4, cy - hh - 4),
        (cx + hw + 4, cy - hh + cut - 4), (cx + hw + 4, cy + hh - cut - 4),
        (cx + hw - cut + 4, cy + hh - 4), (cx - hw + cut + 4, cy + hh - 4),
        (cx - hw + 4, cy + hh - cut - 4), (cx - hw + 4, cy - hh + cut - 4)
    ]
    arcade.draw_polygon_filled(sh_pts, (0, 0, 0, sh_a))

    # 2. Outer dark body
    bg_a = int(bg_color[3] * (alpha / 255)) if len(bg_color) > 3 else int(245 * (alpha / 255))
    out_pts = [
        (cx - hw + cut, cy - hh), (cx + hw - cut, cy - hh),
        (cx + hw, cy - hh + cut), (cx + hw, cy + hh - cut),
        (cx + hw - cut, cy + hh), (cx - hw + cut, cy + hh),
        (cx - hw, cy + hh - cut), (cx - hw, cy - hh + cut)
    ]
    arcade.draw_polygon_filled(out_pts, (bg_color[0], bg_color[1], bg_color[2], bg_a))
    arcade.draw_polygon_outline(out_pts, border_col, 2)

    # 3. Inner neon bracket lines
    in_w, in_h = hw - 4, hh - 4
    in_cut = max(2, cut - 2)
    in_pts = [
        (cx - in_w + in_cut, cy - in_h), (cx + in_w - in_cut, cy - in_h),
        (cx + in_w, cy - in_h + in_cut), (cx + in_w, cy + in_h - in_cut),
        (cx + in_w - in_cut, cy + in_h), (cx - in_w + in_cut, cy + in_h),
        (cx - in_w, cy + in_h - in_cut), (cx - in_w, cy - in_h + in_cut)
    ]
    in_alpha = int(90 * (alpha / 255))
    arcade.draw_polygon_outline(in_pts, (border_col[0], border_col[1], border_col[2], in_alpha), 1)

    # 4. Subtle scanline texture
    scan_a = int(50 * (alpha / 255))
    if scan_a > 5:
        for y in range(int(cy - hh + 4), int(cy + hh - 4), 4):
            arcade.draw_line(cx - hw + cut, y, cx + hw - cut, y, (0, 0, 0, scan_a), 1)
