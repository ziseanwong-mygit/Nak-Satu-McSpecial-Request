"""
Scene 4 - results.

WinView       back in the dining hall: Jayvee collapsed on his chair with spinning dizzy eyes, Sean proudly
              holding the last nugget, "YOU WIN" and confetti.  (End of the story.)
FightOverView game over after losing the fight (health gone or time up): retry the fight or main menu.
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from s4_common import make_camera, img, Sfx, Particles, ease_back, IMAGE_DIR, S4_DIR, SOUND_DIR

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# --- layout (tune after looking at the screen) ---
FLOOR_Y = 300.0                     # where the table base / chair legs / standing feet touch the floor
TABLE_X, TABLE_SCALE = 960.0, 0.92
SEAN_POS = (630.0, 165.0)           # Sean's feet (win scene: standing, proud)
SEAN_SCALE = 1.5
CHAIR_POS = (1300.0, 150.0)         # chair legs on the floor
CHAIR_SCALE = 0.85                  # matches the table (seat roughly at table-top height)
SEAT_Y = 0.40                       # seat height as a fraction of the chair image height
JAY_SCALE = 1.25
JAY_FEET = (120, 19)                # seat contact point inside jayvee_fight_6.png (px from left, px up from bottom)
JAY_EYES = ((113, 161), (152, 149))  # eye centres in jayvee_fight_6.png (px from left, px up from bottom)
JAY_EYE_R = 17
CAPTION_Y = 770.0                   # centre of the caption pill, just under the YOU WIN / GAME OVER banner
JAY_HALO = (125, 205, 88, 18)       # ring centre x, y and radii (sprite px)


# --- emoji-style dizziness: spiral eyes + a ring of stars circling the head --------------------------------------
NAVY = (38, 24, 72)
STAR_YELLOW = (255, 214, 60)
RING = (226, 208, 255)


def _star(cx, cy, r, angle, fill=STAR_YELLOW, outline=NAVY):
    pts = []
    for i in range(10):
        a = angle + i * math.pi / 5 + math.pi / 2
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    arcade.draw_polygon_filled(pts, fill)
    arcade.draw_polygon_outline(pts, outline, max(2, r * 0.18))


def _ring_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * rx, cy + math.sin(a0 + (a1 - a0) * i / n) * ry)
            for i in range(n + 1)]


def draw_halo_back(cx, cy, rx, ry, t):
    """Far half of the ring + the stars that are behind the head (call BEFORE drawing the character)."""
    arcade.draw_line_strip(_ring_pts(cx, cy, rx, ry, math.pi, 2 * math.pi), RING, 6)
    for k in range(5):
        a = t * 2.2 + k * 2 * math.pi / 5
        if math.sin(a) < 0:
            _star(cx + math.cos(a) * rx, cy + math.sin(a) * ry, 22 + 5 * math.sin(a), a * 0.5)


def draw_halo_front(cx, cy, rx, ry, t):
    """Near half of the ring + the stars in front of the head (call AFTER drawing the character)."""
    arcade.draw_line_strip(_ring_pts(cx, cy, rx, ry, 0, math.pi), RING, 6)
    for k in range(5):
        a = t * 2.2 + k * 2 * math.pi / 5
        if math.sin(a) >= 0:
            _star(cx + math.cos(a) * rx, cy + math.sin(a) * ry, 22 + 5 * math.sin(a), a * 0.5)
    # a few small stars twinkling above the head
    for i, (dx, dy, r) in enumerate(((-0.55, 1.9, 11), (0.15, 2.5, 14), (0.75, 1.8, 10))):
        tw = 0.75 + 0.25 * math.sin(t * 5 + i * 2)
        _star(cx + dx * rx, cy + dy * ry, r * tw, 0.3 * i)


def draw_swirl_eye(cx, cy, r, t, lw=4):
    """Hypnotic spiral eye: a white disc with a dark ring and a spiral that turns slowly."""
    arcade.draw_circle_filled(cx, cy, r, (255, 255, 255))
    arcade.draw_circle_outline(cx, cy, r, NAVY, lw)
    pts = []
    turns, n = 2.6, 46
    for i in range(n + 1):
        f = i / n
        a = f * turns * 2 * math.pi + t * 4.0
        pts.append((cx + math.cos(a) * r * 0.86 * f, cy + math.sin(a) * r * 0.86 * f))
    arcade.draw_line_strip(pts, NAVY, lw - 1)


def draw_dining_table(cx, floor_y, scale, items, imgs):
    """The dining table in the middle with the meal set on it.  items: names to include."""
    imgs["table"].draw(cx, floor_y, scale)
    front, back = floor_y + 193 * scale / 0.92, floor_y + 299 * scale / 0.92

    def sy(d):
        return front + (back - front) * d - 4

    def shadow(x, y, w):
        arcade.draw_ellipse_filled(x, y - 2, w, w * 0.16, (30, 16, 8, 90))

    k = scale / 0.92
    sp = [(0.72, "drink_l", cx - 160 * k, imgs["drink"], 0.21 * k, 52),
          (0.72, "drink_r", cx + 160 * k, imgs["drink"], 0.21 * k, 52),
          (0.10, "burger_l", cx - 170 * k, imgs["burger"], 0.26 * k, 130),
          (0.10, "burger_r", cx + 190 * k, imgs["burger"], 0.26 * k, 130)]
    if "nuggets" in items:
        sp.append((0.45, "nuggets", cx - 125 * k, imgs["nuggets"], 0.38 * k, 125))
    for d, _, x, im, sc, sw in sorted(sp, key=lambda e: -e[0]):
        shadow(x, sy(d), sw * k)
        im.draw(x, sy(d), sc)
    shadow(cx, sy(0.12), 340 * k)
    imgs["tray"].draw(cx, sy(0.12), 0.70 * k)
    if "fries" in items:
        imgs["pile"].draw(cx, sy(0.10) + 14 * k, 112 / imgs["pile"].body_h * k)


class WinView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpeg")).convert("RGBA"))
        self.sean = img("sean_fight_6")
        self.jay = img("jayvee_fight_6")
        self.chair = img("chair_upright_dark")      # yellow chair recoloured to match the dining chairs
        self.props = {"table": img("table_toon"), "tray": img("tray_brown_toon"), "pile": img("fries_pile_toon"),
                      "burger": img("burger_toon"), "drink": img("soda_cup_toon")}
        self.win = img("fx_you_win")
        self.sfx = Sfx("s4_win.wav")
        self.fx = Particles()
        self.t = 0.0
        self.fade = 255.0
        self.leaving = False
        self.cap = arcade.Text("Sean claims the last nugget!", W / 2, CAPTION_Y + 22, ui.WHITE, font_size=36, font_name=FONT_BOLD,
                               anchor_x="center", anchor_y="center")
        self.sub = arcade.Text("Jayvee will think twice before reaching across the table again.", W / 2, CAPTION_Y - 22,
                               ui.MUTED, font_size=24, font_name=FONT, anchor_x="center", anchor_y="center")
        # same buttons as the game-over screen: Main Menu and Finish (quit the game)
        self.tex = {n: arcade.Texture(Image.open(os.path.join(IMAGE_DIR, f"{n}.png")).convert("RGBA"))
                    for n in ("main_menubutton", "finishbutton")}
        self.btns = {"menu": arcade.rect.XYWH(W / 2 - 220, 90, 320, 104), "finish": arcade.rect.XYWH(W / 2 + 220, 90, 320, 104)}
        self.hover = None
        self.target = None

    def on_show_view(self):
        self.fade = 255.0
        self.sfx.play("s4_win", 0.8)

    def _button_at(self, x, y):
        wx, wy = self.camera.unproject((x, y))[:2]
        for name, b in self.btns.items():
            if b.left <= wx <= b.right and b.bottom <= wy <= b.top:
                return name
        return None

    def _choose(self, name):
        if self.t > 2.5 and self.target is None:
            self.target = name
            self.leaving = True

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
        elif symbol in (arcade.key.ENTER, arcade.key.RETURN, arcade.key.M):
            self._choose("menu")
        elif symbol == arcade.key.F:
            self._choose("finish")

    def on_mouse_motion(self, x, y, dx, dy):
        self.hover = self._button_at(x, y) if self.t > 2.5 else None

    def on_mouse_press(self, x, y, button, modifiers):
        hit = self._button_at(x, y)
        if hit:
            self._choose(hit)

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.fx.update(dt)
        if self.t < 4.0 and random.random() < dt * 60:
            self.fx.confetti(2, [(255, 214, 60), (255, 90, 70), (80, 200, 255), (120, 230, 120), (255, 255, 255)])
        if self.leaving:
            self.fade = min(255.0, self.fade + 400 * dt)
            if self.fade >= 255.0:
                if self.target == "finish":
                    arcade.exit()
                else:
                    try:
                        from cutscene import MenuView
                        self.window.show_view(MenuView())
                    except Exception:
                        arcade.exit()
        else:
            self.fade = max(0.0, self.fade - 400 * dt)

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_gradient(0, 0, W, H, (10, 12, 30, 90), (10, 12, 30, 20))
        ui.draw_vignette()
        # table + meal in the middle (the nugget box is gone: Sean is holding the nugget)
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 16, 520, 80, (12, 6, 2, 60))
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 4, 330, 46, (12, 6, 2, 110))
        draw_dining_table(TABLE_X, FLOOR_Y, TABLE_SCALE, (), self.props)
        # Sean, proud, with the nugget
        arcade.draw_ellipse_filled(SEAN_POS[0], SEAN_POS[1] - 6, 330, 46, (0, 0, 0, 90))
        bounce = abs(math.sin(self.t * 3.5)) * 10
        self.sean.draw(SEAN_POS[0], SEAN_POS[1] + bounce, SEAN_SCALE)
        # Jayvee slumped on his chair, dizzy
        cx, cy = CHAIR_POS
        arcade.draw_ellipse_filled(cx, cy - 4, 440, 60, (0, 0, 0, 100))      # floor shadow under the chair
        self.chair.draw(cx, cy, CHAIR_SCALE, flip=True)   # mirrored: back of the chair on the right, facing the table
        jx = cx + 10
        jy = cy + self.chair.h * SEAT_Y * CHAIR_SCALE

        def px(x, y):
            return jx - (x - JAY_FEET[0]) * JAY_SCALE, jy + (y - JAY_FEET[1]) * JAY_SCALE   # mirrored: he faces the table
        hx, hy = px(JAY_HALO[0], JAY_HALO[1])
        hrx, hry = JAY_HALO[2] * JAY_SCALE, JAY_HALO[3] * JAY_SCALE
        draw_halo_back(hx, hy, hrx, hry, self.t)
        self.jay.draw(jx, jy, JAY_SCALE, feet=JAY_FEET, flip=True)
        for ex, ey in JAY_EYES:
            wx, wy = px(ex, ey)
            draw_swirl_eye(wx, wy, JAY_EYE_R * JAY_SCALE, self.t, 3)
        draw_halo_front(hx, hy, hrx, hry, self.t)
        self.fx.draw()

        # YOU WIN
        p = ease_back((self.t - 0.3) / 0.5)
        if p > 0:
            self.win.draw_center(W / 2, H - 150 + math.sin(self.t * 3) * 6, 2.7 * p, 255)
        if self.t > 1.2:
            ui.draw_pill(W / 2, CAPTION_Y, 1100, 100, (10, 12, 24, 220), (10, 12, 24, 220), border=(255, 255, 255, 55), border_w=2)
            self.cap.draw()
            self.sub.draw()
        if self.t > 2.5:
            for name in ("menu", "finish"):
                tex = self.tex["main_menubutton" if name == "menu" else "finishbutton"]
                b = self.btns[name]
                k = 1.06 if self.hover == name else 1.0
                arcade.draw_texture_rect(tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))


class FightOverView(arcade.View):
    """Lost the fight.  Mirror of the win scene: Sean slumped and dizzy on the chair, Jayvee gloating with the
    nugget, the dining table (with the meal) in the middle.  Retry replays the VS screen + fight; Menu = main menu."""

    FLOOR_Y = 300.0                     # where the table base / chair legs / Jayvee's feet touch the floor
    TABLE_X, TABLE_SCALE = 960.0, 0.92
    CHAIR_POS = (620.0, 150.0)
    SEAN_SCALE = 0.85
    SEAN_FEET = (172, 43)               # seat contact point inside sean_fight_8.png (px from left, px up from bottom)
    SEAN_EYES = ((178, 278), (237, 256))  # eye centres in sean_fight_8.png (px from left, px up from bottom)
    EYE_R = 27                          # swirl eye radius (sprite px)
    HALO = (190, 340, 155, 30)          # ring centre x, y (sprite px) and radii rx, ry (sprite px)
    JAY_POS = (1290.0, 165.0)
    JAY_SCALE = 1.0

    def __init__(self, reason: str = "hp", handicap: bool = False):
        super().__init__()
        self.camera = make_camera()
        self.reason = reason
        self.handicap = handicap
        self.t = 0.0
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpeg")).convert("RGBA"))
        self.chair = img("chair_upright_dark")
        self.sean = img("sean_fight_8")
        self.jay = img("jayvee_fight_8")
        self.SEAN_FEET_ANCHOR = self.SEAN_FEET
        self.props = {"table": img("table_toon"), "tray": img("tray_brown_toon"), "pile": img("fries_pile_toon"),
                      "burger": img("burger_toon"), "drink": img("soda_cup_toon")}
        self.tex = {n: arcade.Texture(Image.open(os.path.join(IMAGE_DIR, f"{n}.png")).convert("RGBA"))
                    for n in ("main_menubutton", "retrybutton")}
        self.btns = {"menu": arcade.rect.XYWH(W / 2 - 220, 90, 320, 104), "retry": arcade.rect.XYWH(W / 2 + 220, 90, 320, 104)}
        self.hover = None
        self.target = None
        self.fade = 255.0
        self.player = None
        try:
            self.snd = arcade.load_sound(os.path.join(SOUND_DIR, "Genshin Impact Game over Sound effect.mp3"))
        except Exception:
            self.snd = None
        self.banner = img("fx_game_over")
        msg = "Jayvee finished Sean off!" if reason == "hp" else "Time's up - Jayvee got the nugget!"
        self.msg = arcade.Text(msg, W / 2, CAPTION_Y + 22, ui.WHITE, font_size=36, font_name=FONT_BOLD, anchor_x="center",
                               anchor_y="center")
        self.sub = arcade.Text("Don't let him have the last nugget. Try again!", W / 2, CAPTION_Y - 22, (255, 214, 140),
                               font_size=24, font_name=FONT_BOLD, anchor_x="center", anchor_y="center")

    def on_show_view(self):
        self.fade = 255.0
        if self.snd is not None and self.player is None:
            self.player = arcade.play_sound(self.snd, volume=0.8)

    def on_hide_view(self):
        Sfx.stop(self.player)
        self.player = None

    def _button_at(self, x, y):
        wx, wy = self.camera.unproject((x, y))[:2]
        for name, b in self.btns.items():
            if b.left <= wx <= b.right and b.bottom <= wy <= b.top:
                return name
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        self.hover = self._button_at(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        hit = self._button_at(x, y)
        if hit and self.target is None:
            self.target = hit

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol in (arcade.key.R, arcade.key.ENTER, arcade.key.RETURN) and self.target is None:
            self.target = "retry"
        elif symbol == arcade.key.M and self.target is None:
            self.target = "menu"

    def _tick(self, dt):
        dt = min(dt, 1 / 20)
        if self.target is None:
            self.fade = max(0.0, self.fade - 500 * dt)
        else:
            self.fade = min(255.0, self.fade + 500 * dt)
            if self.fade >= 255.0:
                if self.target == "retry":
                    from vs_scene import VsView          # Retry replays the VS screen too
                    self.window.show_view(VsView(self.handicap))
                else:
                    try:
                        from cutscene import MenuView
                        self.window.show_view(MenuView())
                    except Exception:
                        arcade.exit()

    def on_update(self, dt):
        self.t += min(dt, 1 / 20)
        self._tick(dt)

    def _sean_px(self, px, py):
        """Sprite pixel (from left, from bottom) -> world position."""
        fx, fy = self.SEAN_FEET
        return self._sx + (px - fx) * self.SEAN_SCALE, self._sy + (py - fy) * self.SEAN_SCALE

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_gradient(0, 0, W, H, (10, 12, 30, 90), (10, 12, 30, 20))
        ui.draw_vignette()
        fl = self.FLOOR_Y
        # floor shadows, table + meal in the middle (the nugget box is gone: Jayvee has it)
        arcade.draw_ellipse_filled(self.TABLE_X, fl + 16, 520, 80, (12, 6, 2, 60))
        arcade.draw_ellipse_filled(self.TABLE_X, fl + 4, 330, 46, (12, 6, 2, 110))
        draw_dining_table(self.TABLE_X, fl, self.TABLE_SCALE, (), self.props)
        # Sean, slumped and dizzy on the chair
        cx, cy = self.CHAIR_POS
        arcade.draw_ellipse_filled(cx, cy + 40, 450, 100, (0, 0, 0, 100))      # floor shadow under the chair
        self.chair.draw(cx, cy, CHAIR_SCALE)
        self._sx = cx + 10
        self._sy = cy + self.chair.h * SEAT_Y * CHAIR_SCALE
        hx, hy, rx, ry = self.HALO
        hcx, hcy = self._sean_px(hx, hy)
        rx, ry = rx * self.SEAN_SCALE, ry * self.SEAN_SCALE
        draw_halo_back(hcx, hcy, rx, ry, self.t)
        self.sean.draw(self._sx, self._sy, self.SEAN_SCALE, feet=self.SEAN_FEET_ANCHOR)
        for ex, ey in self.SEAN_EYES:
            wx, wy = self._sean_px(ex, ey)
            draw_swirl_eye(wx, wy, self.EYE_R * self.SEAN_SCALE, self.t, 4)
        draw_halo_front(hcx, hcy, rx, ry, self.t)
        # Jayvee, gloating with the nugget
        jx, jy = self.JAY_POS
        arcade.draw_ellipse_filled(jx, jy - 6, 330, 46, (0, 0, 0, 90))
        self.jay.draw(jx, jy + abs(math.sin(self.t * 3.5)) * 10, self.JAY_SCALE, flip=True)   # faces the table
        # texts on dark pills
        p = ease_back((self.t - 0.3) / 0.5)
        if p > 0:
            self.banner.draw_center(W / 2, H - 150 + math.sin(self.t * 3) * 6, 1.3 * p, 255)
        ui.draw_pill(W / 2, CAPTION_Y, 1100, 100, (10, 12, 24, 220), (10, 12, 24, 220), border=(255, 255, 255, 55), border_w=2)
        self.msg.draw()
        self.sub.draw()
        for name, tex in (("menu", self.tex["main_menubutton"]), ("retry", self.tex["retrybutton"])):
            b = self.btns[name]
            k = 1.06 if self.hover == name else 1.0
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))
