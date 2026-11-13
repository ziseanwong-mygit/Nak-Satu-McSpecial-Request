"""HUD: Hype meter (Jayvee's stomach), Stars, order-ticket rail, employee ID card + STAFF badge.

Reads part3.state.S. Displayed numbers are tweened + spring-popped so nothing changes
instantly (Quality Bar 6).

Wow pass 2: the Hype meter REACTS. When S.hype changes, a "+6 HYPE" number flies from where it
was earned (hud.hype_from(x, y), optional) into the bar; when it lands the bar bounces on a
spring, sparkles, and eases to the new value. The fill colour follows a ramp (green -> gold ->
red) and a mood word names the tier. The ID card slams in spinning and then shrinks into a
small STAFF badge that stays on the HUD.
"""
import math
import random
import arcade
from .. import config as C
from ..state import S
from .assets import get_assets
from .draw import TextCache, outlined_rounded_rect, rounded_rect, rotated_rect, star_points
from .tween import Spring, TweenManager, Value, lerp, clamp, out_cubic, in_cubic, in_out_cubic

INK = (20, 16, 24)


def ramp(stops, f):
    """Colour at fraction f on a list of (position, rgb) stops (linear blend between neighbours)."""
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if f <= p1:
            k = clamp((f - p0) / max(1e-6, p1 - p0))
            return tuple(int(lerp(a, b, k)) for a, b in zip(c0, c1))
    return stops[-1][1]


def mood_of(hype):
    word = C.W2_HYPE_TIERS[0][1]
    for start, name in C.W2_HYPE_TIERS:
        if hype >= start:
            word = name
    return word


