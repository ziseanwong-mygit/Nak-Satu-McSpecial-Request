"""
Scene 4 - Enjoying the meal, then the QTE that starts the fight.

Story beats (from the pre-production report, with the shared-fries set-up):
  1. Sean and Jayvee sit down with their food.
  2. Jayvee suggests pouring their fries together to share (he wants more).  Sean agrees: "the nuggets are MINE".
  3. They eat until a single fry is left.  Jayvee goes for it but Sean snatches it - Jayvee is furious.
  4. Jayvee notices the nugget in Sean's box and reaches across the table to steal it -> QTE (press SPACE).
       pass -> Sean blocks the theft and the retro-arcade fight starts.
       fail -> Jayvee grabs the nugget; the fight still starts but Sean begins at half health.
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from s4_common import make_camera, img, Sfx, DialogueBar, ease_back, lerp, S4_DIR

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# --- layout ---
SEAN_X, JAY_X, SEAT_Y = 640.0, 1290.0, 215.0
SIT_SCALE = 1.55
TABLE = (330, 318, 1260, 46)             # x, y, w, h  (thin table edge so the characters stay visible)
TABLE_TOP = 364.0                         # items sit on this line
CENTER_X = 985.0

SEAN_POSE = {"idle": 0, "fry": 1, "shield": 2, "surprised": 3}
JAY_POSE = {"idle": 0, "angry": 1, "reach": 2, "grin": 3}

QTE_PREP, QTE_WINDOW, QTE_RESULT = 0.6, 1.5, 1.1

SCRIPT = [
    dict(kind="say", who="Sean", text="Finally, lunch! I've been starving since that kitchen shift.", sean="idle", jay="idle"),
    dict(kind="say", who="Jayvee", text="Hey, let's pour our fries together and share them. More fries, more fun!", sean="idle", jay="idle"),
    dict(kind="pour"),
    dict(kind="say", who="Sean", text="Deal. But the nuggets are MINE. Hands off.", sean="shield", jay="idle"),
    dict(kind="eat"),
    dict(kind="say", who="Jayvee", text="The last fry! Mine!", sean="idle", jay="reach"),
    dict(kind="say", who="Sean", text="Too slow!", sean="fry", jay="angry", take_fry=True),
    dict(kind="say", who="Jayvee", text="You... you took the LAST FRY?!", sean="fry", jay="angry"),
    dict(kind="say", who="Jayvee", text="...Wait. Is that a nugget in your box? Heh heh heh.", sean="surprised", jay="grin"),
    dict(kind="say", who="Sean", text="Don't even think about it, Jayvee.", sean="shield", jay="grin"),
    dict(kind="qte"),
]
PASS_LINES = [
    dict(kind="say", who="Sean", text="Not today! Hands off my nugget!", sean="shield", jay="angry"),
    dict(kind="say", who="Jayvee", text="Fine. Then we settle this... the arcade way!", sean="shield", jay="angry", end=True),
]
FAIL_LINES = [
    dict(kind="say", who="Jayvee", text="Mine now! Heh heh heh.", sean="surprised", jay="grin"),
    dict(kind="say", who="Sean", text="Give it BACK! You're going down!", sean="shield", jay="grin", end=True),
]


class DiningView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpg")).convert("RGBA"))
        self.sean = [img(f"sean_sit_{i}") for i in range(4)]
        self.jay = [img(f"jayvee_sit_{i}") for i in range(4)]
        self.tray = img("tray_brown_toon")
        self.pile = img("fries_pile_toon")
        self.fry = img("fry_single_toon")
        self.carton_full = img("fries_carton_full_toon")
        self.carton_empty = img("fries_carton_empty_toon")
        self.nuggets = img("nugget_box_toon")
        self.burger = img("burger_toon")
        self.drink = img("soda_cup_toon")
        self.angry = img("fx_angry")
        self.vs = img("fx_vs")
        self.bar = DialogueBar()
        self.sfx = Sfx("character_eating_sound.wav", "s4_pour.wav", "s4_qte.wav", "s4_qte_ok.wav", "s4_hit.wav",
                       "crowd_background_noise.wav", "s4_round.wav")
        self.crowd = None

        self.steps = list(SCRIPT)
        self.i = 0
        self.t = 0.0              # time inside the current step
        self.clock = 0.0
        self.sean_pose = "idle"
        self.jay_pose = "idle"
        self.cartons = "full"     # "full" -> "empty"
        self.pile_scale = 0.0     # 0 = no fries on the tray yet
        self.fry_left = False
        self.nugget_here = True
        self.angry_on = False
        self.ate = 0
        self.leaving = False
        self.handicap = False
        self.fade = 255.0
        self.shake = 0.0
        self.qte_phase = None
        self.qte_t = 0.0
        self.qte_result = None    # True / False
        self.lunge = 0.0

        self.qte_title = arcade.Text("", W / 2, H - 100, ui.WHITE, font_size=64, font_name=FONT_BOLD,
                                     anchor_x="center", anchor_y="center")
        self.qte_sub = arcade.Text("Block the theft!", W / 2, H - 160, ui.GOLD, font_size=26, font_name=FONT_BOLD,
                                   anchor_x="center", anchor_y="center")
        self.result_txt = arcade.Text("", W / 2, H / 2 + 260, ui.WHITE, font_size=96, font_name=FONT_BOLD,
                                      anchor_x="center", anchor_y="center")
        self._enter_step()

    # ------------------------------------------------------------------ flow
    def on_show_view(self):
        self.fade = 255.0
        if self.crowd is None:
            self.crowd = self.sfx.loop("crowd_background_noise", 0.35)

    def on_hide_view(self):
        Sfx.stop(self.crowd)
        self.crowd = None

    @property
    def step(self):
        return self.steps[self.i]

    def _enter_step(self):
        s = self.step
        self.t = 0.0
        if s["kind"] == "say":
            self.sean_pose = s.get("sean", self.sean_pose)
            self.jay_pose = s.get("jay", self.jay_pose)
            self.angry_on = self.jay_pose == "angry"
            if s.get("take_fry"):
                self.fry_left = False
            self.bar.say(s["who"], s["text"])
        elif s["kind"] == "pour":
            self.sfx.play("s4_pour", 0.8)
        elif s["kind"] == "eat":
            self.ate = 0
        elif s["kind"] == "qte":
            self.qte_phase = "prep"
            self.qte_t = 0.0
            self.sean_pose, self.jay_pose = "surprised", "reach"
            self.angry_on = False
            self.sfx.play("s4_qte", 0.9)
            self.shake = 0.25

    def _advance(self):
        s = self.step
        if s.get("end"):
            self.leaving = True
            return
        self.i += 1
        if self.i >= len(self.steps):
            self.leaving = True
            return
        self._enter_step()

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        if symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            return
        if self.leaving:
            return
        if symbol == arcade.key.SPACE and self.step["kind"] == "qte" and self.qte_phase == "window":
            self._qte_finish(True)
            return
        if symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN) and self.step["kind"] == "say":
            self._press_say()

    def on_mouse_press(self, x, y, button, modifiers):
        if not self.leaving and self.step["kind"] == "say":
            self._press_say()

    def _press_say(self):
        if self.bar.typing:
            self.bar.finish()
        else:
            self._advance()

    def _qte_finish(self, passed: bool):
        self.qte_phase = "result"
        self.qte_t = 0.0
        self.qte_result = passed
        self.handicap = not passed
        if passed:
            self.sfx.play("s4_qte_ok", 0.9)
            self.sean_pose, self.jay_pose = "shield", "angry"
            self.angry_on = True
        else:
            self.nugget_here = False
            self.sfx.play("s4_hit", 0.7)
            self.sean_pose, self.jay_pose = "surprised", "grin"
            self.shake = 0.3

    # ------------------------------------------------------------------ update
    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.clock += dt
        self.t += dt
        self.bar.update(dt)
        self.shake = max(0.0, self.shake - dt)
        if self.shake > 0:
            self.camera.position = (W / 2 + random.uniform(-8, 8), H / 2 + random.uniform(-8, 8))
        else:
            self.camera.position = (W / 2, H / 2)

        kind = self.step["kind"]
        if kind == "pour":
            if self.t > 0.7 and self.cartons == "full":
                self.cartons = "empty"
            self.pile_scale = ease_back((self.t - 0.6) / 0.6) if self.t > 0.6 else 0.0
            if self.t >= 1.9:
                self._advance()
        elif kind == "eat":
            # pile shrinks in three bites; a single fry stays behind
            stage = min(3, int(self.t / 1.3))
            self.pile_scale = (1.0, 0.68, 0.38, 0.0)[stage]
            self.fry_left = stage >= 3
            if self.ate < 3 and self.t >= 0.15 + 1.3 * self.ate:
                self.sfx.play("character_eating_sound", 0.7)
                self.ate += 1
            self.sean_pose = "fry" if int(self.t * 2) % 2 == 0 else "idle"
            self.jay_pose = "idle" if int(self.t * 2) % 2 == 0 else "grin"
            if self.t >= 4.3:
                self.sean_pose = self.jay_pose = "idle"
                self._advance()
        elif kind == "qte":
            self._update_qte(dt)

        if self.leaving:
            self.fade = min(255.0, self.fade + 420 * dt)
            if self.fade >= 255.0:
                from fight_scene import FightView
                self.window.show_view(FightView(self.handicap))
        else:
            self.fade = max(0.0, self.fade - 420 * dt)

    def _update_qte(self, dt):
        self.qte_t += dt
        if self.qte_phase == "prep":
            self.lunge = lerp(0.0, 30.0, min(1.0, self.qte_t / QTE_PREP))
            if self.qte_t >= QTE_PREP:
                self.qte_phase, self.qte_t = "window", 0.0
        elif self.qte_phase == "window":
            self.lunge = lerp(30.0, 150.0, min(1.0, self.qte_t / QTE_WINDOW))
            if self.qte_t >= QTE_WINDOW:
                self._qte_finish(False)
        elif self.qte_phase == "result":
            self.lunge = lerp(self.lunge, 0.0 if self.qte_result else 60.0, min(1.0, dt * 6))
            if self.qte_t >= QTE_RESULT:
                self.qte_phase = None
                self.steps = self.steps[: self.i + 1] + (PASS_LINES if self.qte_result else FAIL_LINES)
                self._advance()

    # ------------------------------------------------------------------ draw
    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_gradient(0, 0, W, H, (24, 14, 8, 120), (24, 14, 8, 30))
        ui.draw_vignette()
        if self.qte_phase in ("prep", "window"):
            a = int(60 + 40 * math.sin(self.clock * 14))
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (190, 20, 20, a))

        breathe = math.sin(self.clock * 2.4) * 3
        self.sean[SEAN_POSE[self.sean_pose]].draw(SEAN_X, SEAT_Y + breathe, SIT_SCALE)
        self.jay[JAY_POSE[self.jay_pose]].draw(JAY_X + self.lunge * -1.0 + 0.0, SEAT_Y - breathe * 0.6, SIT_SCALE,
                                              flip=True)
        if self.angry_on:
            k = 1.0 + 0.14 * math.sin(self.clock * 16)
            self.angry.draw_center(JAY_X - 25 + random.uniform(-2, 2), SEAT_Y + 540, 1.9 * k)

        self._draw_table()
        self._draw_props()

        if self.step["kind"] == "say":
            self.bar.draw()
        elif self.step["kind"] == "qte":
            self._draw_qte()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))

    def _draw_table(self):
        x, y, w, h = TABLE
        # soft shadow under the edge, then a slim wooden slab
        arcade.draw_ellipse_filled(x + w / 2, y - 6, w - 40, 26, (20, 10, 4, 70))
        ui.draw_panel(x, y, w, h, radius=14, top=(206, 152, 94, 255), bottom=(150, 102, 58, 255),
                      border=(86, 52, 28, 255), border_w=4, pad=18)
        arcade.draw_lbwh_rectangle_filled(x + 14, y + h - 14, w - 28, 5, (236, 196, 140, 190))

    def _shadow(self, x, y, w):
        arcade.draw_ellipse_filled(x, y, w, w * 0.16, (30, 16, 8, 90))

    def _draw_props(self):
        base = TABLE_TOP - 6
        # each person's own food
        for x, sc in ((SEAN_X - 95, 0.30), (JAY_X + 55, 0.30)):
            self._shadow(x, base - 2, 150)
            self.burger.draw(x, base, sc)
        for x in (SEAN_X + 75, JAY_X + 175):
            self._shadow(x, base - 2, 60)
            self.drink.draw(x, base, 0.24)
        if self.nugget_here:
            self._shadow(SEAN_X + 195, base - 4, 150)
            self.nuggets.draw(SEAN_X + 195, base - 6, 0.46)
        # shared tray with fries
        self._shadow(CENTER_X, base - 2, 300)
        self.tray.draw(CENTER_X, base, 0.62)
        if self.pile_scale > 0:
            self.pile.draw(CENTER_X, base + 8, 125 / self.pile.body_h * self.pile_scale)
        if self.fry_left and self.pile_scale == 0:
            self.fry.draw(CENTER_X + 6, base + 10, 52 / self.fry.body_h, angle=-18)
        if self.cartons == "full":
            for dx in (-215, 215):
                self._shadow(CENTER_X + dx, base - 2, 110)
                self.carton_full.draw(CENTER_X + dx, base, 0.31)
        else:
            self.carton_empty.draw(CENTER_X - 215, base - 2, 0.62, angle=18)
            self.carton_empty.draw(CENTER_X + 215, base - 2, 0.62, angle=-18)

    def _draw_qte(self):
        ph = self.qte_phase
        if ph == "prep":
            p = ease_back(self.qte_t / 0.35)
            self.vs.draw_center(W / 2, H / 2 + 120, 1.5 * p, 255, 0)
        if ph in ("prep", "window"):
            self.qte_title.text = "QTE!"
            self.qte_title.color = (255, 236, 120)
            self.qte_title.draw()
            self.qte_sub.draw()
        if ph == "window":
            frac = 1.0 - self.qte_t / QTE_WINDOW
            cx, cy = W / 2, 690.0
            pulse = 1 + 0.05 * math.sin(self.clock * 18)
            arcade.draw_circle_filled(cx, cy, 168, (10, 12, 24, 215))
            arcade.draw_arc_outline(cx, cy, 340 * pulse, 340 * pulse, (255, 214, 60, 255), 0, 360 * frac, 12) \
                if hasattr(arcade, "draw_arc_outline") else arcade.draw_circle_outline(cx, cy, 170 * frac + 20, ui.GOLD, 10)
            tex, tw = ui.key_cap("SPACEBAR", 78)
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(cx, cy + 8, tex.width * 1.0, tex.height * 1.0))
            hand = abs(math.sin(self.clock * 9)) * 18
            arcade.draw_triangle_filled(cx - 22, cy - 66 - hand, cx + 22, cy - 66 - hand, cx, cy - 98 - hand, ui.GOLD)
        elif ph == "result":
            p = ease_back(self.qte_t / 0.3)
            ok = self.qte_result
            self.result_txt.text = "BLOCKED!" if ok else "TOO SLOW!"
            self.result_txt.color = (120, 235, 140) if ok else (255, 90, 70)
            self.result_txt.font_size = 96 * max(0.05, p)
            self.result_txt.draw()
