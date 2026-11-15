"""
Scene 4 - Game Over View.

FightOverView: game over after losing the fight (health gone or time up):
retry the fight (replays the VS screen) or main menu.
"""

import math
import os

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from ..common import (
    make_camera, img, Sfx, Particles, ease_back, IMAGE_DIR, S4_DIR, SOUND_DIR,
    handle_window_key
)
from ..transition import VsView
from .win_view import (
    draw_dining_table, draw_halo_front, draw_halo_back, draw_swirl_eye,
    CAPTION_Y
)

W, H = SCREEN_WIDTH, SCREEN_HEIGHT


class FightOverView(arcade.View):
    """Lost the fight. Mirror of the win scene: Sean slumped and dizzy on the chair, Jayvee gloating with the
    nugget, the dining table (with the meal) in the middle. Retry replays the VS screen + fight; Menu = main menu."""

    FLOOR_Y = 300.0                     # where the table base / chair legs / Jayvee's feet touch the floor
    TABLE_X, TABLE_SCALE = 960.0, 0.92
    CHAIR_POS = (620.0, 150.0)
    CHAIR_SCALE = 0.85
    SEAT_Y = 0.40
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
        if handle_window_key(self.window, symbol):
            return
        if symbol in (arcade.key.R, arcade.key.ENTER, arcade.key.RETURN) and self.target is None:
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
                    self.window.show_view(VsView(self.handicap))
                else:
                    try:
                        from part1.cutscene import MenuView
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
        self.chair.draw(cx, cy, self.CHAIR_SCALE)
        self._sx = cx + 10
        self._sy = cy + self.chair.h * self.SEAT_Y * self.CHAIR_SCALE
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
