"""S2 - The Recruitment (alpha). Storyboard panel 2: Xue Xian asks Sean to help in the kitchen.

Beats (docs/03 + docs/04 + docs/12, text verbatim from dialogue.json):
  kitchen bell DING -> the receipt printer spits an absurdly long order slip that unrolls down the
  counter and across the floor -> Xue Xian sprints in panicking (squash on landing, sweat drops)
  -> as she rushes past, the gust spins Sean round 360 deg and leaves him dizzy (stars circle his head)
  -> N2a narration + B3 -> Sean ponders: thought bubble "..." (B3t, 1.5 s)
  -> thought choices: Run for it / Pretend not to hear / Help out (each a short comic beat, all paths
     end the same way, docs/12) -> N2b narration + B4 "Urm... sure I can do that."
  -> "EMPLOYEE FOR A DAY" ID card slams onto the HUD, confetti, jingle -> iris wipe into the kitchen (S3).

State machine:  intro -> ponder -> choice -> branch -> agree -> card -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from .counter import CounterScene
from .counter import CastActor
from .thought_choice import ThoughtChoice
from ..core.tween import clamp, out_cubic, out_back
from ..core.draw import outlined_rounded_rect


class RecruitmentScene(CounterScene):
    index = 2

    def __init__(self, flow, n=2):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.setup_counter()
        self.xue = CastActor("xuexian", C.S2_RUN_IN_FROM_X, C.S12_FEET_Y, C.S12_CAST_SCALE)
        self.xue.pose = "run"
        self.speaking_rigs = {"Sean": self.sean, "Xue Xian": self.xue, "Joshua": self.joshua}
        self.sweat = self.particles.emitter("sweat", -500, 0, 7, spread=(40, 10))
        self.sweat.on = False
        # the receipt: `paper` px of slip have come out of the printer so far
        self.paper = 0.0
        self.printing = False
        self.paper_len = self._path_len()
        self.walk_anim = False          # Sean's walk frames (run gag)
        self.thought = None             # ThoughtChoice while Sean is choosing
        self.zoom_t = -1.0              # receipt close-up: seconds since the bell (-1 = not shown)
        self.receipt_items = self.text_of("s2.receipt_items")
        self.spin_t = -1.0              # Sean's 360 spin: seconds since it started (-1 = not yet)
        self.dizzy_t = -1.0             # then dizzy: seconds since the spin ended (-1 = not dizzy)
        self.tweens.after(C.S2_BELL_AT, self._bell)
        self.tweens.after(C.S2_RUN_IN_DELAY, self._run_in)

    def on_show_view(self):
        """Start the song only now: S1 plays the same song, and S1's exit (which runs just before
        this) fades out every track S1 owns. Starting it in setup() would reuse S1's dying track."""
        super().on_show_view()
        if self.state == "intro" and not self.audio.track:
            self.music(C.S2_MUSIC["calm"])

    # ================================================================ the receipt (absurdly long order slip)
    def _bell(self):
        self.audio.sfx("ding_station", 0.9)
        px, py = C.S2_PRINTER
        self.floater(self.text_of("s2.ding"), px + 60, py + 120, C.GOLD, 48)
        self.printing = True
        self.zoom_t = 0.0
        self.audio.sfx("receipt_printer", 0.55)   # one-shot, as long as the print (a looped/stopped voice crashed DirectSound on Windows)

    def _path_len(self):
        px, py = C.S2_PRINTER
        return (py - C.S2_RECEIPT_FLOOR_Y) + (C.S2_RECEIPT_END_X - px)

    def _paper_points(self):
        """Points along the slip: straight down the counter front, round the corner, along the floor.
        A travelling sine makes the paper flutter (it is light and still moving)."""
        px, py = C.S2_PRINTER
        drop = py - C.S2_RECEIPT_FLOOR_Y
        pts = []
        d = 0.0
        while d <= self.paper:
            if d <= drop:
                x, y = px + math.sin(d * 0.035 - self.time * 7) * 5 * (d / max(drop, 1)), py - d
            else:
                x, y = px + (d - drop), C.S2_RECEIPT_FLOOR_Y + abs(math.sin((d - drop) * 0.02 - self.time * 5)) * 6
            pts.append((x, y, d <= drop))
            d += 14
        return pts

    def _update_receipt(self, dt):
        if not self.printing:
            return
        self.paper = min(self.paper_len, self.paper + C.S2_RECEIPT_SPEED * dt)
        if self.paper >= self.paper_len:
            self.printing = False
            self.audio.sfx("ding_printer", 0.8)
            # (the "87 ITEMS" total is stamped on the receipt close-up, see _draw_receipt_zoom)

    def _draw_receipt(self):
        px, py = C.S2_PRINTER
        shake = math.sin(self.time * 60) * 2 if self.printing else 0.0
        # printer box on the register (drawn in code: it is just a box with a slot)
        arcade.draw_lbwh_rectangle_filled(px - 62 + shake, py - 10, 124, 70, (70, 70, 78))
        arcade.draw_lbwh_rectangle_outline(px - 62 + shake, py - 10, 124, 70, C.BLACK, 4)
        arcade.draw_lbwh_rectangle_filled(px - 40 + shake, py - 4, 80, 8, (20, 20, 24))
        arcade.draw_circle_filled(px + 44 + shake, py + 44, 6, (90, 230, 120) if self.printing else (60, 90, 60))
        pts = self._paper_points()
        if len(pts) < 2:
            return
        rw = C.S2_RECEIPT_W
        xy = [(x, y) for x, y, _ in pts]
        arcade.draw_line_strip(xy, (150, 150, 140), rw + 8)
        arcade.draw_line_strip(xy, (252, 250, 240), rw)
        for i, (x, y, vertical) in enumerate(pts):          # printed "text" lines across the slip
            if i % 2 or i == 0:
                continue
            ln = rw * (0.35 + 0.4 * ((i * 7) % 5) / 5)
            if vertical:
                arcade.draw_line(x - rw / 2 + 8, y, x - rw / 2 + 8 + ln, y, (120, 120, 120), 3)
            else:
                arcade.draw_line(x, y + rw / 2 - 8, x, y + rw / 2 - 8 - ln, (120, 120, 120), 3)
        if self.printing:                                   # the curled head of the paper rolls along
            hx, hy, _ = pts[-1]
            arcade.draw_circle_filled(hx, hy, rw * 0.42, (252, 250, 240))
            arcade.draw_circle_outline(hx, hy, rw * 0.42, (150, 150, 140), 4)
            a = self.time * 12
            arcade.draw_line(hx, hy, hx + math.cos(a) * rw * 0.3, hy + math.sin(a) * rw * 0.3, (150, 150, 140), 3)

    # ================================================================ Xue Xian runs in
    def _run_in(self):
        self.music(C.S2_MUSIC["panic"])
        self.audio.sfx("whoosh", 0.8)
        self.sweat.on = True
        self.tweens.to(self.xue, "x", C.S12_XUEXIAN_X, C.S2_RUN_IN_S, "out_cubic", on_done=self._arrive)

    def _arrive(self):
        """Skid to a stop: squash, dust, a little camera bump."""
        self.xue.pose = "panic"
        self.xue.squash.kick(-7)
        self.audio.sfx("sprite_slipping_sound", 0.4)
        behind = 1 if C.S2_RUN_IN_FROM_X > C.S12_XUEXIAN_X else -1      # the dust stays behind her
        self.particles.burst("dust", self.xue.x + 60 * behind, C.S12_FEET_Y + 20, 18)
        self.rig.shake(0.25)
        self.tweens.after(0.9, self._calm_down)
        self.tweens.after(0.5, lambda: self.say_key("s2.intro", on_done=self._ponder))

    # ================================================================ the gust spins Sean round (Sean, 15 Nov)
    def _start_spin(self):
        self.spin_t = 0.0
        self.audio.sfx("whoosh_flick", 0.7)
        self.sean.squash.kick(-4)

    def _update_spin(self, dt):
        """Spin: the picture narrows and opens again (width = |cos|) for S2_SPIN_TURNS full turns, the back view
        (sean_back, if drawn) showing while he faces away. Then dizzy: sean_dizzy pose (if drawn), a fading wobble
        and stars circling his head, until S2_DIZZY_S has passed or he starts to ponder."""
        sean = self.sean
        if self.spin_t < 0 and self.dizzy_t < 0:
            if self.xue.x <= sean.x + C.S2_SPIN_TRIGGER_DX and self.state == "intro" and not getattr(self, "spun", False):
                self.spun = True
                self._start_spin()
            return
        if self.spin_t >= 0:
            self.spin_t += dt
            k = min(1.0, self.spin_t / C.S2_SPIN_S)
            ang = out_cubic(k) * C.S2_SPIN_TURNS * math.tau
            sean.width_k = abs(math.cos(ang))
            sean.pose = "back" if math.cos(ang) < 0 else "idle"
            if k >= 1.0:
                self.spin_t, self.dizzy_t = -1.0, 0.0
                sean.width_k, sean.pose = 1.0, "dizzy"
                self.audio.sfx(C.S2_DIZZY_SFX, 0.6)
            return
        self.dizzy_t += dt
        fade = max(0.0, 1.0 - self.dizzy_t / C.S2_DIZZY_S)
        sean.tilt = math.sin(self.dizzy_t * C.S2_DIZZY_HZ * math.tau) * C.S2_DIZZY_DEG * fade
        if self.dizzy_t >= C.S2_DIZZY_S:
            self._end_dizzy()

    def _end_dizzy(self):
        if self.spin_t >= 0 or self.dizzy_t >= 0:
            self.spin_t = self.dizzy_t = -1.0
            self.sean.width_k, self.sean.tilt = 1.0, 0.0
            if self.sean.pose in ("dizzy", "back"):
                self.sean.pose = "idle"
            self.sean.squash.kick(3)            # shakes it off

    def _draw_dizzy_stars(self):
        if self.dizzy_t < 0:
            return
        hx, hy = self.sean.head
        fade = min(1.0, (C.S2_DIZZY_S - self.dizzy_t) / 0.4, self.dizzy_t / 0.15)
        n, r = C.S2_DIZZY_STARS, C.S2_DIZZY_ORBIT
        for i in range(n):
            a = self.dizzy_t * 5.0 + i * math.tau / n
            x, y = hx + math.cos(a) * r, hy + 20 + math.sin(a) * r * 0.3
            size = C.S2_DIZZY_STAR_PX * (0.8 + 0.25 * math.sin(a))   # nearer = bigger
            pts = [(x + math.cos(math.pi / 2 + j * math.pi / 5) * (size if j % 2 == 0 else size * 0.45),
                    y + math.sin(math.pi / 2 + j * math.pi / 5) * (size if j % 2 == 0 else size * 0.45)) for j in range(10)]
            al = int(255 * max(0.0, fade))
            arcade.draw_polygon_filled(pts, (*C.GOLD[:3], al))
            arcade.draw_polygon_outline(pts, (20, 16, 24, al), 2)

    def _calm_down(self):
        self.xue.pose = "idle"          # idle <-> talk while speaking
        self.sweat.on = False

    # ================================================================ Sean ponders + thought choices
    def _ponder(self):
        self._end_dizzy()
        self.state, self.state_t = "ponder", 0.0
        self.music(C.S2_MUSIC["ponder"])
        self.sean.pose = "think"
        keep = self.dialogue.auto
        self.dialogue.auto = C.DEMO_AUTO_ADVANCE if self.demo else C.S2_PONDER_S   # B3t lasts 1.5 s

        def done():
            self.dialogue.auto = keep
            self._choice()
        self.say_key("s2.ponder", on_done=done)

    def _choice(self):
        self.state, self.state_t = "choice", 0.0
        # Wow 7: the choice is a thought bubble with icons above Sean's head (scenes/thought_choice.py)
        self.thought = ThoughtChoice(self, self.text_of("s2.choice_prompt"), self.text_of("s2.choice_options"), self._picked)
        if self.demo:
            self.tweens.after(0.8, lambda: self.thought.pick(C.S2_BOT_CHOICE))

    def _picked(self, i, label):
        self.state, self.state_t = "branch", 0.0
        S.choices["recruit"] = C.S2_CHOICE_IDS[i]
        self.hud.hype_from(*self.thought.pos(i))         # the "+N HYPE" number flies out of the picked icon
        S.add_hype(C.S2_CHOICE_HYPE[i])
        (self._run_gag, self._pretend_gag, self._help)[i]()

    # ---- 1. Run for it: Sean bolts right... and trips on the never-ending receipt
    def _run_gag(self):
        # ANIM_ON: Sean stays "idle" and the Animator shows his walk frames while x moves (by distance).
        # Kill-switch path: the old manual toggle (walk_anim, see update_scene).
        self.sean.pose = "idle" if C.ANIM_ON else "walk_a"
        self.walk_anim = not C.ANIM_ON
        self.audio.sfx("whoosh", 0.7)
        self.tweens.to(self.sean, "x", C.S2_RUN_TO_X, 0.8, "in_quad", on_done=self._trip)

    def _trip(self):
        self.walk_anim = False
        self.sean.pose = "slip"
        self.sean.squash.kick(-6)
        self.audio.sfx("sprite_slipping_sound", 0.9)
        self.audio.sfx("bonk", 0.9)
        self.audio.meme("trip")
        self.hit_stop(0.08)
        self.rig.shake(0.6)
        self.floater(self.text_of("s2.bonk"), self.sean.x - 260, 560, C.RED, 64)
        self.particles.burst("dust", self.sean.x, C.S12_FEET_Y + 40, 24)
        self.xue.pose = "panic"
        self.tweens.to(self.xue, "x", C.S2_RUN_TO_X - 330, 0.55, "out_cubic")
        self.tweens.after(1.1, self._walk_back)

    def _walk_back(self):
        self.sean.pose = "idle"
        self.xue.pose = "idle"
        self.tweens.to(self.sean, "x", C.S12_SEAN_X, 0.9, "in_out_quad")
        self.tweens.to(self.xue, "x", C.S12_XUEXIAN_X, 0.9, "in_out_quad",
                       on_done=lambda: self.say_key("s2.run", on_done=self._agree))

    # ---- 2. Pretend not to hear: Sean whistles, Xue Xian leans in uncomfortably close
    def _pretend_gag(self):
        self.sean.pose = "whistle"
        self.audio.sfx("whistle", 0.8)
        self.floater(self.text_of("s2.whistle"), self.sean.x + 40, 760, (140, 220, 255), 40)
        self.tweens.to(self.xue, "x", C.S2_PRETEND_LEAN_X, 0.7, "in_out_cubic")
        self.rig.push_in(1.15, 0.7, focus=((C.S2_PRETEND_LEAN_X + C.S12_SEAN_X) / 2, 640))
        self.tweens.after(1.0, lambda: self.say_key("s2.pretend", on_done=self._lean_back))

    def _lean_back(self):
        self.sean.pose = "idle"
        self.tweens.to(self.xue, "x", C.S12_XUEXIAN_X, 0.6, "in_out_cubic")
        self.rig.push_in(C.S12_PUSH_IN[0], 0.6, focus=(C.CX, C.CY - 80))
        self.tweens.after(0.6, self._agree)

    # ---- 3. Help out: straight to yes
    def _help(self):
        self.sean.pose = "idle"
        self.say_key("s2.help", on_done=self._agree)

    # ================================================================ agree -> ID card -> kitchen
    def _agree(self):
        self.state, self.state_t = "agree", 0.0
        self.music(C.S2_MUSIC["calm"])
        self.sean.pose = "idle"
        self.say_key("s2.agree", on_done=lambda: self.tweens.after(C.S2_CARD_DELAY, self._card))

    def _card(self):
        self.state, self.state_t = "card", 0.0
        self.audio.stop_track()
        self.audio.sfx("jingle_win", 0.85)
        self.hud.slam_id_card()
        self.tweens.after(C.W2_IDCARD_FALL, self._card_hit)       # the card HITS: see core/hud.py
        self.particles.burst("confetti", C.CX, C.H - 200, 70)
        self.xue.squash.kick(7)
        self.sean.squash.kick(5)
        self.tweens.after(C.S2_THANKS_AFTER_CARD, lambda: self.say_key("s2.thanks"))
        self.tweens.after(C.S2_EXIT_AFTER_CARD, self._finish)

    def _card_hit(self):
        self.hit_stop(0.07)
        self.rig.shake(0.55)
        self.postfx.pulse((255, 220, 120), 0.5, 0.6)
        self.audio.sfx("thunk", 1.0)
        self.audio.sfx("crowd_cheer", 0.6)
        self.particles.burst("dust", C.W2_IDCARD_POS[0], C.W2_IDCARD_POS[1] - 150, 26)

    def _finish(self):
        if self.state == "done":
            return
        if self.dialogue.busy or self.flow.transitions.active:
            self.tweens.after(0.3, self._finish)        # let the last line be read
            return
        self.state = "done"
        self.flow.complete(2, stars=0, hype=0)          # iris wipe (TRANSITION_AFTER[2])

    # ================================================================ per frame
    def update_scene(self, dt):
        self.update_counter(dt)
        self._update_receipt(dt)
        if self.zoom_t >= 0:
            self.zoom_t += dt
            if not getattr(self, "_boomed", False) and self.zoom_t > self._zoom_len():
                self._boomed = True
                self.audio.meme("receipt")          # the "87 ITEMS" total stamps on
        if self.thought:
            self.thought.update(dt)
        self._update_spin(dt)
        if self.walk_anim:                               # kill-switch path only (ANIM_ON = False): time-based toggle
            self.sean.pose = "walk_a" if int(self.time * 8) % 2 == 0 else "walk_b"
        if self.sweat.on:
            hx, hy = self.xue.head
            self.sweat.x, self.sweat.y = hx, hy - 60

    # ================================================================ draw
    def draw_world(self):
        self.draw_set()
        self.draw_joshua()
        self._draw_receipt()
        self.xue.draw()
        self.sean.draw()
        self._draw_dizzy_stars()
        self.draw_floaters()

    # ================================================================ receipt close-up (screen space)
    def _zoom_len(self):
        return self.paper_len / C.S2_RECEIPT_SPEED       # the close-up scrolls exactly as long as the printer runs

    def _draw_receipt_zoom(self):
        """A big copy of the slip: the order lines race past, slow down, and stop on the punchline.
        Shown while the printer runs + W2_RECEIPT_HOLD seconds, then it drops out of the frame."""
        t, run = self.zoom_t, self._zoom_len()
        if t < 0 or t > run + C.W2_RECEIPT_HOLD + 0.4:
            return
        cx, cy = C.W2_RECEIPT_ZOOM_POS
        w, h = C.W2_RECEIPT_ZOOM_SIZE
        pop = out_back(clamp(t / 0.3))
        leave = clamp((t - run - C.W2_RECEIPT_HOLD) / 0.4)
        cy -= leave * leave * 1100                        # falls away at the end
        cx += math.sin(self.time * 40) * (3 if t < run else 0)   # shakes while printing
        w, h = w * pop, h * pop
        if pop < 0.5:
            return
        outlined_rounded_rect(cx + 10, cy - 12, w, h, 10, (0, 0, 0, 70), (0, 0, 0, 0), 0)
        outlined_rounded_rect(cx, cy, w, h, 10, (252, 250, 240), C.BLACK, 6)
        self.text.draw("rz_head", self.text_of("s2.receipt_head"), cx, cy + h / 2 - 50, 26, C.BLACK, anchor_x="center",
                       font_name=C.FONT_BOLD)
        arcade.draw_line(cx - w / 2 + 30, cy + h / 2 - 66, cx + w / 2 - 30, cy + h / 2 - 66, (120, 120, 120), 3)
        # scroll: fast at first, easing to a stop so that the LAST line ends near the middle of the slip
        items, lh = self.receipt_items, C.W2_RECEIPT_LINE_H
        top, bottom = cy + h / 2 - 90, cy - h / 2 + 30
        scroll = out_cubic(clamp(t / run)) * (len(items) * lh - (top - bottom) + 110)
        for i, item in enumerate(items):
            y = top - 20 - i * lh + scroll
            if not bottom < y < top:
                continue
            last = i == len(items) - 1
            col = C.RED if last else (50, 50, 60)
            self.text.draw(f"rz{i}", item, cx - w / 2 + 36, y, C.W2_RECEIPT_FONT, col,
                           bold=last, font_name=C.FONT)
        if t > run:                                       # the total stamps on once the printer stops
            k = out_back(clamp((t - run) / 0.25))
            size = max(12, int(34 * k / 4) * 4)
            self.text.draw(f"rz_total@{size}", self.text_of("s2.receipt_total").format(n=C.S2_RECEIPT_ITEMS), cx, bottom + 4, size,
                           C.RED, anchor_x="center", font_name=C.FONT_BOLD)

    def draw_ui(self):
        self._draw_receipt_zoom()
        if self.thought:
            self.thought.draw()

    # ================================================================ input for the thought bubble
    def on_press(self, x, y):
        if self.thought:
            self.thought.on_click(x, y)

    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        if self.thought:
            self.thought.on_move(*self.to_game(x, y))

    def on_key_scene(self, sym):
        if self.thought:
            self.thought.on_key(sym)
