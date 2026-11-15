"""Team look (consistency pass, 13 Nov): the same UI pieces the teammates' parts use, so the whole
game looks like one game. Everything here comes from the group's ui.py and assets/images:

  draw_header()      "SCENE 3 - PART n OF 6" + title (top left) and OBJECTIVE + goal (top right)  [OutsideScene]
  draw_hint_pill()   dark pill at the bottom centre with key caps + captions                      [OutsideScene, FightView]
  draw_choice()      red / grey pill buttons with a gold border and glow                          [CutsceneView]
  caption_pill()     dark rounded caption with a white line and a gold line                       [FightOverView]
  texture()          text_bar.png, the MAIN MENU / RETRY buttons, the pixel GAME OVER title

If ui.py is missing (Part 3 run on its own), simple fallbacks keep everything drawable.
"""
import arcade
from .. import config as C
from .draw import rounded_rect, outlined_rounded_rect

try:
    import ui as _ui  # type: ignore   # the group's shared UI kit (repo root)
except Exception:  # pragma: no cover
    _ui = None

_tex = {}


def texture(rel_path):
    """A team image from assets/images (cached). None if the file is missing."""
    if rel_path not in _tex:
        p = C.TEAM_IMG_DIR / rel_path
        _tex[rel_path] = arcade.load_texture(str(p)) if p.exists() else None
    return _tex[rel_path]


# ---------------------------------------------------------------- header + objective
def draw_header(text, small, title, goal_label, goal):
    """Top of the screen like OutsideScene: dark gradient, red bar + scene name left, gold bar + goal right."""
    W, H = C.W, C.H
    if _ui:
        _ui.draw_gradient(0, H - C.HEADER_GRADIENT_H, W, C.HEADER_GRADIENT_H, (0, 0, 0, 150), (0, 0, 0, 0))
    x, y = C.HEADER_X, H - C.HEADER_Y
    arcade.draw_lbwh_rectangle_filled(x - 22, y - 34, 6, 56, C.RED)
    text.draw("hdr_s", small, x, y, 13, C.GOLD, font_name=C.FONT_BOLD)
    text.draw("hdr_t", title, x, y - 26, 22, C.WHITE, font_name=C.FONT_BOLD)
    if goal:
        rx = W - x
        arcade.draw_lbwh_rectangle_filled(rx + 16, y - 34, 6, 56, C.GOLD)
        text.draw("hdr_gl", goal_label, rx, y, 13, C.GOLD, font_name=C.FONT_BOLD, anchor_x="right")
        text.draw("hdr_g", goal, rx, y - 26, 22, C.WHITE, font_name=C.FONT_BOLD, anchor_x="right")


# ---------------------------------------------------------------- control hints
def draw_hint_pill(text, items, cy=None, alpha=1.0):
    """items = [(["W", "A"], "Walk"), ...]. Same layout as FightView._draw_hints. Returns (left, right)."""
    cy = C.HINT_PILL_Y if cy is None else cy
    size = C.HINT_CAP_SIZE
    caps = []
    total = 0
    for keys, caption in items:
        t = text.get(f"hint:{caption}", caption, 22, C.MUTED, font_name=C.FONT, anchor_y="center")
        cap_w = sum(_cap(k, size)[1] + 8 for k in keys)
        caps.append((keys, t, cap_w))
        total += cap_w + 12 + t.content_width + 56
    total -= 56
    x = (C.W - total) / 2
    if _ui:
        _ui.draw_panel(x - 40, cy - 38, total + 80, 76, radius=38, top=(18, 22, 38, int(215 * alpha)),
                       bottom=(10, 12, 24, int(215 * alpha)), border=(255, 255, 255, int(40 * alpha)), border_w=1, pad=14)
    else:
        rounded_rect(C.W / 2, cy, total + 80, 76, 38, (14, 16, 30, int(215 * alpha)))
    left = x - 40
    for keys, t, _ in caps:
        for k in keys:
            tex, cw = _cap(k, size)
            if tex is not None:
                arcade.draw_texture_rect(tex, arcade.LBWH(x, cy - tex.height / 2 + 3, tex.width, tex.height),
                                         alpha=int(255 * alpha))
            else:
                outlined_rounded_rect(x + cw / 2, cy, cw, size, 9, (255, 255, 255), (170, 178, 196), 2)
                text.draw(f"cap:{k}", k, x + cw / 2, cy, 16, C.INK, font_name=C.FONT_BOLD, anchor_x="center", anchor_y="center")
            x += cw + 8
        x += 4
        t.x, t.y = x, cy
        t.draw()
        x += t.content_width + 56
    return left, x - 56 + 40


def _cap(label, size):
    if _ui:
        return _ui.key_cap(label, size)
    return None, max(size, 14 * len(label) + 20)


# ---------------------------------------------------------------- choice buttons
def draw_choice(cx, cy, w, h, picked, scale=1.0, primary=True):
    """CutsceneView's YES / NO buttons: picked = red pill, gold border, glow; other = grey pill."""
    if _ui is None:
        outlined_rounded_rect(cx, cy, w * scale, h * scale, h / 2, C.RED if picked else (86, 94, 118), C.GOLD if picked else C.WHITE, 3)
        return
    if picked:
        top, bot, glow = (255, 96, 72, 255), (214, 36, 28, 255), (255, 70, 40, 190)
    else:
        top, bot, glow = (86, 94, 118, 255), (56, 62, 84, 255), None
    _ui.draw_pill(cx, cy, int(w), int(h), top, bot, border=C.GOLD + (255,) if picked else (255, 255, 255, 120),
                  glow=glow, scale=scale, border_w=4 if picked else 2)


# ---------------------------------------------------------------- caption
def caption_pill(text, cx, cy, line1, line2, color2=None, w=1100, h=96):
    """FightOverView / WinView caption: dark rounded box, big white line + smaller second line."""
    if _ui:
        _ui.draw_panel(cx - w / 2, cy - h / 2, w, h, radius=int(h / 2), top=(18, 22, 38, 225), bottom=(10, 12, 24, 225),
                       border=(255, 255, 255, 60), border_w=2, pad=18)
    else:
        rounded_rect(cx, cy, w, h, h / 2, (14, 16, 30, 225))
    text.draw("cap1", line1, cx, cy + 22, 36, C.WHITE, font_name=C.FONT_BOLD, anchor_x="center", anchor_y="center")
    text.draw("cap2", line2, cx, cy - 20, 24, color2 or C.GOLD, font_name=C.FONT_BOLD, anchor_x="center", anchor_y="center")


def draw_vignette():
    if _ui:
        _ui.draw_vignette()
