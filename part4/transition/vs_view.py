"""
Scene 4 - the retro-arcade "VS" transition between the dining scene and the fight.

    dining_scene -> VsView(handicap) -> FightView(handicap)

A split red / blue screen: Sean slides in from the left, Jayvee from the right, their name banners pop up and
the lightning bolt + VS badge slams in between them (flash + screen shake).  Then a white flash and a fade
into the fight's own "ROUND 1" banner.  It is not skippable (the Retry button of the game-over screen also
goes through it again).

All timings are the constants below.
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from ..common import make_camera, img, Sfx, Particles, ease_back, lerp, S4_DIR

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# ------------------------------------------------------------------ tuning
T_FADE_IN = 0.25          # fade from black
T_SLIDE = (0.20, 0.80)    # fighters slide in between these times
T_NAMES = 0.75            # name banners pop up
T_BOLT = 1.05             # the VS bolt slams in (flash + shake)
T_LEAVE = 2.55            # white flash + fade out starts
T_END = 3.05              # -> FightView

SEAN_X, JAY_X, FEET_Y = 520.0, 1400.0, 80.0     # where the fighters end up (feet)
SEAN_SCALE, JAY_SCALE = 3.1, 3.2
BOLT_SCALE = 2.15
SPLIT_TOP, SPLIT_BOTTOM = 1090.0, 830.0         # x of the diagonal split at the top / bottom of the screen

RED_L, RED_R = (170, 28, 40), (92, 12, 26)
BLUE_L, BLUE_R = (22, 54, 150), (10, 22, 78)


def _scanlines() -> arcade.Texture:
    """CRT scanlines (one pre-rendered texture)."""
    im = Image.new("RGBA", (4, H), (0, 0, 0, 0))
    for y in range(0, H, 6):
        for dy in range(2):
            if y + dy < H:
                for x in range(4):
                    im.putpixel((x, y + dy), (0, 0, 0, 46))
    return arcade.Texture(im.resize((W, H)))


class VsView(arcade.View):
    def __init__(self, handicap: bool = False, round_num: int = 1):
        super().__init__()
        self.camera = make_camera()
        self.handicap = handicap
        self.round_num = round_num
        self.sean = img("sean_fight_0")
        self.jay = img("jayvee_fight_0")
        self.vs = img("fx_vs")
        self.scan = _scanlines()
        self.sfx = Sfx("s4_qte.wav", "s4_hit.wav", "s4_round.wav")
        self.fx = Particles()
        self.t = 0.0
        self.shake = 0.0
        self.flash = 0.0
        self._bolt_done = False
        self._started = False
        self.leaving = False

        def label(text, x, size, color, anchor):
            return arcade.Text(text, x, 0, color, font_size=size, font_name=FONT_BOLD, anchor_x=anchor,
                               anchor_y="center")
        self.name_sean = label("SEAN", SEAN_X, 72, ui.WHITE, "center")
        self.name_jay = label("JAYVEE", JAY_X, 72, ui.WHITE, "center")
        self.sub_sean = arcade.Text("THE NUGGET DEFENDER", SEAN_X, 0, (255, 214, 140), font_size=20,
                                    font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.sub_jay = arcade.Text("THE NUGGET THIEF", JAY_X, 0, (170, 215, 255), font_size=20,
                                   font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.note = arcade.Text("The nugget is gone!  Sean starts with less health.", W / 2, 46, (255, 214, 140),
                                font_size=24, font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.round_note = arcade.Text("FINAL ROUND - BOTH FIGHTERS AT FULL POWER!", W / 2, 46, (255, 100, 90),
                                      font_size=24, font_name=FONT_BOLD, anchor_x="center", anchor_y="center")

    # ------------------------------------------------------------------ hooks
    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.fx.update(dt)
        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt * 3.2)
        if not self._started and self.t > T_SLIDE[0]:
            self._started = True
            self.sfx.play("s4_qte", 0.8)
        if not self._bolt_done and self.t >= T_BOLT:
            self._bolt_done = True
            self.flash = 1.0
            self.shake = 0.45
            self.sfx.play("s4_hit", 1.0)
            for cx, cols in ((W / 2 - 70, [(255, 236, 120), (255, 255, 255)]), (W / 2 + 70, [(120, 200, 255), (255, 255, 255)])):
                self.fx.burst(cx, H / 2, 30, cols, speed=(250, 900), size=(8, 18), gravity=0)
        if self.t >= T_LEAVE and not self.leaving:
            self.leaving = True
            self.flash = 1.0
            self.sfx.play("s4_round", 0.7)
        if self.t >= T_END:
            from ..fight import FightView
            self.window.show_view(FightView(self.handicap, start_round=self.round_num))

    # ------------------------------------------------------------------ draw
    def on_draw(self):
        self.clear()
        if self.shake > 0:
            amp = 14 * min(1.0, self.shake / 0.3)
            self.camera.position = (W / 2 + random.uniform(-amp, amp), H / 2 + random.uniform(-amp, amp))
        else:
            self.camera.position = (W / 2, H / 2)
        self.camera.use()

        self._draw_background()
        t = self.t
        # fighters slide in
        p = max(0.0, min(1.0, (t - T_SLIDE[0]) / (T_SLIDE[1] - T_SLIDE[0])))
        e = 1 - (1 - p) ** 3
        sx = lerp(-380.0, SEAN_X, e)
        jx = lerp(W + 380.0, JAY_X, e)
        bob = math.sin(t * 5) * 4 if p >= 1 else 0
        arcade.draw_ellipse_filled(sx, FEET_Y - 4, 560, 70, (0, 0, 0, 110))
        arcade.draw_ellipse_filled(jx, FEET_Y - 4, 560, 70, (0, 0, 0, 110))
        self.sean.draw(sx, FEET_Y + bob, SEAN_SCALE)
        self.jay.draw(jx, FEET_Y - bob, JAY_SCALE, flip=True)

        self._draw_names(t)
        self._draw_bolt(t)
        self.fx.draw()
        arcade.draw_texture_rect(self.scan, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_vignette()

        if self.round_num == 2 and t > T_BOLT + 0.3:
            self.round_note.draw()
        elif self.handicap and t > T_BOLT + 0.3:
            self.note.draw()
        # fade in / white flash / fade out
        if t < T_FADE_IN:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(255 * (1 - t / T_FADE_IN))))
        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (255, 255, 255, int(235 * min(1.0, self.flash))))
        if t > T_LEAVE:
            a = min(1.0, (t - T_LEAVE) / (T_END - T_LEAVE))
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(255 * a)))

    def _draw_background(self):
        t = self.t
        # red (Sean) and blue (Jayvee) halves split by a diagonal; they wipe in from the sides
        k = max(0.0, min(1.0, t / 0.35))
        k = 1 - (1 - k) ** 3
        top, bot = lerp(0.0, SPLIT_TOP, k), lerp(0.0, SPLIT_BOTTOM, k)
        arcade.draw_polygon_filled([(0, 0), (bot, 0), (top, H), (0, H)], RED_L)
        arcade.draw_polygon_filled([(W - (W - bot) * k, 0), (W, 0), (W, H), (W - (W - top) * k, H)], BLUE_L)
        # darker lower halves for depth
        arcade.draw_polygon_filled([(0, 0), (bot, 0), (lerp(bot, top, 0.42), H * 0.42), (0, H * 0.42)], (*RED_R, 150))
        arcade.draw_polygon_filled([(W, 0), (W - (W - bot) * k, 0),
                                    (W - (W - lerp(bot, top, 0.42)) * k, H * 0.42), (W, H * 0.42)], (*BLUE_R, 170))
        # moving speed stripes, drawn in each half's colour
        off = (t * 420) % 260
        for i in range(-2, 12):
            x = i * 260 + off
            arcade.draw_polygon_filled([(x, 0), (x + 70, 0), (x + 70 + 240, H), (x + 240, H)], (255, 255, 255, 14))
        # bright edge along the split
        arcade.draw_line(bot, 0, top, H, (255, 255, 255, 120), 6)

    def _draw_names(self, t):
        if t < T_NAMES:
            return
        p = ease_back((t - T_NAMES) / 0.35)
        for txt, sub, x, side in ((self.name_sean, self.sub_sean, SEAN_X, -1), (self.name_jay, self.sub_jay, JAY_X, 1)):
            by = H - 125.0                      # banners sit at the top so they never cover the fighters' feet
            w = 620 * max(0.02, min(1.0, p))
            bar = arcade.rect.XYWH(x, by, w, 170)
            arcade.draw_polygon_filled([(bar.left + 28, bar.bottom), (bar.right, bar.bottom),
                                        (bar.right - 28, bar.top), (bar.left, bar.top)], (12, 14, 28, 225))
            arcade.draw_polygon_outline([(bar.left + 28, bar.bottom), (bar.right, bar.bottom),
                                         (bar.right - 28, bar.top), (bar.left, bar.top)], ui.GOLD, 5)
            if p > 0.6:
                txt.y, sub.y = by + 22, by - 50
                txt.draw()
                sub.draw()

    def _draw_bolt(self, t):
        if t < T_BOLT:
            return
        p = ease_back((t - T_BOLT) / 0.32)
        pulse = 1.0 + 0.03 * math.sin((t - T_BOLT) * 9)
        self.vs.draw_center(W / 2, H / 2 + 10, BOLT_SCALE * max(0.02, p) * pulse, 255, 0)
