"""HUD: Hype meter (Jayvee's stomach), Stars, order-ticket rail, ID-card slam.

Reads part3.state.S. Displayed numbers are tweened + spring-popped so nothing changes
instantly (Quality Bar 6).
"""
import math
import arcade
from .. import config as C
from ..state import S
from .draw import TextCache, outlined_rounded_rect, draw_star, alpha
from .tween import Spring, TweenManager, Value


class Hud:
    def __init__(self):
        self.tw = TweenManager()
        self.hype_disp = Value(S.hype)
        self._hype_target = S.hype
        self.hype_pop = Spring(0.0, 0.0, 300, 12)
        self.star_pop = Spring(0.0, 0.0, 300, 12)
        self._stars_seen = S.total_stars
        self.show_hype = True
        self.show_stars = True
        self.tickets: list[dict] = []        # {"name", "left", "total"}
        self.card_y = Value(C.H + 400)       # employee ID card (S2) slams in from above
        self.card_visible = False
        self.text = TextCache()
        self.t = 0.0

    # ---- commands ----
    def slam_id_card(self):
        self.card_visible = True
        self.card_y.v = C.H + 400
        self.tw.to(self.card_y, "v", C.H - 150, 0.55, "out_bounce")
        self.tw.after(0.55 + C.ID_CARD_HOLD, self._retract_card)

    def _retract_card(self):
        self.tw.to(self.card_y, "v", C.H + 400, 0.4, "in_back")

    def add_ticket(self, name, seconds):
        self.tickets.append({"name": name, "left": seconds, "total": seconds})

    # ---- per frame ----
    def update(self, dt):
        self.t += dt
        self.tw.update(dt)
        if abs(S.hype - self._hype_target) > 0.01:      # state changed -> ease bar + pop icon
            self.hype_pop.kick(6 if S.hype > self._hype_target else -6)
            self._hype_target = S.hype
            self.tw.to(self.hype_disp, "v", S.hype, 0.6, "out_back")
        if S.total_stars != self._stars_seen:
            self.star_pop.kick(8)
            self._stars_seen = S.total_stars
        self.hype_pop.update(dt)
        self.star_pop.update(dt)
        for tk in self.tickets:
            tk["left"] -= dt
        self.tickets = [t for t in self.tickets if t["left"] > -1.5]

    # ---- draw (screen space) ----
    def draw(self):
        m = C.HUD_MARGIN
        if self.show_hype:
            self._draw_hype(m, C.H - m - 56)
        if self.show_stars:
            self._draw_stars(C.W - m - 3 * 70, C.H - m - 36)
        self._draw_tickets()
        if self.card_visible:
            self._draw_card()

    def _draw_hype(self, x, y):
        frac = max(0.0, min(1.0, self.hype_disp.v / C.HYPE_MAX))
        w, h = C.HYPE_BAR_W, C.HYPE_BAR_H
        # stomach icon: a bean that jiggles, faster when hype is high
        jig = math.sin(self.t * (6 + 14 * frac)) * (2 + 4 * frac)
        sc = 1 + self.hype_pop.value * 0.05
        arcade.draw_ellipse_filled(x + 34, y + 20 + jig * 0.3, 70 * sc, 56 * sc, (30, 20, 20))
        arcade.draw_ellipse_filled(x + 34, y + 20 + jig * 0.3, 62 * sc, 48 * sc, (255, 150, 160))
        arcade.draw_arc_filled(x + 34, y + 20 + jig * 0.3, 30, 20, (230, 90, 110), 200, 340)
        self.text.draw("hype_l", "HYPE", x + 84, y + 46, 18, C.GOLD, bold=True, font_name=C.FONT)
        bx = x + 84
        outlined_rounded_rect(bx + w / 2, y + 16, w, h, 12, (60, 40, 40), (20, 16, 24), 4)
        if frac > 0:
            col = (255, int(200 - 120 * frac), 60) if frac < 0.8 else (255, 70, 60)
            fw = max(h, w * frac)
            outlined_rounded_rect(bx + fw / 2, y + 16, fw - 4, h - 6, 10, col, col, 0)

    def _draw_stars(self, x, y):
        n = S.total_stars
        for i in range(3):
            got = i < n
            r = 30 + (self.star_pop.value * 8 if got else 0)
            draw_star(x + i * 70, y, r, C.GOLD if got else (90, 80, 90))

    def _draw_tickets(self):
        for i, tk in enumerate(self.tickets):
            x = 160 + i * 190
            y = C.H - 150
            frac = max(0.0, tk["left"] / tk["total"])
            late = tk["left"] < 0
            sway = math.sin(self.t * 3 + i) * (1 if frac > 0.3 else 3)
            outlined_rounded_rect(x, y + sway, 170, 120, 10, (255, 252, 235) if not late else (255, 160, 150), (20, 16, 24), 4)
            self.text.draw(f"tk{i}", tk["name"], x, y + 30 + sway, 20, C.BLACK, anchor_x="center", font_name=C.FONT, bold=True)
            arcade.draw_lbwh_rectangle_filled(x - 70, y - 38 + sway, 140 * frac, 14, (80, 200, 100) if frac > 0.3 else C.RED)

    def _draw_card(self):
        x, y = C.W / 2, self.card_y.v
        outlined_rounded_rect(x, y, 440, 260, 22, (250, 250, 240), (20, 16, 24), 6)
        arcade.draw_lbwh_rectangle_filled(x - 220, y + 70, 440, 60, C.RED)
        self.text.draw("card_h", "EMPLOYEE FOR A DAY", x, y + 88, 28, C.WHITE, anchor_x="center", bold=True, font_name=C.FONT)
        arcade.draw_circle_filled(x - 130, y - 20, 62, (200, 200, 200))
        self.text.draw("card_n", "SEAN", x + 60, y - 28, 34, C.BLACK, anchor_x="center", bold=True, font_name=C.FONT)
