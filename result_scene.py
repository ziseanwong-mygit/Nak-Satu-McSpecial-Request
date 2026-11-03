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
SEAN_POS = (560.0, 215.0)           # feet
SEAN_SCALE = 1.9
CHAIR_POS = (1330.0, 200.0)         # chair legs on the floor
CHAIR_SCALE = 1.45
JAY_SCALE = 1.6
SEAT_Y = 0.40                       # seat height as a fraction of the chair image height
DIZZY_OFFSET = (-6.0, 0.55)         # eyes: x px from Jayvee's centre, y as a fraction of his height


class WinView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpg")).convert("RGBA"))
        self.sean = img("sean_fight_6")
        self.jay = img("jayvee_fight_6")
        self.chair = img("chair_upright")
        self.eyes = img("fx_dizzy_eyes")
        self.stars = img("fx_stars")
        self.win = img("fx_you_win")
        self.sfx = Sfx("s4_win.wav")
        self.fx = Particles()
        self.t = 0.0
        self.fade = 255.0
        self.leaving = False
        self.cap = arcade.Text("Sean claims the last nugget!", W / 2, 150, ui.WHITE, font_size=34, font_name=FONT_BOLD,
                               anchor_x="center", anchor_y="center")
        self.sub = arcade.Text("Jayvee will think twice before reaching across the table again.", W / 2, 105,
                               ui.MUTED, font_size=20, font_name=FONT, anchor_x="center", anchor_y="center")
        self.cont = arcade.Text("Press  ENTER  to return to the main menu", W / 2, 52, ui.GOLD, font_size=22,
                                font_name=FONT_BOLD, anchor_x="center", anchor_y="center")

    def on_show_view(self):
        self.fade = 255.0
        self.sfx.play("s4_win", 0.8)

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
        elif symbol in (arcade.key.ENTER, arcade.key.RETURN, arcade.key.SPACE) and self.t > 2.5:
            self.leaving = True

    def on_mouse_press(self, x, y, button, modifiers):
        if self.t > 2.5:
            self.leaving = True

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.fx.update(dt)
        if self.t < 4.0 and random.random() < dt * 60:
            self.fx.confetti(2, [(255, 214, 60), (255, 90, 70), (80, 200, 255), (120, 230, 120), (255, 255, 255)])
        if self.leaving:
            self.fade = min(255.0, self.fade + 400 * dt)
            if self.fade >= 255.0:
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
        # Sean, proud, with the nugget
        arcade.draw_ellipse_filled(SEAN_POS[0], SEAN_POS[1] - 6, 330, 46, (0, 0, 0, 90))
        bounce = abs(math.sin(self.t * 3.5)) * 10
        self.sean.draw(SEAN_POS[0], SEAN_POS[1] + bounce, SEAN_SCALE)
        # Jayvee slumped on his chair
        cx, cy = CHAIR_POS
        self.chair.draw(cx, cy, CHAIR_SCALE)
        seat = cy + self.chair.h * SEAT_Y * CHAIR_SCALE
        self.jay.draw(cx + 10, seat, JAY_SCALE)
        jh = self.jay.h * JAY_SCALE
        ex, ey = cx + 10 + DIZZY_OFFSET[0], seat + jh * DIZZY_OFFSET[1]
        wob = math.sin(self.t * 6) * 3
        self.eyes.draw_center(ex, ey + wob, 0.36, 255, self.t * 260)
        self.stars.draw_center(ex + 6, ey + 105 + wob, 0.55, 230, -self.t * 120)
        self.fx.draw()

        # YOU WIN
        p = ease_back((self.t - 0.3) / 0.5)
        if p > 0:
            self.win.draw_center(W / 2, H - 150 + math.sin(self.t * 3) * 6, 2.7 * p, 255)
        if self.t > 1.2:
            self.cap.draw()
            self.sub.draw()
        if self.t > 2.5 and int(self.t * 2) % 2 == 0:
            self.cont.draw()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))


class FightOverView(arcade.View):
    """Lost the fight.  Same look as the intro's game-over screen; Retry replays the fight."""

    def __init__(self, reason: str = "hp", handicap: bool = False):
        super().__init__()
        self.camera = make_camera()
        self.reason = reason
        self.handicap = handicap
        self.bg = arcade.Texture(Image.open(os.path.join(IMAGE_DIR, "gameover.jpg")).convert("RGBA"))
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
        msg = "Jayvee finished Sean off!" if reason == "hp" else "Time's up - Jayvee got the nugget!"
        self.msg = arcade.Text(msg, W / 2, 230, ui.WHITE, font_size=34, font_name=FONT_BOLD, anchor_x="center",
                               anchor_y="center")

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

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        if self.target is None:
            self.fade = max(0.0, self.fade - 500 * dt)
        else:
            self.fade = min(255.0, self.fade + 500 * dt)
            if self.fade >= 255.0:
                if self.target == "retry":
                    from fight_scene import FightView
                    self.window.show_view(FightView(self.handicap))
                else:
                    try:
                        from cutscene import MenuView
                        self.window.show_view(MenuView())
                    except Exception:
                        arcade.exit()

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_gradient(0, 0, W, 330, (0, 0, 0, 0), (0, 0, 0, 170))
        self.msg.draw()
        for name, tex in (("menu", self.tex["main_menubutton"]), ("retry", self.tex["retrybutton"])):
            b = self.btns[name]
            k = 1.06 if self.hover == name else 1.0
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))
