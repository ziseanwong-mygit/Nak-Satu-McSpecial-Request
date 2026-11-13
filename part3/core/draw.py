"""Small drawing helpers shared by dialogue, HUD, transitions and placeholders."""
import math
import arcade


def rounded_rect(cx, cy, w, h, r, color):
    """Filled rounded rectangle from 3 rects + 4 circles (cheap, no textures)."""
    r = min(r, w / 2, h / 2)
    arcade.draw_lbwh_rectangle_filled(cx - w / 2 + r, cy - h / 2, w - 2 * r, h, color)
    arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2 + r, w, h - 2 * r, color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            arcade.draw_circle_filled(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, color, num_segments=16)


def outlined_rounded_rect(cx, cy, w, h, r, fill, edge, ow):
    rounded_rect(cx, cy, w + 2 * ow, h + 2 * ow, r + ow, edge)
    rounded_rect(cx, cy, w, h, r, fill)


def rotated_rect(cx, cy, w, h, angle_deg, color):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca)
           for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    arcade.draw_polygon_filled(pts, color)


def star_points(cx, cy, r_out, r_in=None, points=5, rot=90):
    r_in = r_in or r_out * 0.45
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180 / points)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def draw_star(cx, cy, r, fill, edge=(30, 20, 10), ow=3):
    arcade.draw_polygon_filled(star_points(cx, cy, r + ow), edge)
    arcade.draw_polygon_filled(star_points(cx, cy, r), fill)


def alpha(color, a):
    return (color[0], color[1], color[2], int(max(0, min(255, a))))


class TextCache:
    """arcade.Text objects are fast, draw_text() is not: keep one per key and just move it."""
    def __init__(self): self._t = {}

    def get(self, key, text, size, color, **kw) -> arcade.Text:
        t = self._t.get(key)
        if t is None:
            t = arcade.Text(text, 0, 0, color, size, **kw)
            self._t[key] = t
        if t.text != text:
            t.text = text
        if tuple(t.color) != tuple(color) and tuple(t.color[:3]) != tuple(color[:3]):
            t.color = color
        return t

    def draw(self, key, text, x, y, size=24, color=(255, 255, 255), **kw):
        t = self.get(key, text, size, color, **kw)
        t.x, t.y = x, y
        t.draw()
        return t