class Hud:
    def __init__(self):
        self.tw = TweenManager()
        self.hype_disp = Value(S.hype)
        self._hype_target = S.hype
        self.hype_pop = Spring(0.0, 0.0, 300, 12)       # stomach icon
        self.bar_bounce = Spring(0.0, 0.0, 260, 9)      # whole bar: squash and stretch
        self.mood = mood_of(S.hype)
        self.mood_pop = Spring(0.0, 0.0, 300, 12)
        self.flash = Value(0.0)                         # white (gain) flash over the bar, 1 -> 0
        self.loss = Value(0.0)                          # red flash + shake when hype drops
        self.flyers: list[dict] = []                    # "+6 HYPE" numbers on their way to the bar
        self.sparks: list[list] = []                    # [x, y, vx, vy, life]
        self._from = None                               # where the next hype change was earned (screen x, y)
        self.star_pop = Spring(0.0, 0.0, 300, 12)
        self.star_spin = Value(0.0)                     # 1 -> 0: the newest star spins in
        self._stars_seen = S.total_stars
        self.show_hype = True
        self.show_stars = True
        self.tickets: list[dict] = []        # {"name", "left", "total"}
        # employee ID card (S2): falls in spinning, HITS, holds, then shrinks into the STAFF badge
        self.card_visible = False
        self.card_t = 0.0
        self.card_wobble = Spring(0.0, 0.0, 240, 7)
        self.card_hit = False
        self.badge = False
        self.badge_pop = Spring(0.0, 0.0, 300, 12)
        self.text = TextCache()
        self.t = 0.0
        self.header = None                  # (small, title, goal) of the current scene, set by Scene.on_show_view
        self.header_on = True               # the scene wants the header (not on Game Over / opening)

    def set_header(self, n):
        """Scene n's header like the teammates' OutsideScene: "SCENE 3 · PART n OF 6", title, objective."""
        if n not in C.W2_CHAPTERS:
            self.header = None
            return
        from ..scenes.kitchen import script                 # cached dialogue.json (text lives there, rule 7)
        small, title = C.W2_CHAPTERS[n]
        self.header = (small, title, script().get("ui.objective", {}).get(str(n), ""))

    def _top(self):
        """How far the Hype meter / stars / badge move down to make room for the header."""
        return C.HUD_TOP_OFFSET if (C.HEADER and self.header and self.header_on) else 0

    # ---- commands ----
    def hype_from(self, x, y):
        """Optional: call just before S.add_hype() so the "+N HYPE" number starts at (x, y) on screen."""
        self._from = (x, y)

    def slam_id_card(self):
        self.card_visible, self.card_t, self.card_hit = True, 0.0, False

    def add_ticket(self, name, seconds):
        self.tickets.append({"name": name, "left": seconds, "total": seconds})

    # ---- per frame ----
    def update(self, dt):
        self.t += dt
        self.tw.update(dt)
        if abs(S.hype - self._hype_target) > 0.01:      # state changed -> send a number flying to the bar
            self._launch(S.hype - self._hype_target)
            self._hype_target = S.hype
        self._update_flyers(dt)
        if S.total_stars != self._stars_seen:
            self.star_pop.kick(8)
            self.star_spin.v = 1.0
            self.tw.to(self.star_spin, "v", 0.0, 0.6, "out_cubic")
            self._stars_seen = S.total_stars
        for sp in (self.hype_pop, self.bar_bounce, self.mood_pop, self.star_pop, self.card_wobble, self.badge_pop):
            sp.update(dt)
        for s in self.sparks:
            s[3] -= 900 * dt
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]
        for tk in self.tickets:
            tk["left"] -= dt
        self.tickets = [t for t in self.tickets if t["left"] > -1.5]
        if self.card_visible:
            self._update_card(dt)

    # ---- hype: flying number -> landing ----
    def _bar_tip(self):
        m = C.HUD_MARGIN
        frac = clamp(self.hype_disp.v / C.HYPE_MAX)
        return m + 84 + C.HYPE_BAR_W * frac, C.H - m - 40 - self._top()

    def _launch(self, delta):
        if abs(delta) < 1:                              # tiny drips (e.g. +0.5 per ingredient): just ease the bar
            self._from = None
            self.tw.to(self.hype_disp, "v", S.hype, 0.4, "out_cubic")
            return
        tip = self._bar_tip()
        start = self._from or (tip[0] + 60, tip[1] - 170)
        self._from = None
        self.flyers.append(dict(delta=delta, t=0.0, x0=start[0], y0=start[1], value=S.hype))

    def _update_flyers(self, dt):
        for f in self.flyers:
            f["t"] += dt / C.W2_HYPE_FLY_S
            if f["t"] >= 1.0:
                self._land(f)
        self.flyers = [f for f in self.flyers if f["t"] < 1.0]

    def _land(self, f):
        """The number reached the bar: ease the fill, bounce the bar, flash, sparkle, maybe a new mood word."""
        gain = f["delta"] > 0
        self.tw.to(self.hype_disp, "v", f["value"], 0.6, "out_back")
        self.hype_pop.kick(6 if gain else -6)
        self.bar_bounce.kick(clamp(abs(f["delta"]) * C.W2_HYPE_KICK, 6, 30) * (1 if gain else -1))
        fl = self.flash if gain else self.loss
        fl.v = 1.0
        self.tw.to(fl, "v", 0.0, 0.5, "out_cubic")
        if gain:
            x, y = self._bar_tip()
            for _ in range(C.W2_HYPE_SPARKS):
                a = random.uniform(0, math.tau)
                v = random.uniform(120, 420)
                self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v + 120, random.uniform(0.3, 0.7)])
        word = mood_of(f["value"])
        if word != self.mood:
            self.mood = word
            self.mood_pop.kick(9)

    # ---- ID card timeline ----
    def _update_card(self, dt):
        self.card_t += dt
        if not self.card_hit and self.card_t >= C.W2_IDCARD_FALL:
            self.card_hit = True
            self.card_wobble.kick(160)                  # degrees/s: the card rocks after the hit
        if self.card_t >= C.W2_IDCARD_FALL + C.ID_CARD_HOLD + C.W2_IDCARD_FLY:
            self.card_visible = False
            self.show_badge()

    def show_badge(self):
        if not self.badge:
            self.badge = True
            self.badge_pop.kick(10)

    def _card_pose(self):
        """(x, y, scale, angle) of the card for the current time: fall, rest, fly to the badge."""
        t = self.card_t
        cx, cy = C.W2_IDCARD_POS
        if t < C.W2_IDCARD_FALL:
            k = in_cubic(t / C.W2_IDCARD_FALL)          # accelerates into the hit
            return cx, lerp(C.H + 420, cy, k), lerp(1.7, 1.0, k), lerp(C.W2_IDCARD_SPIN, C.W2_IDCARD_TILT, k)
        rest = C.W2_IDCARD_FALL + C.ID_CARD_HOLD
        if t < rest:
            k = t - C.W2_IDCARD_FALL
            squash = 1.0 + 0.08 * math.exp(-k * 10) * math.cos(k * 30)
            return cx, cy, squash, C.W2_IDCARD_TILT + self.card_wobble.value
        k = in_out_cubic(clamp((t - rest) / C.W2_IDCARD_FLY))
        bx, by = C.W2_BADGE_POS
        return lerp(cx, bx, k), lerp(cy, by, k) + math.sin(k * math.pi) * 120, lerp(1.0, C.W2_BADGE_SCALE, k), lerp(C.W2_IDCARD_TILT, 0, k)

    # ---- draw (screen space) ----
    def draw(self):
        m = C.HUD_MARGIN
        top = self._top()
        if top:
            from . import teamui
            small, title, goal = self.header
            teamui.draw_header(self.text, small, title, "OBJECTIVE", goal)
        if self.show_hype:
            self._draw_hype(m, C.H - m - 56 - top)
            if self.badge:
                self._draw_badge()
        if self.show_stars:
            self._draw_stars(C.W - m - 3 * 70, C.H - m - 36 - top)
        self._draw_tickets()
        if self.card_visible:
            self._draw_card()
        self._draw_flyers()

    def _draw_hype(self, x, y):
        frac = clamp(self.hype_disp.v / C.HYPE_MAX)
        hot = frac >= C.W2_HYPE_HOT
        x += math.sin(self.t * 70) * 8 * self.loss.v                 # shake on a loss
        w, h = C.HYPE_BAR_W, C.HYPE_BAR_H
        # stomach icon: a bean that jiggles, faster when hype is high
        jig = math.sin(self.t * (6 + 14 * frac)) * (2 + 4 * frac)
        sc = 1 + self.hype_pop.value * 0.05
        arcade.draw_ellipse_filled(x + 34, y + 20 + jig * 0.3, 70 * sc, 56 * sc, (30, 20, 20))
        arcade.draw_ellipse_filled(x + 34, y + 20 + jig * 0.3, 62 * sc, 48 * sc, (255, 150, 160))
        arcade.draw_arc_filled(x + 34, y + 20 + jig * 0.3, 30, 20, (230, 90, 110), 200, 340)
        self.text.draw("hype_l", "HYPE", x + 84, y + 46, 18, C.GOLD, font_name=C.FONT_BOLD)
        # mood word: pops when the tier changes
        ms = max(12, int((18 + self.mood_pop.value * 1.2) / 2) * 2)
        self.text.draw(f"mood@{ms}", self.mood, x + 176, y + 46 - (ms - 18) / 2, ms,
                       (255, 110, 90) if hot else C.WHITE, font_name=C.FONT_BOLD)
        # the bar: squash and stretch around its left end (area stays about the same)
        b = self.bar_bounce.value * 0.012
        pulse = 0.04 * math.sin(self.t * 9) if hot else 0.0
        sx, sy = 1 + b, 1 - b * 1.6 + pulse
        bw, bh = w * sx, h * sy
        bx, by = x + 84, y + 16
        outlined_rounded_rect(bx + bw / 2, by, bw, bh, 12, (60, 40, 40), INK, 4)
        if frac > 0:
            col = ramp(C.W2_HYPE_COLORS, frac)
            fw = max(bh, bw * frac)
            rounded_rect(bx + fw / 2, by, fw - 4, bh - 6, 10, col)
            rounded_rect(bx + fw / 2, by + bh * 0.18, fw - 14, bh * 0.2, 4, (255, 255, 255, 70))      # glossy top stripe
            g = (self.t % C.W2_HYPE_GLOSS_EVERY) / 0.6                                              # shine sweep
            if g < 1.0 and fw > 50:
                gx = bx + 20 + (fw - 40) * g
                arcade.draw_polygon_filled([(gx - 10, by - bh / 2 + 4), (gx + 8, by - bh / 2 + 4),
                                            (gx + 22, by + bh / 2 - 4), (gx + 4, by + bh / 2 - 4)], (255, 255, 255, 120))
            arcade.draw_circle_filled(bx + fw - 4, by, 5 + 2 * math.sin(self.t * 8), (255, 255, 255, 200))   # bright tip
        for fl, c in ((self.flash, (255, 255, 255)), (self.loss, (255, 40, 40))):
            if fl.v > 0.01:
                rounded_rect(bx + bw / 2, by, bw + 8, bh + 8, 14, (*c, int(170 * fl.v)))
        for s in self.sparks:
            arcade.draw_polygon_filled(star_points(s[0], s[1], 9 * min(1, s[4] * 3), None, 4, self.t * 300), (255, 240, 150, 255))

    def _draw_flyers(self):
        tip = self._bar_tip()
        for i, f in enumerate(self.flyers):
            k = out_cubic(f["t"])
            x = lerp(f["x0"], tip[0], k)
            y = lerp(f["y0"], tip[1], k) + math.sin(f["t"] * math.pi) * 90         # a little arc
            pop = min(1.0, f["t"] * 6)
            size = max(12, int(lerp(44, 26, k) * pop / 4) * 4)
            gain = f["delta"] > 0
            label = f"{'+' if gain else '-'}{abs(f['delta']):.0f} HYPE"
            col = (255, 230, 90) if gain else (255, 90, 80)
            self.text.draw(f"fly{i}s@{size}", label, x + 3, y - 3, size, INK, anchor_x="center", font_name=C.FONT_BOLD)
            self.text.draw(f"fly{i}{gain}@{size}", label, x, y, size, col, anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_stars(self, x, y):
        n = S.total_stars
        for i in range(3):
            got = i < n
            newest = got and i == min(n, 3) - 1
            r = 30 + (self.star_pop.value * 8 if got else 0)
            rot = 90 + (self.star_spin.v * 360 if newest else 0)
            arcade.draw_polygon_filled(star_points(x + i * 70, y, r + 3, rot=rot), (30, 20, 10))
            arcade.draw_polygon_filled(star_points(x + i * 70, y, r, rot=rot), C.GOLD if got else (90, 80, 90))

    def _draw_tickets(self):
        for i, tk in enumerate(self.tickets):
            x = 160 + i * 190
            y = C.H - 150
            frac = max(0.0, tk["left"] / tk["total"])
            late = tk["left"] < 0
            sway = math.sin(self.t * 3 + i) * (1 if frac > 0.3 else 3)
            outlined_rounded_rect(x, y + sway, 170, 120, 10, (255, 252, 235) if not late else (255, 160, 150), INK, 4)
            self.text.draw(f"tk{i}", tk["name"], x, y + 30 + sway, 20, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
            arcade.draw_lbwh_rectangle_filled(x - 70, y - 38 + sway, 140 * frac, 14, (80, 200, 100) if frac > 0.3 else C.RED)

    # ---- employee ID card: every part is placed relative to the card centre, then rotated with it ----
    def _draw_card(self):
        x, y, sc, ang = self._card_pose()
        w, h = C.W2_IDCARD_SIZE[0] * sc, C.W2_IDCARD_SIZE[1] * sc
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

        def at(ox, oy):                                  # card-local offset (unscaled px) -> screen
            ox, oy = ox * sc, oy * sc
            return x + ox * ca - oy * sa, y + ox * sa + oy * ca

        since_hit = self.card_t - C.W2_IDCARD_FALL
        if 0 <= since_hit < 0.5:                         # dust ring + white flash at the moment of the hit
            k = since_hit / 0.5
            arcade.draw_circle_outline(x, y, 200 + 500 * out_cubic(k), (255, 255, 255, int(200 * (1 - k))), 14 * (1 - k) + 2, num_segments=48)
            if since_hit < 0.12:
                arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (255, 255, 255, int(150 * (1 - since_hit / 0.12))))
        if since_hit < C.ID_CARD_HOLD:                   # lanyard strap up to the top of the screen
            hx, hy = at(0, C.W2_IDCARD_SIZE[1] / 2 - 16)
            arcade.draw_line(hx - 18 * sc, hy, x - 60, C.H + 10, (200, 40, 40), 12 * sc)
            arcade.draw_line(hx + 18 * sc, hy, x + 60, C.H + 10, (160, 30, 30), 12 * sc)
        rotated_rect(x + 10 * sc, y - 12 * sc, w, h, ang, (0, 0, 0, 90))                 # shadow
        rotated_rect(x, y, w + 14 * sc, h + 14 * sc, ang, INK)
        rotated_rect(x, y, w, h, ang, (250, 250, 240))
        rotated_rect(*at(0, 122), w, 76 * sc, ang, C.RED)                                # header band
        rotated_rect(*at(0, 150), 70 * sc, 14 * sc, ang, INK)                            # lanyard slot
        self._card_text("card_h", "EMPLOYEE FOR A DAY", at(0, 112), 30 * sc, C.WHITE, ang)
        rotated_rect(*at(-170, -42), 170 * sc, 214 * sc, ang, INK)                       # photo frame
        rotated_rect(*at(-170, -42), 158 * sc, 202 * sc, ang, (170, 215, 245))
        photo = get_assets().texture(C.W2_IDCARD_PHOTO, (300, 420))
        ph = 196 * sc
        px, py = at(-170, -45)
        arcade.draw_texture_rect(photo, arcade.XYWH(px, py, ph * photo.width / photo.height, ph), angle=-ang)
        self._card_text("card_n", "SEAN", at(95, 30), 56 * sc, INK, ang)
        self._card_text("card_r", "Kitchen crew  -  trainee", at(95, -22), 22 * sc, (90, 80, 90), ang)
        for i in range(22):                                                              # barcode
            bw = (2, 5, 3, 7, 2, 4)[i % 6] * sc
            rotated_rect(*at(-15 + i * 10.5, -100), bw, 54 * sc, ang, INK)
        if 0.15 < since_hit < 0.85:                      # hologram shine sweeping over the card
            k = (since_hit - 0.15) / 0.7
            rotated_rect(*at(lerp(-240, 240, k), 0), 46 * sc, h * 0.98, ang - 14, (255, 255, 255, int(120 * math.sin(k * math.pi))))

    def _card_text(self, key, text, pos, size, color, ang):
        size = max(8, int(size / 2) * 2)
        t = self.text.get(f"{key}@{size}", text, size, color, anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)
        t.x, t.y = pos
        t.rotation = -ang                                # arcade.Text turns clockwise, our angles are counter-clockwise
        t.draw()

    def _draw_badge(self):
        """What is left of the ID card: a small STAFF badge beside the Hype meter, gently swinging."""
        x, y = C.W2_BADGE_POS
        y -= self._top()
        sc = 1 + self.badge_pop.value * 0.04
        ang = math.sin(self.t * 1.7) * 4
        rotated_rect(x, y, 118 * sc, 74 * sc, ang, INK)
        rotated_rect(x, y, 108 * sc, 64 * sc, ang, (250, 250, 240))
        rotated_rect(x, y + 22 * sc, 108 * sc, 20 * sc, ang, C.RED)
        photo = get_assets().texture(C.W2_IDCARD_PHOTO, (300, 420))
        ph = 40 * sc
        arcade.draw_texture_rect(photo, arcade.XYWH(x - 34 * sc, y - 10 * sc, ph * photo.width / photo.height, ph), angle=-ang)
        t = self.text.get("badge", "STAFF", 16, INK, anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)
        t.x, t.y, t.rotation = x + 16 * sc, y - 10 * sc, -ang
        t.draw()
