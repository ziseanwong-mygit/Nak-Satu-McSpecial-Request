"""
Scene 4 Fight Scene HUD & UI Renderer.

Handles:
  - Health bars (Sean & Jayvee) with textured frame & portraits
  - Super Meter & Stun Gauge
  - Round Timer
  - 16-bit Combo & Hype Streak badge
  - Controller / Keyboard hints plate
  - Lifting QTE & Exhaust prompts
  - Pop-in victory/round banners & blinds wipe
  - Custom 16-bit retro arcade mouse cursor
"""

import math
import os
import random

import arcade
import numpy as np
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from ..common import img, ease_back, S4_DIR
from .config import (
    W, H, FIGHT_SECONDS, METER_MAX, EXHAUST_DUR, LIFT_TIME,
    SEAN_X, GROUND_Y, INTRO, PLAY, INTERMISSION, ULT, LOSE
)


class FightHUD:
    def __init__(self, s_fight_0, j_0):
        self.hud_tex = img("hud_healthbar")
        self._calc_bar_geometry()
        self.portraits = {
            "sean": self._make_portrait(s_fight_0),
            "jayvee": self._make_portrait(j_0),
        }
        self.b_round = img("banner_round1")
        self.b_ko = img("banner_ko")
        self.b_max = img("banner_max")
        self.b_slam = img("banner_slam")

        self.timer_txt = arcade.Text("60", W / 2, H - 112, ui.WHITE, font_size=58, font_name=FONT_BOLD,
                                     anchor_x="center", anchor_y="center")
        self.timer_lbl = arcade.Text("TIME", W / 2, H - 62, ui.GOLD, font_size=20, font_name=FONT_BOLD,
                                     anchor_x="center", anchor_y="center")
        self.name_sean = arcade.Text("SEAN", 190, H - 172, ui.WHITE, font_size=24, anchor_y="center", font_name=FONT_BOLD)
        self.name_jay = arcade.Text("JAYVEE", W - 190, H - 172, ui.WHITE, font_size=24, anchor_y="center", font_name=FONT_BOLD,
                                    anchor_x="right")
        self.meter_lbl = arcade.Text("SUPER METER", 648, H - 213, ui.GOLD, font_size=19, font_name=FONT_BOLD,
                                     anchor_y="center")
        self.stun_lbl = arcade.Text("STUN GAUGE", W - 648, H - 213, (255, 100, 90), font_size=19, font_name=FONT_BOLD,
                                    anchor_y="center", anchor_x="right")
        self.note_txt = arcade.Text("The nugget is gone!  Sean starts with less health.", W / 2, H - 290,
                                    (255, 214, 140), font_size=24, font_name=FONT_BOLD, anchor_x="center",
                                    anchor_y="center")
        self.over_txt = arcade.Text("TIME UP!", W / 2, H / 2 + 40, (255, 90, 70), font_size=110, font_name=FONT_BOLD,
                                    anchor_x="center", anchor_y="center")

        self.hints = [
            (["W"], "High"),
            (["D"], "Mid"),
            (["S"], "Low"),
            (["F"], "Bash / Pummel"),
            (["Space"], "Super")
        ]
        self.hint_txt = [arcade.Text(c, 0, 0, ui.MUTED, font_size=20, font_name=FONT, anchor_y="center")
                         for _, c in self.hints]

    def _calc_bar_geometry(self):
        """Finds where the red bar sits inside hud_healthbar.png (the heart is on the left of it)."""
        a = np.asarray(Image.open(os.path.join(S4_DIR, "hud_healthbar.png")).convert("RGBA"))
        hh, ww = a.shape[:2]
        row = a[hh // 2]
        red = np.where((row[:, 0] > 180) & (row[:, 1] < 90) & (row[:, 3] > 200))[0]
        gaps = np.where(np.diff(red) > 3)[0]
        x0 = int(red[gaps[0] + 1]) if len(gaps) else int(red.min())
        x1 = int(red.max())
        col = a[:, (x0 + x1) // 2]
        ys = np.where((col[:, 0] > 180) & (col[:, 1] < 90) & (col[:, 3] > 200))[0]
        self.bar_x0, self.bar_x1 = x0, x1 + 1
        self.bar_y0, self.bar_y1 = int(ys.min()), int(ys.max()) + 1

    @staticmethod
    def _make_portrait(im):
        pil = Image.open(os.path.join(S4_DIR, im.name + ".png")).convert("RGBA")
        bb = pil.getbbox()
        head = pil.crop((bb[0], bb[1], bb[2], bb[1] + int((bb[3] - bb[1]) * 0.42)))
        side = max(head.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(head, ((side - head.width) // 2, 0))
        return arcade.Texture(sq)

    def draw_bar(self, x, y, s, frac, mirror: bool):
        """hud_healthbar.png at (x, y) = lower-left; the empty part is blacked out from the outer end."""
        tex = self.hud_tex.tex_flip if mirror else self.hud_tex.tex
        hw, hh = self.hud_tex.w * s, self.hud_tex.h * s
        arcade.draw_texture_rect(tex, arcade.rect.LBWH(x, y, hw, hh))
        x0, x1 = self.bar_x0, self.bar_x1
        if mirror:
            x0, x1 = self.hud_tex.w - self.bar_x1, self.hud_tex.w - self.bar_x0
        bw = (x1 - x0) * s
        yb = y + (self.hud_tex.h - self.bar_y1) * s
        bh = (self.bar_y1 - self.bar_y0) * s
        empty = bw * (1 - max(0.0, min(1.0, frac)))
        if empty > 0.5:
            if mirror:
                arcade.draw_lbwh_rectangle_filled(x + x0 * s, yb, empty, bh, (38, 14, 18, 255))
            else:
                arcade.draw_lbwh_rectangle_filled(x + x1 * s - empty, yb, empty, bh, (38, 14, 18, 255))

    def draw(self, view):
        s = 0.95
        # Portraits
        for who, cx in (("sean", 112), ("jayvee", W - 112)):
            arcade.draw_circle_filled(cx, H - 112, 62, (18, 22, 40, 255))
            arcade.draw_texture_rect(self.portraits[who], arcade.rect.XYWH(cx, H - 112, 104, 104))
            arcade.draw_circle_outline(cx, H - 112, 62, ui.GOLD, 4)

        # Health bars
        bar_w = self.hud_tex.w * s
        self.draw_bar(190, H - 150, s, view.sean_hp / 100.0, False)
        self.draw_bar(W - 190 - bar_w, H - 150, s, view.jay_hp / 100.0, True)

        # Names
        for t in (self.name_sean, self.name_jay):
            tx = t.x if t.anchor_x == "left" else t.x - t.content_width
            ui.draw_panel(tx - 14, t.y - 21, t.content_width + 28, 42, radius=21, top=(10, 12, 24, 215),
                          bottom=(10, 12, 24, 215), shadow=False, pad=2)
            t.draw()

        # Super Meter
        mx, my, mw, mh = 232, H - 226, 392, 22
        arcade.draw_lbwh_rectangle_filled(mx - 3, my - 3, mw + 6, mh + 6, (10, 10, 20, 235))
        frac = view.meter / METER_MAX
        if frac > 0:
            top, bot = ((255, 250, 190, 255), (255, 214, 60, 255)) if view.ready and int(view.t * 8) % 2 == 0 \
                else ((255, 214, 70, 255), (240, 128, 24, 255))
            ui.draw_gradient(mx, my, mw * frac, mh, top, bot)
        arcade.draw_lbwh_rectangle_outline(mx - 3, my - 3, mw + 6, mh + 6, (255, 255, 255, 120), 2)
        bolt = [(196, H - 208), (222, H - 208), (210, H - 218), (230, H - 218), (190, H - 240), (200, H - 222),
                (184, H - 222)]
        arcade.draw_polygon_filled(bolt, (255, 214, 60, 255))
        ui.draw_panel(self.meter_lbl.x - 14, self.meter_lbl.y - 21, self.meter_lbl.content_width + 28, 42, radius=21,
                      top=(10, 12, 24, 215), bottom=(10, 12, 24, 215), shadow=False, pad=2)
        self.meter_lbl.draw()

        # Jayvee Stun Gauge (symmetrical on right)
        jx = W - 232 - mw
        if view.round >= 2:
            arcade.draw_lbwh_rectangle_filled(jx - 3, my - 3, mw + 6, mh + 6, (10, 10, 20, 235))
            arcade.draw_lbwh_rectangle_outline(jx - 3, my - 3, mw + 6, mh + 6, (255, 255, 255, 120), 2)
            gap = 6
            seg_w = (mw - 2 * gap) / 3
            for i in range(3):
                sx = jx + i * (seg_w + gap)
                if i < view.jay_heavy_hits:
                    if view.jay_exhaust > 0:
                        s_top, s_bot = ((255, 240, 160, 255), (255, 80, 40, 255)) if int(view.t * 8) % 2 == 0 \
                            else ((255, 100, 60, 255), (200, 30, 30, 255))
                    else:
                        s_top, s_bot = (255, 110, 80, 255), (210, 35, 30, 255)
                    ui.draw_gradient(sx, my, seg_w, mh, s_top, s_bot)
                else:
                    arcade.draw_lbwh_rectangle_filled(sx, my, seg_w, mh, (32, 16, 22, 210))
                arcade.draw_lbwh_rectangle_outline(sx, my, seg_w, mh, (255, 255, 255, 50), 1)

            star_cx, star_cy = W - 196, H - 215
            s_pts = [(star_cx, star_cy + 14), (star_cx + 4, star_cy + 4), (star_cx + 14, star_cy),
                     (star_cx + 4, star_cy - 4), (star_cx, star_cy - 14), (star_cx - 4, star_cy - 4),
                     (star_cx - 14, star_cy), (star_cx - 4, star_cy + 4)]
            arcade.draw_polygon_filled(s_pts, (255, 90, 80, 255))
            arcade.draw_polygon_outline(s_pts, (255, 220, 200, 200), 1.5)

            tx = self.stun_lbl.x - self.stun_lbl.content_width
            ui.draw_panel(tx - 14, self.stun_lbl.y - 21, self.stun_lbl.content_width + 28, 42, radius=21,
                          top=(10, 12, 24, 215), bottom=(10, 12, 24, 215), shadow=False, pad=2)
            self.stun_lbl.draw()
        else:
            ui.draw_retro_plate(jx + mw / 2, my + mh / 2, mw, mh + 14, (255, 214, 60), cut=8)
            ui.draw_pixel_text("ROUND 1", jx + mw / 2, my + mh / 2, pal_name="gold", scale=2)

        # Round Timer
        ui.draw_pill(W / 2, H - 100, 200, 110, (24, 28, 48, 240), (10, 12, 24, 240), border=ui.GOLD + (255,), border_w=3)
        secs = max(0, math.ceil(view.time_left))
        self.timer_txt.text = str(secs)
        low = secs <= 10 and view.state == PLAY
        self.timer_txt.color = (255, 80, 64) if low and int(view.t * 4) % 2 == 0 else ui.WHITE
        self.timer_lbl.draw()
        self.timer_txt.draw()

        if view.handicap and view.state in (INTRO, PLAY) and view.t < 4.5:
            self.note_txt.draw()

        self._draw_combo(view)
        self._draw_hints()

    def _draw_combo(self, view):
        if view.combo < 2 and view.combo_break_t <= 0:
            return

        cx, cy = 240, H - 280
        if view.combo_break_t > 0:
            prog = 1.0 - view.combo_break_t / 0.8
            alpha = int(255 * (1.0 - prog))
            ui.draw_retro_plate(cx, cy, 230, 48, (255, 70, 60, alpha), cut=6)
            ui.draw_pixel_text("COMBO BREAK!", cx, cy, pal_name="red", scale=2)
            return

        pop_scale = 1.0 + (ease_back(view.combo_pop / 0.25) * 0.35 if view.combo_pop > 0 else 0.0)
        if view.combo >= 10:
            tier_name, pal_name, border_col, mult_txt = "ON FIRE!", "fire", (255, 90, 40), "x2.0"
        elif view.combo >= 6:
            tier_name, pal_name, border_col, mult_txt = "GREAT!", "gold", (255, 214, 60), "x1.5"
        elif view.combo >= 3:
            tier_name, pal_name, border_col, mult_txt = "GOOD!", "cyan", (120, 220, 255), "x1.2"
        else:
            tier_name, pal_name, border_col, mult_txt = "STREAK", "white", (200, 210, 230), "x1.0"

        ui.draw_retro_plate(cx, cy, 236, 68, border_col, cut=8)
        num_scale = max(2, min(5, int(4 * pop_scale)))
        ui.draw_pixel_text(f"{view.combo}", cx - 62, cy, pal_name=pal_name, scale=num_scale)
        ui.draw_pixel_text("COMBO", cx + 28, cy + 14, pal_name="white", scale=2)
        ui.draw_pixel_text(f"{tier_name} {mult_txt}", cx + 28, cy - 12, pal_name=pal_name, scale=2)

    def _draw_hints(self):
        items, total = [], 0
        for (caps, _), txt in zip(self.hints, self.hint_txt):
            cap_w = sum(ui.key_cap(c, 44)[1] + 8 for c in caps)
            items.append((caps, txt, cap_w))
            total += cap_w + 12 + txt.content_width + 56
        total -= 56
        x = (W - total) / 2
        cy = 58
        ui.draw_panel(x - 40, cy - 38, total + 80, 76, radius=38, top=(18, 22, 38, 215), bottom=(10, 12, 24, 215),
                      border=(255, 255, 255, 40), border_w=1, pad=14)
        for caps, txt, cap_w in items:
            for c in caps:
                tex, cw = ui.key_cap(c, 44)
                arcade.draw_texture_rect(tex, arcade.rect.LBWH(x, cy - tex.height / 2 + 3, tex.width, tex.height))
                x += cw + 8
            x += 4
            txt.x, txt.y = x, cy
            txt.draw()
            x += txt.content_width + 56

    def draw_qte_hud(self, view):
        if view.jay_exhaust > 0 and view.state == PLAY and view.lift_qte is None:
            cx, cy = W / 2, H - 250
            t_left = max(0.0, view.jay_exhaust)
            t_frac = max(0.0, min(1.0, t_left / EXHAUST_DUR))
            ui.draw_retro_plate(cx, cy, 540, 115, (255, 80, 70), cut=10)
            ui.draw_pixel_text("JAYVEE EXHAUSTED!", cx, cy + 32, pal_name="red" if int(view.t * 6) % 2 == 0 else "gold", scale=3)
            sub_txt = "PRESS [SPACE] TO SLAM!" if view.ready else "MASH [F] TO PUMMEL!"
            sub_pal = "gold" if view.ready else "cyan"
            ui.draw_pixel_text(sub_txt, cx, cy + 6, pal_name=sub_pal, scale=2)

            bar_w, bar_h = 440, 14
            by = cy - 26
            arcade.draw_lbwh_rectangle_filled(cx - bar_w / 2 - 2, by - 2, bar_w + 4, bar_h + 4, (14, 12, 24, 240))
            f_col = (255, 90, 70) if t_frac > 0.3 else (255, 214, 60)
            arcade.draw_lbwh_rectangle_filled(cx - bar_w / 2, by, bar_w * t_frac, bar_h, f_col)
            arcade.draw_lbwh_rectangle_outline(cx - bar_w / 2 - 2, by - 2, bar_w + 4, bar_h + 4, (255, 255, 255, 120), 1)

        elif view.lift_qte is not None and view.state == PLAY:
            cx, cy = W / 2, H - 250
            prog = view.lift_qte["prog"]
            t_left = max(0.0, view.lift_qte["t"])
            ui.draw_retro_plate(cx, cy, 520, 115, (255, 214, 60), cut=10)
            ui.draw_pixel_text("SPAM [SPACE]!", cx, cy + 32, pal_name="fire", scale=3)
            ui.draw_pixel_text("LIFT THE CHAIR!", cx, cy + 6, pal_name="white", scale=2)

            meter_w, meter_h = 440, 22
            my = cy - 24
            arcade.draw_lbwh_rectangle_filled(cx - meter_w / 2 - 3, my - 3, meter_w + 6, meter_h + 6, (14, 12, 26, 240))
            num_segs = 10
            gap = 3
            seg_w = (meter_w - (num_segs - 1) * gap) / num_segs
            filled_segs = int(prog * num_segs + 0.001)

            for i in range(num_segs):
                sx = cx - meter_w / 2 + i * (seg_w + gap)
                if i < filled_segs:
                    scol = (120, 220, 255) if i < 4 else ((255, 220, 60) if i < 7 else (255, 80, 40))
                    arcade.draw_lbwh_rectangle_filled(sx, my, seg_w, meter_h, scol)
                else:
                    arcade.draw_lbwh_rectangle_filled(sx, my, seg_w, meter_h, (35, 30, 45, 200))
            arcade.draw_lbwh_rectangle_outline(cx - meter_w / 2 - 3, my - 3, meter_w + 6, meter_h + 6, (255, 255, 255, 120), 1)

            t_frac = max(0.0, min(1.0, t_left / LIFT_TIME))
            ty = my - 14
            arcade.draw_lbwh_rectangle_filled(cx - meter_w / 2, ty, meter_w * t_frac, 6, (255, 80, 70, 220))

        elif view.round == 1 and view.ready and view.state == PLAY and view.lift_qte is None:
            cx, cy = W / 2, H - 250
            pulse = 1.0 + 0.05 * math.sin(view.t * 12)
            ui.draw_retro_plate(cx, cy, 520 * pulse, 85 * pulse, (255, 214, 60), cut=10)
            ui.draw_pixel_text("SUPER READY!", cx, cy + 16, pal_name="gold", scale=3)
            ui.draw_pixel_text("PRESS [SPACE] TO SLAM!", cx, cy - 14, pal_name="white", scale=2)

        elif view.sean_exhaust > 0 and view.state == PLAY:
            cx, cy = SEAN_X + 20, GROUND_Y + 490
            ui.draw_retro_plate(cx, cy, 210, 44, (255, 70, 60), cut=6)
            ui.draw_pixel_text("EXHAUSTED!", cx, cy, pal_name="red", scale=2)

    def _pop(self, im, cx, cy, t, width, hold=0.9, out=0.35):
        if t < 0:
            return
        sc = width / im.w * (ease_back(t / 0.28) if t < 0.28 else 1.0)
        alpha = 255 * (1.0 - max(0.0, (t - hold) / out))
        if alpha > 0 and sc > 0:
            im.draw_center(cx, cy, sc, int(alpha))

    def draw_banners(self, view):
        if view.state == INTRO:
            if view.round == 1:
                self._pop(self.b_round, W / 2, H / 2 + 90, view.state_t - 0.5, 800, hold=1.7, out=0.4)
            else:
                p = max(0.0, view.state_t - 0.3)
                sc = ease_back(min(1.0, p / 0.28)) if p < 0.28 else 1.0
                alpha = 255 * (1.0 - max(0.0, (p - 1.5) / 0.4))
                if alpha > 0 and sc > 0:
                    ui.draw_retro_plate(W / 2, H / 2 + 90, 640 * sc, 130 * sc, (255, 60, 50, int(alpha)), cut=14)
                    ui.draw_pixel_text("FINAL ROUND!", W / 2, H / 2 + 106, pal_name="fire", scale=max(1, int(4 * sc)))
                    ui.draw_pixel_text("FIGHT!", W / 2, H / 2 + 70, pal_name="white", scale=max(1, int(3 * sc)))
        if view.state == INTERMISSION:
            p = min(1.0, view.state_t / 0.25)
            sc = ease_back(p)
            ui.draw_retro_plate(W / 2, H / 2 + 90, 600 * sc, 120 * sc, (255, 214, 60), cut=12)
            ui.draw_pixel_text("ROUND 1 WON!", W / 2, H / 2 + 90, pal_name="gold", scale=max(1, int(4 * sc)))
        if view.max_banner_t > 0:
            self._pop(self.b_max, SEAN_X + 470, GROUND_Y + 640, 1.2 - view.max_banner_t, 520, hold=0.8, out=0.4)
        if view.state == ULT:
            self._pop(self.b_slam, W / 2, H / 2 + 250, view.state_t - 0.1, 900, hold=0.75, out=0.25)
            if view.ultimate.ko_t is not None and view.ultimate.jay_fly is not None:
                self._pop(self.b_ko, W / 2, H / 2 - 10, view.state_t - view.ultimate.ko_t, 820, hold=1.6, out=0.3)
        if view.state == LOSE:
            if view.lose_kind == "hp":
                self._pop(self.b_ko, W / 2, H / 2 + 40, view.state_t, 900, hold=2.5)
            else:
                sc = ease_back(view.state_t / 0.3)
                self.over_txt.font_size = 110 * max(0.01, sc)
                self.over_txt.draw()

    def draw_wipe(self, view):
        if view.state != INTRO:
            return
        n = 12
        band = H / n
        for i in range(n):
            p = max(0.0, min(1.0, (view.state_t - 0.05 * i) / 0.45))
            h = band * (1 - p)
            if h > 0.5:
                arcade.draw_lbwh_rectangle_filled(0, i * band + (band - h) / 2, W, h, (8, 6, 16, 255))

    def draw_custom_cursor(self, view):
        if not view.mouse_visible or view.fade > 200:
            return
        mx, my = view.mouse_x, view.mouse_y

        sh_pts = [
            (mx + 3, my - 3), (mx + 25, my - 17), (mx + 16, my - 17),
            (mx + 22, my - 30), (mx + 16, my - 33), (mx + 10, my - 20), (mx + 3, my - 25)
        ]
        arcade.draw_polygon_filled(sh_pts, (0, 0, 0, 140))

        out_pts = [
            (mx, my), (mx + 22, my - 14), (mx + 13, my - 14),
            (mx + 19, my - 27), (mx + 13, my - 30), (mx + 7, my - 17), (mx, my - 22)
        ]
        arcade.draw_polygon_filled(out_pts, (16, 18, 32, 255))
        arcade.draw_polygon_outline(out_pts, (255, 255, 255, 180), 1.5)

        in_pts = [
            (mx + 2, my - 3), (mx + 18, my - 14), (mx + 11, my - 14),
            (mx + 17, my - 25), (mx + 13, my - 27), (mx + 8, my - 16), (mx + 2, my - 20)
        ]
        col = (255, 240, 140, 255) if view.bash_t > 0 else (255, 214, 60, 255)
        arcade.draw_polygon_filled(in_pts, col)
