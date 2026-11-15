"""FINALE - The Inspector's Verdict (alpha). Runs after S6, before the hand-off to the group's DiningView.

Beats (docs/12 section 4 + docs/16 Wow item 3):
  the complete meal set (Big Mac, fries, Coke) glows in the middle of the table -> Jayvee asks to eat ->
  lights down, drumroll, spotlight on Joshua: he is the SECRET FOOD INSPECTOR -> his inspection lens glides
  over the Big Mac, the fries and the Coke, each gets a PASSED tick -> rating card slams in: stars per
  mini-game pop in one by one, Hype + burger quality, an inspector SCORE out of 100 -> the stamp.
  The verdict is real (Sean, 14 Nov): score = stars + burger quality + hype (FIN_SCORE_W), pass mark
  FIN_PASS_SCORE. APPROVED -> confetti, happy cast, "enjoy your meal". REJECTED -> the dishes get a red
  cross, a dull REJECTED stamp, the card leaves and the sad group shot (group_failure) rises while the
  cast is disappointed. Either way Space -> hand-off (flow.complete(7) -> the teammates' next scene);
  S.choices["verdict"] = "approved" / "rejected" tells that scene which one it was.
  Nobody eats here (Sean, 14 Nov): the teammates' next scene has Jayvee and Sean enjoy the meal together.

State machine:  intro -> reveal -> inspect -> card -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.tween import Value, Spring, clamp
from ..core.draw import outlined_rounded_rect, draw_star
from ..core.assets import get_assets
from .counter import CounterScene
from .burger import Seated
from .kitchen import Actor
from .kitchen_stations import tex, draw_tex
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
        # the meal set: one squash spring + one "passed" tick per item (tick 0 hidden -> 1 shown)
        self.meal = [dict(id=aid, x=x, y=y, s=s, sq=Spring(0.0, 0.0, 300, 9), tick=Value(0.0))
                     for aid, x, y, s in C.FIN_MEAL]
        self.lens_x, self.lens_y = Value(C.CX), Value(C.FIN_MEAL_GLOW[1])
        self.lens_a = Value(0.0)                     # inspection lens visibility 0..1
        self.roll = None                             # drumroll loop voice during the reveal
        self.dark = Value(0.0)                       # spotlight on Joshua
        # rating card
        self.card_y = Value(C.H + 600)
        self.card_stars_shown = 0                    # how many stars have popped in so far
        self.card_info = Value(0.0)                  # hype/quality rows fade in
        self.stamp = Value(0.0)                      # 0 hidden -> 1 slammed
        self.can_continue = False
        self.safe_demo = False
        self.score, self.passed = 0, True            # the verdict (worked out when the inspection starts)
        self.hype_used = S.hype
        self.sad = Value(0.0)                        # REJECTED ending: the sad group shot rising 0 -> 1

        self.particles.emitter("dust", C.CX, 700, 3, spread=(900, 300))
        self.audio.loop("crowd_background_noise", "amb", 0.35)
        self.audio.play_track(C.FIN_MUSIC, C.FIN_MUSIC_VOL)
        self.rig.push_in(1.03, 12.0, focus=(C.CX, C.CY - 60), ease="linear")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self.cast["jayvee"].pose = "excited"
        self.sean.pose = "cheer"
        self.tweens.after(0.6, lambda: self.say_key("fin.intro", on_done=self._reveal))

    def anchors(self):
        out = {}
        for name, actor in self.speaking_rigs.items():
            hx, hy = actor.head
            out[name] = (hx, min(hy, C.H - 330))
        return out

    # ================================================================ the verdict (real score, pass mark)
    def _rated_max(self):
        return C.MAX_STARS_PER_SCENE * len(C.FIN_RATED_SCENES)

    def _compute_verdict(self):
        """Inspector score 0-100 = stars (of 9) + burger quality (S6) + Jayvee's hype, weighted by FIN_SCORE_W.
        Pass mark FIN_PASS_SCORE. A scene that was skipped counts as 0 stars, so skipping everything fails."""
        w_stars, w_quality, w_hype = C.FIN_SCORE_W
        stars = sum(n for _, n in self._rated())
        self.hype_used = S.hype
        self.score = round(w_stars * stars / self._rated_max() + w_quality * clamp(S.burger_quality)
                           + w_hype * clamp(S.hype / C.HYPE_MAX))
        self.safe_demo = bool(getattr(self.flow, "safe", False))
        if self.safe_demo:                           # presenter safe mode (F9, live demo): the show ends happily
            self.score = max(self.score, C.FIN_SAFE_SCORE)
        self.passed = self.score >= C.FIN_PASS_SCORE
        S.choices["verdict"] = "approved" if self.passed else "rejected"

    # ================================================================ Joshua: the secret inspector
    def _reveal(self):
        self.state, self.state_t = "reveal", 0.0
        self.sean.pose = "idle"
        self.cast["jayvee"].pose = "idle"
        self.audio.stop_track()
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
        self.say_key("fin.reveal", on_done=self._inspect)

    # ================================================================ the inspection: lens over each item
    def _inspect(self):
        """Camera pushes in on the meal; a light lens glides item to item (chained tweens), each gets a tick."""
        self.state, self.state_t = "inspect", 0.0
        self._compute_verdict()
        self.rig.push_in(C.FIN_INSPECT_ZOOM, 0.8, focus=(C.FIN_MEAL_GLOW[0], C.FIN_MEAL_GLOW[1] + 120))
        self.tweens.to(self.lens_a, "v", 1.0, 0.4)
        self.audio.sfx("whoosh", 0.5)
        self._lens_to(0)

    def _item_centre(self, it):
        return it["x"], it["y"] + tex(it["id"]).height * it["s"] / 2

    def _lens_to(self, i):
        order = self._inspect_order()
        if i >= len(order):                          # all passed: lens fades, Joshua gives his verdict
            self.tweens.to(self.lens_a, "v", 0.0, 0.3)
            self.rig.push_in(1.0, 0.6, focus=(C.CX, C.CY))
            self.tweens.after(0.4, lambda: self.say_key("fin.verdict", on_done=self._card))
            return
        x, y = self._item_centre(order[i])
        self.tweens.to(self.lens_x, "v", x, C.FIN_LENS_MOVE, "in_out_cubic")
        self.tweens.to(self.lens_y, "v", y, C.FIN_LENS_MOVE, "in_out_cubic")
        self.tweens.after(C.FIN_LENS_MOVE + C.FIN_LENS_HOLD, lambda: self._pass_item(order[i], i))

    def _inspect_order(self):
        """Left to right across the table (fries, Big Mac, Coke), whatever order they are drawn in."""
        return sorted(self.meal, key=lambda it: it["x"])

    def _pass_item(self, it, i):
        """One item passes: squash, tick badge pops (out_back), ding rising in pitch, sparkles, its name floats up."""
        it["sq"].kick(-10)
        self.tweens.to(it["tick"], "v", 1.0, 0.3, "out_back")
        x, y = self._item_centre(it)
        name = self.text_of("fin.meal").get(it["id"], "")
        if self.passed:
            self.audio.sfx("ding_station", 0.7, speed=1.0 + 0.1 * i)
            self.particles.burst("spark", x, y, 18)
            self.floater(f"{name} {self.text_of('fin.passed')}", x, y + 200, C.GOLD, 36)
            S.add_hype(2)
        else:                                        # a red cross and a flat buzz instead of the tick
            self.audio.sfx("fail_soft", 0.6, speed=1.0 - 0.1 * i)
            self.particles.burst("dust", x, y, 12)
            self.floater(f"{name} {self.text_of('fin.failed')}", x, y + 200, C.RED, 36)
        self.tweens.after(0.35, lambda: self._lens_to(i + 1))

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
        if not self.passed:
            return self._stamp_rejected()
        self.audio.sfx("thunk", 1.0)
        self.audio.sfx("jingle_win", 0.9)
        self.audio.sfx("crowd_cheer", 0.8)
        self.audio.meme("approved")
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

    def _stamp_rejected(self):
        """REJECTED: a heavy thunk, the sad jingle, no confetti. The cast slumps, the music goes quiet, the card
        slides away and the group_failure picture rises; Joshua, Jayvee and Xue Xian say their lines over it."""
        self.audio.sfx("thunk", 1.0)
        self.audio.sfx("jingle_fail", 0.9)
        self.audio.sfx("crowd_ooh", 0.5, speed=0.7)
        self.audio.meme("rejected")
        self.audio.stop_track()
        self.rig.shake(0.5)
        self.hit_stop(0.1)
        self.cast["joshua"].pose = "inspector"
        self.cast["xuexian"].pose = "panic"
        self.cast["jayvee"].pose = "hungry"
        self.sean.pose = "think"
        self.tweens.to(self.dark, "v", 1.0, 0.8, delay=C.FIN_REJECT_BEAT)
        self.tweens.to(self.card_y, "v", C.H + 700, 0.7, "in_cubic", delay=C.FIN_REJECT_BEAT)
        self.tweens.to(self.sad, "v", 1.0, 0.9, "out_back", delay=C.FIN_REJECT_BEAT + 0.5, on_done=self._reject_lines)

    def _reject_lines(self):
        self.audio.play_track(C.FIN_REJECT_MUSIC, C.FIN_REJECT_MUSIC_VOL)
        self.dialogue.play_key("fin.rejected_outro", C.FIN_REJECT_BUBBLES, on_done=self._allow_continue)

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
            if not (C.ANIM_ON and c in self.speaking_rigs.values()):   # Scene.on_update already did
                c.update(dt)
        if not C.ANIM_ON:
            self.sean.update(dt)
        for it in self.meal:
            it["sq"].update(dt)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.4]
        if self.demo and self.state == "card" and self.state_t > (C.FIN_AUTO_END if self.passed else C.FIN_REJECT_AUTO_END):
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
        self._draw_meal()
        self._draw_lens()
        self._draw_ticks()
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

    def _draw_meal(self):
        """Big Mac, fries and Coke side by side on the mat. A soft golden glow pulses behind the set, and each
        item breathes a little (phase-shifted sine), so the table is never still."""
        gx, gy, gw, gh = C.FIN_MEAL_GLOW
        pulse = 1 + 0.05 * math.sin(self.time * 3)
        arcade.draw_ellipse_filled(gx, gy, gw * 2 * pulse, gh * 2 * pulse, (255, 230, 120, 55))
        for i, it in enumerate(self.meal):
            t = tex(it["id"])
            breathe = 0.012 * math.sin(self.time * 2.2 + i * 1.7)
            sq = it["sq"].value * 0.05
            w = t.width * it["s"] * (1 + breathe - sq)
            h = t.height * it["s"] * (1 - breathe + sq)
            arcade.draw_texture_rect(t, arcade.XYWH(it["x"], it["y"] + h / 2, w, h))   # bottom stays on the mat

    def _draw_lens(self):
        """Joshua's inspection lens: a light pool with a gold rim and a handle (all shapes, no art)."""
        a = self.lens_a.v
        if a <= 0.01:
            return
        x, y, r = self.lens_x.v, self.lens_y.v, C.FIN_LENS_R * (1 + 0.03 * math.sin(self.time * 6))
        arcade.draw_circle_filled(x, y, r, (255, 250, 220, int(70 * a)))
        arcade.draw_circle_outline(x, y, r, (40, 30, 20, int(255 * a)), 16)
        arcade.draw_circle_outline(x, y, r, (255, 199, 44, int(255 * a)), 9)
        hx, hy = x + r * 0.72, y - r * 0.72                             # handle at 45 degrees down-right
        arcade.draw_line(hx, hy, hx + r * 0.75, hy - r * 0.75, (40, 30, 20, int(255 * a)), 26)
        arcade.draw_line(hx, hy, hx + r * 0.75, hy - r * 0.75, (150, 90, 40, int(255 * a)), 16)

    def _draw_ticks(self):
        """Green PASSED badge above each inspected item; it pops in with an overshoot (out_back tween)."""
        for it in self.meal:
            k = it["tick"].v
            if k <= 0.01:
                continue
            x, y = self._item_centre(it)
            y += tex(it["id"]).height * it["s"] / 2 + 40
            r = C.FIN_TICK_R * k
            if not self.passed:                        # REJECTED: a red cross
                arcade.draw_circle_filled(x, y, r + 4, (50, 15, 15))
                arcade.draw_circle_filled(x, y, r, (200, 50, 50))
                arcade.draw_line(x - r * 0.4, y - r * 0.4, x + r * 0.4, y + r * 0.4, C.WHITE, max(2, 6 * k))
                arcade.draw_line(x - r * 0.4, y + r * 0.4, x + r * 0.4, y - r * 0.4, C.WHITE, max(2, 6 * k))
                continue
            arcade.draw_circle_filled(x, y, r + 4, (20, 40, 20))
            arcade.draw_circle_filled(x, y, r, (70, 190, 80))
            arcade.draw_line_strip([(x - r * 0.45, y), (x - r * 0.1, y - r * 0.4), (x + r * 0.5, y + r * 0.4)],
                                   C.WHITE, max(2, 6 * k))

    # ================================================================ draw (screen): the rating card
    def _draw_rejected(self):
        """The sad group shot (group_failure.png: all four, rain cloud) rises from the bottom and bobs gently."""
        k = self.sad.v
        if k <= 0.01 or not get_assets().has(C.FIN_REJECT_ART):
            return
        t = get_assets().texture(C.FIN_REJECT_ART)
        h = C.FIN_REJECT_H
        w = h * t.width / t.height
        y = C.FIN_REJECT_Y - (1 - k) * (h + 200) + math.sin(self.time * 1.6) * 5
        arcade.draw_ellipse_filled(C.CX, y + 10, w * 0.9, 50, (0, 0, 0, int(110 * min(1, k))))
        arcade.draw_texture_rect(t, arcade.LBWH(C.CX - w / 2, y, w, h))

    def draw_ui(self):
        self._draw_rejected()
        if self.card_y.v > C.H + 500:
            return
        cx, _, w, h = C.FIN_CARD
        cy = self.card_y.v
        wob = math.sin(self.time * 2) * 1.5
        outlined_rounded_rect(cx, cy, w, h, 36, (255, 248, 226), C.BLACK, 8)
        arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy + h / 2 - 120, w, 100, C.RED)
        self.text.draw("fin_t", self.text_of("fin.card_title"), cx, cy + h / 2 - 92 + wob, 52, C.WHITE,
                       anchor_x="center", font_name=C.FONT_BOLD)
        # one row per mini-game; stars pop in one at a time (card_stars_shown counts them)
        shown = self.card_stars_shown
        y = cy + h / 2 - 190
        for i, (name, n) in enumerate(self._rated()):
            self.text.draw(f"fin_r{i}", name, cx - w / 2 + 60, y - 14, 34, C.BLACK, font_name=C.FONT_BOLD)
            for k in range(C.MAX_STARS_PER_SCENE):
                lit = k < n and shown > 0
                if k < n:
                    shown -= 1
                draw_star(cx + C.FIN_STAR_X + k * 90, y, 34, C.GOLD if lit else (200, 190, 180))
            y -= C.FIN_ROW_H
        if self.card_info.v > 0.5:              # (TextCache keeps a Text's first colour alpha, so no fade here)
            total = sum(n for _, n in self._rated())
            total_g = max(total, C.FIN_SAFE_GRADE_STARS) if self.safe_demo else total   # safe mode: no "...EDIBLE" next to APPROVED
            grade = next(g for lim, g in C.FIN_GRADES if total_g >= lim) if self.passed else self.text_of("fin.grade_rejected")
            info = (f"{self.text_of('fin.score')}: {self.score}/100   -   {grade}",
                    f"{self.text_of('fin.total')}: {total}/{self._rated_max()}     {self.text_of('fin.hype')}: {self.hype_used:.0f}/100"
                    f"     {self.text_of('fin.burger')}: {S.burger_quality * 100:.0f}%"
                    f"     {self.text_of('fin.pass_mark')}: {C.FIN_PASS_SCORE}")
            self.text.draw("fin_i0", info[0], cx, y - 20, 36, C.RED, anchor_x="center", font_name=C.FONT_BOLD)
            self.text.draw("fin_i1", info[1], cx, y - 80, 20, (60, 40, 30), anchor_x="center", font_name=C.FONT)
            recap = self._recap()
            if recap:
                self.text.draw("fin_i2", recap, cx - 30, y - 124, 19, (110, 80, 60), anchor_x="center", italic=True, font_name=C.FONT)
        if self.stamp.v > 0:
            self._draw_stamp(cx + C.FIN_STAMP[0], cy - h / 2 + C.FIN_STAMP[1])
        if self.can_continue and int(self.time * 2) % 2 == 0:
            self.text.draw("fin_c", self.text_of("fin.continue"), cx, cy - h / 2 - 60, 30, C.WHITE,
                           anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_stamp(self, x, y):
        """APPROVED stamp: falls from huge to normal size (scale 3 -> 1), tilted, red ink."""
        k = self.stamp.v
        s = 3.0 - 2.0 * k
        size = max(12, int(48 * s / 4) * 4)          # never 0 (DirectWrite), snapped to 4 px steps
        col = (200, 30, 30, 255) if self.passed else (110, 20, 30, 255)   # a duller, darker ink for REJECTED
        # full ink (TextCache keeps the first alpha); the scale does the slam
        t = self.text.get("fin_st", self.text_of("fin.stamp" if self.passed else "fin.stamp_rejected"), size, col, anchor_x="center", anchor_y="center",
                          font_name=C.FONT_BOLD)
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
