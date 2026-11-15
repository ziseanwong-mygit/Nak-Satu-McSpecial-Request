"""
Scene 4 - the retro-arcade "VS" transition between the dining scene and the fight.

    dining_scene -> VsView(handicap) -> FightView(handicap)

A split red / blue screen: Sean slides in from the left, Jayvee from the right, their name banners pop up and
the lightning bolt + VS badge slams in between them (flash + screen shake).
Following the clash, a Part-3 style "HOW TO PLAY" instruction card pops up with round-specific mechanics:
  - Round 1: Lane movement, Tray Parry, charging Super meter, and Chair Slam QTE.
  - Round 2: Curving/arcing trick projectiles, 3-reflect Heavy Soda Stun Gauge, Tray Rush pummel, and unsafe super counter-punish.
The player clicks or presses SPACE to start the fight.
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
T_CARD_APPEAR = 1.80      # after the VS clash settles, How to Play card pops up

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


def _rounded_rect(cx, cy, w, h, r, color):
    """Filled rounded rectangle from 3 rects + 4 circles (pure Arcade geometry, matching Part 3)."""
    r = min(r, w / 2, h / 2)
    arcade.draw_lbwh_rectangle_filled(cx - w / 2 + r, cy - h / 2, w - 2 * r, h, color)
    arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2 + r, w, h - 2 * r, color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            arcade.draw_circle_filled(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, color, num_segments=16)


def _outlined_rounded_rect(cx, cy, w, h, r, fill, edge, ow):
    """Outlined rounded rectangle with custom fill and outline width (Part 3 style)."""
    _rounded_rect(cx, cy, w + 2 * ow, h + 2 * ow, r + ow, edge)
    _rounded_rect(cx, cy, w, h, r, fill)


CARD_CONFIG = {
    1: {
        "title": "HOW TO PLAY - ROUND 1",
        "intro": "Parry Jayvee's food barrage and build your Super Meter!",
        "card_w": 1180,
        "card_h": 560,
        "items": [
            {
                "badge": "[W / S] or MOUSE",
                "tag": "SWITCH LANES",
                "text": "Move UP / DOWN (or move mouse) between HIGH, MID, and LOW lanes.",
                "badge_col": (255, 214, 60),
                "badge_text_col": (20, 16, 24),
            },
            {
                "badge": "[F] or LEFT CLICK",
                "tag": "TRAY PARRY",
                "text": "Bash incoming food back at Jayvee to deplete his health and charge your Super Meter.",
                "badge_col": (255, 214, 60),
                "badge_text_col": (20, 16, 24),
            },
            {
                "badge": "[SPACE] or R-CLICK",
                "tag": "SUPER CHAIR SLAM",
                "text": "When Super Meter is FULL, trigger Chair Lift QTE. Mash [SPACE] to slam Jayvee!",
                "badge_col": (255, 175, 45),
                "badge_text_col": (20, 16, 24),
            },
        ],
        "rule": "Rule: Deplete Jayvee's health bar or execute the Chair Slam QTE to win Round 1!",
        "go": "CLICK OR PRESS SPACE TO FIGHT!",
    },
    2: {
        "title": "HOW TO PLAY - FINAL ROUND",
        "intro": "Jayvee is ENRAGED! Watch out for trick sodas and heavy attacks!",
        "card_w": 1180,
        "card_h": 640,
        "items": [
            {
                "badge": "[W / S] or MOUSE",
                "tag": "TRICK PROJECTILES",
                "text": "Jayvee throws curving sodas, high arcs, and double throws. Watch lanes closely!",
                "badge_col": (255, 214, 60),
                "badge_text_col": (20, 16, 24),
            },
            {
                "badge": "[!] DANGER + [F]",
                "tag": "STUN GAUGE (3 REFLECTS)",
                "text": "Red heavy sodas are telegraphed with '!'. Reflect 3 heavy sodas to cause EXHAUST.",
                "badge_col": (235, 55, 45),
                "badge_text_col": (255, 255, 255),
            },
            {
                "badge": "MASH [F] / L-CLICK",
                "tag": "TRAY RUSH",
                "text": "While Jayvee is EXHAUSTED, rush forward and pummel him repeatedly for heavy damage!",
                "badge_col": (255, 214, 60),
                "badge_text_col": (20, 16, 24),
            },
            {
                "badge": "[SPACE] (EXHAUST ONLY)",
                "tag": "CHAIR SLAM FINISHER",
                "text": "Super is UNSAFE while Jayvee is active! ONLY slam the chair when he is EXHAUSTED!",
                "badge_col": (255, 175, 45),
                "badge_text_col": (20, 16, 24),
            },
        ],
        "rule": "Rule: Break Jayvee's 3-bar Stun Gauge to exhaust him, then unleash the Chair Slam KO!",
        "go": "CLICK OR PRESS SPACE FOR FINAL ROUND!",
    },
}


class VsView(arcade.View):
    def __init__(self, handicap: bool = False, round_num: int = 1):
        super().__init__()
        self.camera = make_camera()
        self.handicap = handicap
        self.round_num = 2 if round_num >= 2 else 1
        self.sean = img("sean_fight_0")
        self.jay = img("jayvee_fight_0")
        self.vs = img("fx_vs")
        self.scan = _scanlines()
        self.sfx = Sfx("s4_qte.wav", "s4_hit.wav", "s4_round.wav", "click.wav")
        self.fx = Particles()
        self.t = 0.0
        self.shake = 0.0
        self.flash = 0.0
        self._bolt_done = False
        self._started = False
        self.leaving = False
        self.fade_out_t = 0.0

        # Card state
        self.show_card = False
        self.card_pop = 0.0
        self.card_t = 0.0
        self.cfg = CARD_CONFIG[self.round_num]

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

        self._init_card_texts()

    def _init_card_texts(self):
        """Pre-construct arcade.Text objects for zero-allocation rendering."""
        cfg = self.cfg
        w = cfg["card_w"]
        cx, cy = W / 2, H / 2 + 35
        h = cfg["card_h"]

        self.txt_card_title = arcade.Text(
            cfg["title"], cx, cy + h / 2 - 50, (255, 255, 255), font_size=40,
            font_name=FONT_BOLD, anchor_x="center", anchor_y="center"
        )
        self.txt_card_intro = arcade.Text(
            cfg["intro"], cx, cy + h / 2 - 124, (30, 24, 28), font_size=22,
            font_name=FONT_BOLD, anchor_x="center", anchor_y="center"
        )

        rule_str = cfg["rule"]
        if self.round_num == 1 and self.handicap:
            rule_str += " (Handicap: Sean starts with half HP!)"
        self.txt_card_rule = arcade.Text(
            rule_str, cx, cy - h / 2 + 38, (110, 30, 30), font_size=19,
            font_name=FONT, italic=True, anchor_x="center", anchor_y="center"
        )
        self.txt_card_go = arcade.Text(
            cfg["go"], cx, 0, (20, 16, 24), font_size=25,
            font_name=FONT_BOLD, anchor_x="center", anchor_y="center"
        )

        # Row items
        self.row_texts = []
        start_y = cy + h / 2 - 188
        row_gap = 96 if self.round_num == 1 else 86
        for idx, it in enumerate(cfg["items"]):
            ry = start_y - idx * row_gap
            badge_x = cx - w / 2 + 155
            txt_x = cx - w / 2 + 300

            b_txt = arcade.Text(
                it["badge"], badge_x, ry, it["badge_text_col"], font_size=15,
                font_name=FONT_BOLD, anchor_x="center", anchor_y="center"
            )
            tag_txt = arcade.Text(
                it["tag"], txt_x, ry + 12, (185, 25, 25), font_size=19,
                font_name=FONT_BOLD, anchor_x="left", anchor_y="center"
            )
            desc_txt = arcade.Text(
                it["text"], txt_x, ry - 14, (38, 38, 38), font_size=17,
                font_name=FONT_BOLD, anchor_x="left", anchor_y="center",
                width=int(w - 340), multiline=False
            )
            self.row_texts.append((ry, badge_x, b_txt, tag_txt, desc_txt, it["badge_col"]))

    # ------------------------------------------------------------------ hooks
    def _start_fight(self):
        if self.leaving:
            return
        self.leaving = True
        self.flash = 1.0

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            return

        if self.leaving:
            return

        if symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN, arcade.key.F):
            if not self.show_card:
                # Fast forward to card overlay
                self.t = max(self.t, T_CARD_APPEAR)
                self._bolt_done = True
                self.show_card = True
                self.card_pop = 1.0
            else:
                self._start_fight()

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int):
        if self.leaving:
            return
        if button in (arcade.MOUSE_BUTTON_LEFT, arcade.MOUSE_BUTTON_RIGHT):
            if not self.show_card:
                self.t = max(self.t, T_CARD_APPEAR)
                self._bolt_done = True
                self.show_card = True
                self.card_pop = 1.0
            else:
                self._start_fight()

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.fx.update(dt)
        self.shake = max(0.0, self.shake - dt)
        self.flash = max(0.0, self.flash - dt * 4.2)

        if not self._started and self.t > T_SLIDE[0]:
            self._started = True
            self.sfx.play("s4_qte", 0.8)

        if not self._bolt_done and self.t >= T_BOLT:
            self._bolt_done = True
            self.flash = 1.0
            self.shake = 0.45
            self.sfx.play("s4_hit", 1.0)
            # Left side (Sean): High-energy volcanic fiery red & gold clash streaks
            self.fx.burst(W / 2 - 80, H / 2, 36,
                          [(255, 60, 40), (255, 140, 40), (255, 235, 120), (255, 255, 255)],
                          speed=(300, 950), size=(8, 18), gravity=0)
            # Right side (Jayvee): High-voltage electric cyan & neon blue clash streaks
            self.fx.burst(W / 2 + 80, H / 2, 36,
                          [(40, 160, 255), (90, 220, 255), (180, 240, 255), (255, 255, 255)],
                          speed=(300, 950), size=(8, 18), gravity=0)
            # Center lightning detonation core
            self.fx.burst(W / 2, H / 2 + 10, 20,
                          [(255, 255, 255), (255, 245, 180)],
                          speed=(200, 650), size=(10, 20), gravity=0)

        # Trigger How to Play card popup
        if not self.leaving:
            if not self.show_card and self.t >= T_CARD_APPEAR:
                self.show_card = True
                self.card_pop = 0.0

            if self.show_card:
                self.card_t += dt
                if self.card_pop < 1.0:
                    self.card_pop = min(1.0, self.card_pop + dt / 0.32)

        # Fade out when leaving to start fight
        if self.leaving:
            self.fade_out_t += dt
            if self.fade_out_t >= 0.45:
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

        # Dual clash shockwave ring expanding from center
        if self._bolt_done and (t - T_BOLT) < 0.38:
            rp = max(0.0, min(1.0, (t - T_BOLT) / 0.38))
            rr = 20.0 + rp * 260.0
            ra = int(max(0, min(255, 240 * (1.0 - rp))))
            arcade.draw_circle_outline(W / 2, H / 2 + 10, rr, (255, 220, 100, ra), max(2.0, 6.0 * (1.0 - rp)), num_segments=36)
            arcade.draw_circle_outline(W / 2, H / 2 + 10, rr * 0.78, (120, 230, 255, int(max(0, min(255, ra * 0.8)))), 3, num_segments=30)

        self.fx.draw()
        arcade.draw_texture_rect(self.scan, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_vignette()

        if not self.show_card:
            if self.round_num == 2 and t > T_BOLT + 0.3:
                self.round_note.draw()
            elif self.handicap and t > T_BOLT + 0.3:
                self.note.draw()

        # How to Play Card Overlay
        if self.show_card:
            self._draw_card()

        # fade in / white flash / fade out
        if t < T_FADE_IN:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(255 * (1 - t / T_FADE_IN))))
        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (255, 255, 255, int(235 * min(1.0, self.flash))))
        if self.leaving:
            a = min(1.0, self.fade_out_t / 0.45)
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(255 * a)))

    def _draw_card(self):
        """Draws Part-3 style modal instruction card with pop-in tween and animated button."""
        k = ease_back(self.card_pop) if self.card_pop < 1.0 else 1.0
        if k <= 0.02:
            return

        cfg = self.cfg
        w, h = cfg["card_w"], cfg["card_h"]
        cx, cy = W / 2, H / 2 + 35

        # 1. Darken background
        arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(160 * min(1.0, self.card_pop * 1.5))))

        # 2. Main cream card container with thick dark border (Part 3 signature)
        cw, ch = w * k, h * k
        _outlined_rounded_rect(cx, cy, cw, ch, 34, fill=(255, 250, 232), edge=(20, 16, 24), ow=8)

        if k < 0.85:
            return

        # 3. Red header banner
        banner_h = 84
        arcade.draw_lbwh_rectangle_filled(cx - w / 2 + 8, cy + h / 2 - banner_h - 10, w - 16, banner_h, (218, 41, 28))
        self.txt_card_title.draw()

        # 4. Intro subtitle
        self.txt_card_intro.draw()

        # 5. Control rows
        for ry, badge_x, b_txt, tag_txt, desc_txt, badge_col in self.row_texts:
            # Badge pill
            _outlined_rounded_rect(badge_x, ry, 230, 42, 21, fill=badge_col, edge=(20, 16, 24), ow=3)
            b_txt.draw()
            tag_txt.draw()
            desc_txt.draw()

        # 6. Bottom rule note
        self.txt_card_rule.draw()

        # 7. Bobbing Start button pill below the card
        bob = math.sin(self.card_t * 5.0) * 5.0
        by = cy - h / 2 - 56 + bob
        _outlined_rounded_rect(cx, by, 640, 66, 30, fill=(255, 214, 60), edge=(20, 16, 24), ow=6)
        self.txt_card_go.y = by
        self.txt_card_go.draw()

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
