"""FINALE - The Inspector's Verdict (alpha). Runs after S6, before the hand-off to the group's DiningView.

Beats (docs/12 section 4 + docs/16 Wow item 3):
  the finished Big Mac glows on the mat -> Jayvee: "I'm eating now!" -> drumroll ->
  GIANT CARTOON BITE: the burger flies to Jayvee's mouth, CHOMP x3 (hit-stop, shake, crumbs; the burger
  shrinks each bite) -> Jayvee laughs -> lights down, spotlight on Joshua: he is the SECRET FOOD INSPECTOR
  -> rating card slams in: stars per mini-game pop in one by one, Hype + burger quality, a grade,
  the APPROVED stamp -> confetti -> Space -> hand-off (flow.complete(7) -> DiningView).

State machine:  intro -> bite -> yum -> reveal -> card -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.tween import Value, Spring, clamp
from ..core.draw import outlined_rounded_rect, draw_star
from .counter import CounterScene
from .burger import Seated
from .kitchen import Actor
from .kitchen_stations import tex, draw_tex
from ..core.assets import get_assets
from .special import draw_pop_floaters


class FinaleScene(CounterScene):
    index = 7
    bg_color = (40, 34, 30)
    music_intensity = 0.2

    def __init__(self, flow, n=7):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.floaters: list[dict] = []
        full = tex("fg_table")
        self.fg = full.crop(0, 0, full.width, C.FIN_FG_CROP)
        self.cast = {n: Seated(n, x, y, s) for n, x, y, s in C.FIN_CAST}
        sx, sy, ss = C.FIN_SEAN
        self.sean = Actor("sean", sx, sy, ss)
        self.speaking_rigs = {"Xue Xian": self.cast["xuexian"], "Jayvee": self.cast["jayvee"],
                              "Joshua": self.cast["joshua"], "Sean": self.sean}
        # the burger: k = 0 on the mat -> 1 at Jayvee's mouth; size shrinks with every bite
        self.burger_k = Value(0.0)
        self.burger_size = Value(1.0)
        self.burger_sq = Spring(0.0, 0.0, 300, 9)
        self.bites = 0
        self.roll = None                             # drumroll loop voice during the reveal
        self.dark = Value(0.0)                       # spotlight on Joshua
        # rating card
        self.card_y = Value(C.H + 600)
        self.card_stars_shown = 0                    # how many stars have popped in so far
        self.card_info = Value(0.0)                  # hype/quality rows fade in
        self.stamp = Value(0.0)                      # 0 hidden -> 1 slammed
        self.can_continue = False

        self.particles.emitter("dust", C.CX, 700, 3, spread=(900, 300))
        self.audio.loop("crowd_background_noise", "amb", 0.35)
        self.audio.play_track(C.FIN_MUSIC, C.FIN_MUSIC_VOL)
        self.rig.push_in(1.03, 12.0, focus=(C.CX, C.CY - 60), ease="linear")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self.cast["jayvee"].pose = "hungry"
        self.sean.pose = "cheer"
        self.tweens.after(0.6, lambda: self.say_key("fin.intro", on_done=self._bite_start))

    def anchors(self):
        out = {}
        for name, actor in self.speaking_rigs.items():
            hx, hy = actor.head
            out[name] = (hx, min(hy, C.H - 330))
        return out

    # ================================================================ Jayvee's giant bite
    def _bite_start(self):
        self.state, self.state_t = "bite", 0.0
        self.sean.pose = "idle"
        self.audio.stop_track()
        self.audio.sfx("drumroll", 0.7)
        self.rig.push_in(1.18, 0.9, focus=(C.FIN_MOUTH[0] + 120, C.FIN_MOUTH[1] - 60))
        self.tweens.to(self.burger_k, "v", 1.0, 0.9, "in_out_cubic", on_done=self._chomp)

    def _chomp(self):
        """One bite: Jayvee's eat pose, CHOMP word, hit-stop + shake, crumbs; the burger gets smaller."""
        self.bites += 1
        self.cast["jayvee"].pose = "eat"
        self.cast["jayvee"].hop.kick(18)
        self.burger_sq.kick(-10)
        self.tweens.to(self.burger_size, "v", 1.0 - self.bites / C.FIN_BITES, 0.15, "out_back")
        self.audio.sfx("chomp_crunch", 1.0, speed=1.0 - 0.06 * self.bites)   # each bite sounds bigger
        self.audio.sfx("food_squish_sound", 0.7)
        self.audio.sfx("bonk", 0.4)
        self.hit_stop(0.09)
        self.rig.shake(0.5)
        mx, my = C.FIN_MOUTH
        self.particles.burst("crumb", mx + 60, my - 20, 26)
        self.floater(self.text_of("fin.chomp"), mx + 180 + self.bites * 40, my + 140 + self.bites * 30, C.GOLD, 70 + self.bites * 12)
        S.add_hype(4)
        if self.bites < C.FIN_BITES:
            self.tweens.after(C.FIN_BITE_GAP * 0.5, lambda: setattr(self.cast["jayvee"], "pose", "hungry"))
            self.tweens.after(C.FIN_BITE_GAP, self._chomp)
        else:
            self.tweens.after(0.6, self._yum)

    def _yum(self):
        self.state, self.state_t = "yum", 0.0
        self.cast["jayvee"].pose = "laugh"
        self.particles.burst("confetti", self.cast["jayvee"].x, 900, 50)
        self.audio.sfx("jingle_win", 0.6)
        self.rig.push_in(1.03, 0.8, focus=(C.CX, C.CY - 60))
        self.say_key("fin.yum", on_done=self._reveal)

    # ================================================================ Joshua: the secret inspector
    def _reveal(self):
        self.state, self.state_t = "reveal", 0.0
        self.roll = self.audio.loop("drumroll_loop", "sfx", C.FIN_ROLL_VOL)   # suspense: rolls until the reveal
        self.tweens.to(self.dark, "v", 1.0, 0.8)
        j = self.cast["joshua"]
        self.rig.push_in(1.15, 1.0, focus=(j.x, 560))
        self.tweens.after(1.2, self._reveal_pop)

    def _reveal_pop(self):
        j = self.cast["joshua"]
        j.pose = "inspector"
        j.hop.kick(20)
        self.cast["xuexian"].pose = "panic"
        self.audio.stop(self.roll, 0.05)
        self.audio.sfx("thunk", 1.0)
        self.audio.sfx("sting_reveal", 0.9)
        self.audio.sfx("crowd_ooh", 0.7)
        self.rig.shake(0.6)
        self.hit_stop(0.08)
        self.particles.burst("spark", j.x, 650, 40)
        self.floater(self.text_of("fin.reveal_word"), j.x, 900, C.GOLD, 64)
        self.say_key("fin.reveal", on_done=self._card)

    # ================================================================ rating card
    def _card(self):
        self.state, self.state_t = "card", 0.0
        self.tweens.to(self.dark, "v", 0.55, 0.5)
        self.rig.push_in(1.0, 0.6, focus=(C.CX, C.CY))
        self.audio.sfx("whoosh", 0.8)
        self.tweens.to(self.card_y, "v", C.FIN_CARD[1], 0.6, "out_bounce", on_done=self._pop_stars)

    def _rated(self):
        """[(label, stars)] for the three mini-games (missing = 0, e.g. when a scene was skipped with F2)."""
        return [(name, S.stars.get(n, 0)) for n, name in C.FIN_RATED_SCENES]

    def _pop_stars(self):
        self.rig.shake(0.3)
        total = sum(s for _, s in self._rated())
        for i in range(total):
            self.tweens.after(0.3 + i * C.FIN_STAR_GAP, self._star_ding)
        after = 0.3 + total * C.FIN_STAR_GAP + 0.3
        self.tweens.to(self.card_info, "v", 1.0, 0.5, delay=after)
        self.tweens.after(after + 0.9, self._stamp)

    def _star_ding(self):
        self.card_stars_shown += 1
        self.audio.sfx("ding_station", 0.6, speed=1.0 + 0.06 * self.card_stars_shown)

    def _stamp(self):
        self.tweens.to(self.stamp, "v", 1.0, 0.25, "in_quad", on_done=self._stamp_hit)

    def _stamp_hit(self):
        self.audio.sfx("thunk", 1.0)
        self.audio.sfx("jingle_win", 0.9)
        self.audio.sfx("crowd_cheer", 0.8)
        self._confetti_cannons()
        self.rig.shake(0.7)
        self.hit_stop(0.1)
        self.cast["joshua"].pose = "thumbs"
        self.cast["xuexian"].pose = "thumbs"
        self.cast["jayvee"].pose = "excited"
        self.sean.pose = "cheer"
        self.particles.burst("confetti", C.CX, C.H + 20, 160)
        self.particles.emitter("confetti", C.CX, C.H + 20, 25, spread=(900, 10), angle=(260, 280), speed=(50, 120))
        self.audio.play_track(C.FIN_MUSIC, C.FIN_MUSIC_VOL)
        self.dialogue.play_key("fin.outro", {"Joshua": C.FIN_OUTRO_BUBBLE}, on_done=self._allow_continue)

    def _confetti_cannons(self):
        """Two cannons in the bottom corners fire confetti up and inwards (three volleys)."""
        for i in range(C.FIN_CANNON_VOLLEYS):
            self.tweens.after(i * 0.35, self._cannon_volley)

    def _cannon_volley(self):
        n, speed = C.FIN_CANNON_N, C.FIN_CANNON_SPEED
        self.particles.burst("confetti", 40, 120, n, angle=(50, 80), speed=speed)
        self.particles.burst("confetti", C.W - 40, 120, n, angle=(100, 130), speed=speed)
        self.audio.sfx("pop", 0.6, speed=0.7)

    def _recap(self):
        """One line on the card that remembers the player's story choices (S1 seat, S2 answer, S4 tone)."""
        lab = C.FIN_RECAP_LABELS
        bits = [lab[k].get(S.choices[k]) for k in ("seat", "recruit", "request_tone") if k in S.choices and k in lab]
        bits = [b for b in bits if b]
        return self.text_of("fin.recap") + "  " + "  +  ".join(bits) if bits else ""

    def _allow_continue(self):
        self.can_continue = True
        if self.demo:
            self.tweens.after(1.0, self._finish)

    def _finish(self):
        if self.state == "done" or self.flow.transitions.active:
            return
        self.state = "done"
        self.flow.complete(7, stars=0, hype=0)       # -> hand-off (DiningView, docs/15)

    # ================================================================ per frame
    def update_scene(self, dt):
        self.state_t += dt
        for c in self.cast.values():
            c.update(dt)
        self.sean.update(dt)
        self.burger_sq.update(dt)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.4]
        if self.demo and self.state == "card" and self.state_t > C.FIN_AUTO_END:
            self._finish()

    # ================================================================ draw (world)
    def draw_world(self):
        arcade.draw_texture_rect(tex("bg_dining2"), arcade.LBWH(-40, -20, C.W + 80, C.H + 40))
        self.sean.draw()
        self.cast["xuexian"].draw()
        self.cast["jayvee"].draw()
        self._draw_darkness()
        self.cast["joshua"].draw()                   # Joshua stays lit in the spotlight
        arcade.draw_texture_rect(self.fg, arcade.LBWH(-20, C.FIN_TABLE_TOP - C.FIN_FG_CROP, C.W + 40, C.FIN_FG_CROP))
        self._draw_table_dark()
        mx, my, ms = C.FIN_MAT
        draw_tex("burger_mat", mx, my, ms)
        self._draw_burger()
        self._draw_spot_cone()
        draw_pop_floaters(self)

    def _dark_rgba(self, k=1.0):
        return (10, 6, 20, int(C.FIN_SPOT_ALPHA * self.dark.v * k))

    def _draw_darkness(self):
        if self.dark.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(-200, C.FIN_TABLE_TOP - 10, C.W + 400, C.H + 400, self._dark_rgba())

    def _draw_table_dark(self):
        if self.dark.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(-200, -200, C.W + 400, C.FIN_TABLE_TOP + 190, self._dark_rgba())

    def _draw_spot_cone(self):
        if self.dark.v <= 0.01:
            return
        x = self.cast["joshua"].x
        a = int(60 * self.dark.v)
        arcade.draw_triangle_filled(x, C.H + 120, x - 300, C.FIN_TABLE_TOP, x + 300, C.FIN_TABLE_TOP, (255, 240, 180, a))

    def _draw_burger(self):
        if self.burger_size.v <= 0.02:
            return
        bx, by, bs = C.FIN_BURGER
        mx, my = C.FIN_MOUTH
        k = self.burger_k.v
        x = bx + (mx - bx) * k
        y = by + (my - by) * k + math.sin(k * math.pi) * 180          # hop up on the way
        s = bs * (1 + 0.4 * k) * self.burger_size.v                    # GIANT on the way to the mouth
        sq = self.burger_sq.value * 0.05
        if self.state == "intro":                                      # golden glow while it waits
            arcade.draw_circle_filled(x, y, 230 + 15 * math.sin(self.time * 3), (255, 230, 120, 60))
        # after the first CHOMP swap to the bitten burger art (falls back to the whole one if missing)
        tid = "big_mac_bitten" if self.bites >= 1 and get_assets().has("big_mac_bitten") else "big_mac"
        draw_tex(tid, x, y, s, angle=math.sin(self.time * 2) * 2 * (1 - k), sx=1 - sq, sy=1 + sq)

    # ================================================================ draw (screen): the rating card
    def draw_ui(self):
        if self.card_y.v > C.H + 500:
            return
        cx, _, w, h = C.FIN_CARD
        cy = self.card_y.v
        wob = math.sin(self.time * 2) * 1.5
        outlined_rounded_rect(cx, cy, w, h, 36, (255, 248, 226), C.BLACK, 8)
        arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy + h / 2 - 120, w, 100, C.RED)
        self.text.draw("fin_t", self.text_of("fin.card_title"), cx, cy + h / 2 - 92 + wob, 52, C.WHITE,
                       anchor_x="center", bold=True, font_name=C.FONT)
        # one row per mini-game; stars pop in one at a time (card_stars_shown counts them)
        shown = self.card_stars_shown
        y = cy + h / 2 - 190
        for i, (name, n) in enumerate(self._rated()):
            self.text.draw(f"fin_r{i}", name, cx - w / 2 + 60, y - 14, 34, C.BLACK, bold=True, font_name=C.FONT)
            for k in range(C.MAX_STARS_PER_SCENE):
                lit = k < n and shown > 0
                if k < n:
                    shown -= 1
                draw_star(cx + C.FIN_STAR_X + k * 90, y, 34, C.GOLD if lit else (200, 190, 180))
            y -= C.FIN_ROW_H
        if self.card_info.v > 0.5:              # (TextCache keeps a Text's first colour alpha, so no fade here)
            total = sum(n for _, n in self._rated())
            grade = next(g for lim, g in C.FIN_GRADES if total >= lim)
            info = (f"{self.text_of('fin.total')}: {total}/9   -   {grade}",
                    f"{self.text_of('fin.hype')}: {S.hype:.0f}/100     {self.text_of('fin.burger')}: {S.burger_quality * 100:.0f}%"
                    f"     {self.text_of('fin.retries')}: {sum(S.retries.values())}")
            self.text.draw("fin_i0", info[0], cx, y - 20, 36, C.RED, anchor_x="center", bold=True, font_name=C.FONT)
            self.text.draw("fin_i1", info[1], cx, y - 80, 24, (60, 40, 30), anchor_x="center", font_name=C.FONT)
            recap = self._recap()
            if recap:
                self.text.draw("fin_i2", recap, cx - 30, y - 124, 19, (110, 80, 60), anchor_x="center", italic=True, font_name=C.FONT)
        if self.stamp.v > 0:
            self._draw_stamp(cx + C.FIN_STAMP[0], cy - h / 2 + C.FIN_STAMP[1])
        if self.can_continue and int(self.time * 2) % 2 == 0:
            self.text.draw("fin_c", self.text_of("fin.continue"), cx, cy - h / 2 - 60, 30, C.WHITE,
                           anchor_x="center", bold=True, font_name=C.FONT)

    def _draw_stamp(self, x, y):
        """APPROVED stamp: falls from huge to normal size (scale 3 -> 1), tilted, red ink."""
        k = self.stamp.v
        s = 3.0 - 2.0 * k
        size = max(12, int(48 * s / 4) * 4)          # never 0 (DirectWrite), snapped to 4 px steps
        col = (200, 30, 30, 255)            # full ink (TextCache keeps the first alpha); the scale does the slam
        t = self.text.get("fin_st", self.text_of("fin.stamp"), size, col, anchor_x="center", anchor_y="center",
                          bold=True, font_name=C.FONT)
        t.font_size = size
        t.x, t.y, t.rotation = x, y, -14
        t.draw()
        arcade.draw_rect_outline(arcade.XYWH(x, y, 330 * s, 110 * s), col, 8 * s, tilt_angle=-14)

    # ================================================================ input
    def on_press(self, x, y):
        if self.can_continue:
            self._finish()

    def on_key_scene(self, sym):
        if self.can_continue and sym in (arcade.key.SPACE, arcade.key.ENTER):
            self._finish()
