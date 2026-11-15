"""
Scene 4 - Enjoying the meal, then the QTE that starts the fight.

Story beats (from the pre-production report, with the shared-fries set-up):
  1. Sean and Jayvee sit down with their food.
  2. Jayvee suggests pouring their fries together to share (he wants more).  Sean agrees: "the nuggets are MINE".
  3. They eat until a single fry is left.  Jayvee goes for it but Sean snatches it - Jayvee is furious.
  4. Jayvee notices the nugget in Sean's box and reaches across the table to steal it -> QTE (press SPACE).
       The camera zooms in on the nugget box.  Jayvee's hand creeps towards it as the timer runs down while
       Sean's hand waits on the other side.
       pass -> Sean's hand slaps Jayvee's away and the retro-arcade fight starts.
       fail -> Jayvee's hand grabs the nugget and pulls it off screen; the camera zooms back out on Jayvee
               holding it, and the fight starts with Sean at half health.
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from ..common import make_camera, img, Sfx, DialogueBar, Particles, ease_back, lerp, S4_DIR

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# --- layout ---
SEAN_X, JAY_X, SEAT_Y = 590.0, 1290.0, 150.0     # SEAT_Y = floor line the chair legs / shoes stand on
SIT_SCALE = 1.55
TABLE_X = 930.0                           # table is a pre-drawn PNG (assets/images/s4/table_toon.png), centred here
TABLE_SCALE = 0.92
FLOOR_Y = SEAT_Y + 10                     # where the pedestal base touches the floor
SURF_FRONT = FLOOR_Y + 193                # top surface: front edge height ...
SURF_BACK = FLOOR_Y + 299                 # ... and back edge height (measured from table_toon.png)
SEAN_MEAL_X, JAY_MEAL_X = 750.0, 1120
TRAY_X = TABLE_X                          # tray: dead centre, near the front edge
TRAY_D = 0.12
PILE_LIFT = 14.0                          # pixels the fries pile sits above the tray base (raise to move it up)
FRY_LIE_ANGLE, FRY_LIE_DX, FRY_LIE_Y = 40.0, 0.0, 26.0   # last fry: angle (90 = horizontal), x offset, height above the tray base
NUGGET_X, NUGGET_D = 795.0, 0.45          # nugget box: Sean's side, between his burger and the fries carton
TRAY_SCALE = 0.70
SEAN_CARTON_X, JAY_CARTON_X = 835.0, 1005.0
SEAN_DRINK_X, JAY_DRINK_X = 760.0, 1080.0   # behind the burgers, beside the cartons
TOSS_VX, TOSS_VY, TOSS_G, TOSS_T = 1250.0, 900.0, 1800.0, 0.85     # empty cartons flying off screen
STAND_SCALE, STAND_DX = 1.35, 10.0            # Jayvee standing with the nugget: size, and x offset from his seat
ANGRY_OFFSET = (140.0, 500.0)             # angry mark: right of Jayvee's head, above the ear
ANGRY_SCALE = 0.9

SEAN_POSE = {"idle": 0, "fry": 1, "shield": 2, "surprised": 3, "fist": 4}
JAY_POSE = {"idle": 0, "angry": 1, "reach": 2, "grin": 3, "eat": 4, "nugget": 5}

# --- QTE close-up ---
QTE_ZOOM_IN, QTE_WINDOW, QTE_ZOOM_OUT = 0.8, 2.0, 0.8     # seconds
QTE_STEP_WINDOWS = (1.4, 1.2, 1.0)                         # per-key reaction windows: A (1.4s), D (1.2s), SPACE (1.0s)
QTE_PASS_T, QTE_FAIL_T = 1.3, 1.25                        # length of the slap / grab animation
QTE_ZOOM = 3.4                                            # camera zoom: the view is just the table
QTE_FOCUS = (920.0, 385.0)                                # world point the zoomed camera is centred on
NUG_LIFT = 50.0                                           # nugget height above the table surface (for the hands)
HAND_SCALE = 0.50                                         # world scale of the hand PNGs
JAY_HAND_ANCHOR = (180, 255)      # px in hand_jayvee*.png (from top-left) that lands on the nugget
SEAN_HAND_ANCHOR = (500, 215)     # px in hand_sean.png: the palm
JAY_FINGER_DX = 105               # px from Jayvee's anchor to his fingertips (so the slap meets them)
HAND_START_DX = 450.0             # Jayvee's hand starts this far right of the nugget (off screen)
SEAN_WAIT_DX = -110.0             # Sean's palm waits this far left of the nugget
QTE_SEQUENCE = [arcade.key.A, arcade.key.D, arcade.key.SPACE]
QTE_LABELS = ["A", "D", "SPACEBAR"]

SCRIPT = [
    dict(kind="say", who="Sean", text="Whew, kitchen shift is finally over!", sean="idle", jay="idle"),
    dict(kind="say", who="Jayvee", text="Awesome! Let's eat, I'm starving!", sean="idle", jay="grin"),
    dict(kind="pour"),
    dict(kind="eat"),
    # The Snatch: Jayvee reaches, Sean snatches it!
    dict(kind="say", who="Jayvee", text="The last fry! Mine!", sean="idle", jay="reach"),
    dict(kind="say", who="Sean", text="Too slow!", sean="fry", jay="angry", take_fry=True),
    # Storyboard Panel 2:
    dict(kind="say", who="Jayvee", text="Did you just eat MY last fry?!", sean="fry", jay="angry"),
    dict(kind="say", who="Sean", text="Noo~ That's my last fry~", sean="fry", jay="angry"),
    dict(kind="say", who="Jayvee", text="Then that last nugget is MINE!", sean="surprised", jay="reach"),
    dict(kind="say", who="Sean", text="DON'T TOUCH IT!", sean="fist", jay="grin"),
    dict(kind="qte"),
]
# after the QTE only Sean speaks, then the game goes straight on to the fight
PASS_LINES = [
    dict(kind="say", who="Sean", text="Not today! Hands off my nugget!", sean="shield", jay="angry", end=True),
]
FAIL_LINES = [
    dict(kind="say", who="Sean", text="Give it BACK! You're in big trouble!", sean="shield", jay="nugget", end=True),
]


class HandSprite:
    """A big arm + hand PNG drawn so that one anchor pixel lands on a world point."""

    def __init__(self, name, anchor, stretch=None):
        """stretch=(x0, x1, extra): the forearm strip x0..x1 (px) is stretched by `extra` px, so the arm stays
        attached to the screen edge however far the hand is from it (the sleeve / torso end is pushed off screen)."""
        pil = Image.open(os.path.join(S4_DIR, name + ".png")).convert("RGBA")
        ax, ay = anchor
        if stretch:
            x0, x1, extra = stretch
            w, h = pil.size
            out = Image.new("RGBA", (w + extra, h), (0, 0, 0, 0))
            out.paste(pil.crop((0, 0, x0, h)), (0, 0))
            out.paste(pil.crop((x0, 0, x1, h)).resize((x1 - x0 + extra, h), Image.LANCZOS), (x0, 0))
            out.paste(pil.crop((x1, 0, w, h)), (x1 + extra, 0))
            pil = out
            if ax > x1:
                ax += extra
        self.tex = arcade.Texture(pil)
        self.w, self.h = pil.size
        self.ax, self.ay = ax, ay

    def draw(self, x, y, scale=1.0, alpha=255):
        arcade.draw_texture_rect(self.tex, arcade.rect.LBWH(x - self.ax * scale, y - (self.h - self.ay) * scale,
                                                            self.w * scale, self.h * scale), alpha=int(alpha))


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = max(0.0, min(1.0, t))
    return t * t * t


def ease_io(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class DiningView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpeg")).convert("RGBA"))
        self.sean = [img(f"sean_sit_{i}") for i in range(5)]
        self.jay = [img(f"jayvee_sit_{i}") for i in range(5)]
        # Jayvee after a failed QTE: he has stood up and holds the nugget
        self.jay.append(img("jayvee_fight_8"))      # standing, holding the stolen nugget (he stands up for the fight)
        self.hand_open = HandSprite("hand_jayvee", JAY_HAND_ANCHOR, stretch=(340, 420, 700))
        self.hand_grab = HandSprite("hand_grab_jayvee", JAY_HAND_ANCHOR, stretch=(340, 420, 700))
        self.hand_sean = HandSprite("hand_sean", SEAN_HAND_ANCHOR, stretch=(200, 340, 700))
        self.fx = Particles()
        self.table = img("table_toon")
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
                       "crowd_background_noise.wav", "s4_round.wav", "click.wav", "tray_block_sound.wav", "s4_whiff.wav",
                       "s4_splash.wav")
        self.crowd = None

        self.steps = list(SCRIPT)
        self.i = 0
        self.t = 0.0              # time inside the current step
        self.clock = 0.0
        self.sean_pose = "idle"
        self.jay_pose = "idle"
        self.cartons = "full"     # "full" -> "empty"
        self.toss_t = 0.0         # time since the empty cartons were thrown away
        self.pile_scale = 0.0     # 0 = no fries on the tray yet
        self.fry_left = False
        self.nugget_here = True
        self.angry_on = False
        self.ate = 0
        self.burger_scale = 1.0
        self.soda_tilt = 0.0
        self.steam_timer = 0.0
        self.slash_t = 0.0
        self.burger_bites = 0
        self.soda_fizz_done = False
        self.fries_crumb_done = False
        self.leaving = False
        self.handicap = False
        self.fade = 255.0
        self.shake = 0.0
        self.qte_phase = None
        self.qte_t = 0.0
        self.qte_result = None    # True / False
        self.zoom_k = 0.0         # 0 = normal view, 1 = fully zoomed on the nugget box
        self.nug_x = NUGGET_X
        self.nug_y = self._surface_y(NUGGET_D) + NUG_LIFT
        self.jx = self.nug_x + HAND_START_DX     # world x of Jayvee's hand anchor
        self.sx = self.nug_x + SEAN_WAIT_DX      # world x of Sean's palm anchor
        self.sx0 = self.sx
        self.hit_x = self.jx
        self.grab = False
        self.slapped = False

        self.qte_title = arcade.Text("", W / 2, H - 100, ui.WHITE, font_size=64, font_name=FONT_BOLD,
                                     anchor_x="center", anchor_y="center")
        self.qte_sub = arcade.Text("Block the theft!", W / 2, H - 160, ui.GOLD, font_size=26, font_name=FONT_BOLD,
                                   anchor_x="center", anchor_y="center")
        self.result_txt = arcade.Text("", W / 2, 820.0, ui.WHITE, font_size=84, font_name=FONT_BOLD,
                                      anchor_x="center", anchor_y="center")
        self.qte_step = 0
        self.qte_step_t = 0.0
        self.qte_key_t = 0.0
        self.qte_keycaps = {k: ui.key_cap(k, 62) for k in ("A", "D", "SPACEBAR")}
        self.qte_actions = {
            0: arcade.Text("REACT!", W / 2, 735, ui.GOLD, font_size=24, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
            1: arcade.Text("INTERCEPT!", W / 2, 735, (120, 220, 255), font_size=24, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
            2: arcade.Text("SLAP!", W / 2, 735, (255, 90, 70), font_size=28, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
        }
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
                self.slash_t = 0.65
                self.shake = 0.22
                self.sfx.play("tray_block_sound", 0.9)
                self.fx.burst(TRAY_X, self._surface_y(TRAY_D) + 15, 30,
                              [(255, 255, 255), (130, 235, 255), (255, 215, 70)],
                              speed=(220, 650), life=(0.5, 0.9), size=(4, 10), gravity=450)
            self.bar.say(s["who"], s["text"])
        elif s["kind"] == "pour":
            self.sfx.play("s4_pour", 0.8)
        elif s["kind"] == "eat":
            self.ate = 0
            self.burger_scale = 1.0
            self.soda_tilt = 0.0
            self.burger_bites = 0
            self.soda_fizz_done = False
            self.fries_crumb_done = False
        elif s["kind"] == "qte":
            self.qte_phase = "zoomin"
            self.qte_t = 0.0
            self.qte_step = 0
            self.qte_step_t = 0.0
            self.qte_key_t = 0.0
            self.sean_pose, self.jay_pose = "surprised", "grin"
            self.angry_on = False
            self.sfx.play("s4_qte", 0.9)
            self.shake = 0.15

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
        if self.step["kind"] == "qte" and self.qte_phase == "window":
            expected = QTE_SEQUENCE[self.qte_step]
            if symbol == expected:
                self.qte_step += 1
                self.qte_step_t = 0.0
                self.qte_key_t = 0.0
                if self.qte_step == 1:
                    self.sfx.play("click", 0.9)
                    self.shake = 0.08
                    self.fx.burst(self.sx + 40, self.nug_y, 8, [(255, 236, 120), (255, 255, 255)], speed=(100, 300), size=(4, 8))
                elif self.qte_step == 2:
                    self.sfx.play("tray_block_sound", 0.8)
                    self.shake = 0.12
                    self.fx.burst(self.sx + 70, self.nug_y, 14, [(120, 220, 255), (255, 255, 255)], speed=(140, 400), size=(5, 10))
                elif self.qte_step >= len(QTE_SEQUENCE):
                    self._qte_finish(True)
            elif symbol in (arcade.key.W, arcade.key.A, arcade.key.S, arcade.key.D, arcade.key.SPACE,
                            arcade.key.F, arcade.key.E, arcade.key.ENTER):
                # Wrong key pressed: 0.20s time penalty on current step + whiff sound
                self.sfx.play("s4_whiff", 0.6)
                win_dur = QTE_STEP_WINDOWS[self.qte_step]
                self.qte_step_t = min(win_dur, self.qte_step_t + 0.20)
                self.shake = 0.10
                if self.qte_step_t >= win_dur:
                    self._qte_finish(False)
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
        self.hit_x = self.jx
        self.sx0 = self.sx
        if passed:
            self.sfx.play("s4_qte_ok", 0.9)
            self.sean_pose, self.jay_pose = "shield", "angry"
            self.angry_on = True
            self.slapped = False
        else:
            self.nugget_here = False          # the nugget leaves the box in Jayvee's fist
            self.grab = True
            self.sfx.play("s4_hit", 0.7)
            self.sean_pose, self.jay_pose = "surprised", "nugget"
            self.shake = 0.3

    # ------------------------------------------------------------------ update
    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.clock += dt
        self.t += dt
        self.bar.update(dt)
        self.shake = max(0.0, self.shake - dt)
        self.fx.update(dt)

        if self.slash_t > 0:
            self.slash_t = max(0.0, self.slash_t - dt)

        # Hot food steam rising gently from burgers and fries
        self.steam_timer += dt
        if self.steam_timer >= 0.10:
            self.steam_timer = 0.0
            if self.burger_scale > 0.05:
                for mx in (SEAN_MEAL_X, JAY_MEAL_X):
                    self.fx.burst(mx + random.uniform(-16, 16), self._surface_y(0.10) + 16, 1,
                                  [(255, 255, 255), (245, 242, 240)],
                                  speed=(12, 32), life=(0.8, 1.4), size=(6, 12), gravity=-45, spread=(75, 105))
            if self.pile_scale > 0.1:
                self.fx.burst(TRAY_X + random.uniform(-28, 28), self._surface_y(TRAY_D) + 24, 1,
                              [(255, 255, 255), (255, 250, 235)],
                              speed=(12, 35), life=(0.8, 1.4), size=(6, 13), gravity=-45, spread=(75, 105))

        kind = self.step["kind"]
        if kind == "pour":
            if self.t > 0.8 and self.cartons == "full":
                self.cartons = "empty"
            if self.cartons == "empty":
                self.toss_t = max(0.0, self.t - 1.2)
                if self.toss_t >= TOSS_T:
                    self.cartons = "gone"
            self.pile_scale = ease_back((self.t - 0.7) / 0.7) if self.t > 0.7 else 0.0
            if self.t >= 2.4:
                self._advance()
        elif kind == "eat":
            # Phase 1: Burgers (0.0s <= t < 1.8s)
            if self.t < 1.8:
                self.burger_scale = max(0.0, 1.0 - (self.t / 1.5))
                self.soda_tilt = 0.0
                self.pile_scale = 1.0
                chew = int(self.t * 4) % 2 == 0
                self.sean_pose = "fist" if chew else "idle"
                self.jay_pose = "eat" if chew else "idle"

                # Multiple bite crumb bursts
                bite_times = [0.15, 0.65, 1.15]
                if self.burger_bites < len(bite_times) and self.t >= bite_times[self.burger_bites]:
                    self.burger_bites += 1
                    self.sfx.play("character_eating_sound", 0.75)
                    for mx in (SEAN_MEAL_X, JAY_MEAL_X):
                        self.fx.burst(mx, self._surface_y(0.10) + 12, 10,
                                      [(220, 170, 70), (190, 130, 45), (250, 215, 130)],
                                      speed=(60, 200), life=(0.5, 0.9), size=(4, 7), gravity=450)
            # Phase 2: Sodas (1.8s <= t < 3.5s)
            elif self.t < 3.5:
                self.burger_scale = 0.0
                tilt_prog = math.sin((self.t - 1.8) / 1.7 * math.pi)
                self.soda_tilt = tilt_prog * 16.0
                self.pile_scale = 1.0
                self.sean_pose = "idle"
                self.jay_pose = "idle"
                if self.t >= 1.9 and not self.soda_fizz_done:
                    self.soda_fizz_done = True
                    self.sfx.play("s4_splash", 0.75)
                # Continuous carbonation fizz bubbles from lids
                for dx in (SEAN_DRINK_X, JAY_DRINK_X):
                    self.fx.burst(dx + random.uniform(-6, 6), self._surface_y(0.72) + 38, 1,
                                  [(255, 255, 255), (170, 220, 255), (210, 240, 255)],
                                  speed=(20, 65), life=(0.4, 0.8), size=(3, 6), gravity=-140, spread=(70, 110))
            # Phase 3: Shared Fries (3.5s <= t < 5.2s)
            else:
                self.burger_scale = 0.0
                self.soda_tilt = 0.0
                chew = int(self.t * 5) % 2 == 0
                self.sean_pose = "fry" if chew else "idle"
                self.jay_pose = "eat" if chew else "idle"
                if self.t < 4.4:
                    self.pile_scale = 0.45
                    if self.t >= 3.55 and not self.fries_crumb_done:
                        self.fries_crumb_done = True
                        self.sfx.play("character_eating_sound", 0.75)
                        self.fx.burst(TRAY_X, self._surface_y(TRAY_D) + 15, 12,
                                      [(255, 215, 80), (230, 175, 40)],
                                      speed=(80, 220), life=(0.5, 0.9), size=(4, 8), gravity=500)
                else:
                    self.pile_scale = 0.0
                    self.fry_left = True
                    if self.t >= 4.45 and self.ate == 0:
                        self.ate = 1
                        self.sfx.play("character_eating_sound", 0.75)
                        self.fx.burst(TRAY_X, self._surface_y(TRAY_D) + 15, 10,
                                      [(255, 215, 80), (230, 175, 40)],
                                      speed=(60, 180), life=(0.5, 0.9), size=(4, 7), gravity=500)
            if self.t >= 5.2:
                self.sean_pose = self.jay_pose = "idle"
                self._advance()
        elif kind == "qte":
            self._update_qte(dt)

        if self.leaving:
            self.fade = min(255.0, self.fade + 420 * dt)
            if self.fade >= 255.0:
                from ..transition import VsView          # retro "VS" transition, then the fight
                self.window.show_view(VsView(self.handicap))
        else:
            self.fade = max(0.0, self.fade - 420 * dt)

    def _update_qte(self, dt):
        self.qte_t += dt
        t = self.qte_t
        nx, ny = self.nug_x, self.nug_y
        wait = nx + SEAN_WAIT_DX
        if self.qte_phase == "zoomin":
            self.zoom_k = ease_out(t / QTE_ZOOM_IN)
            self.jx = nx + HAND_START_DX
            self.sx = lerp(wait - 250, wait, self.zoom_k)
            if t >= QTE_ZOOM_IN:
                self.qte_phase, self.qte_t = "window", 0.0
                self.qte_step = 0
                self.qte_step_t = 0.0
                self.qte_key_t = 0.0
        elif self.qte_phase == "window":
            self.zoom_k = 1.0
            self.qte_step_t += dt
            self.qte_key_t += dt
            win_dur = QTE_STEP_WINDOWS[min(len(QTE_STEP_WINDOWS) - 1, self.qte_step)]
            p = min(1.0, self.qte_step_t / win_dur)

            # Jayvee's hand lunges in 3 stages:
            # Stage 0 (A): starts at +450px -> moves to +280px
            # Stage 1 (D): starts at +280px -> moves to +130px
            # Stage 2 (SPACE): starts at +130px -> moves to 0px (directly on nugget)
            jx_stages = [(nx + HAND_START_DX, nx + 280.0), (nx + 280.0, nx + 130.0), (nx + 130.0, nx)]
            sx_stages = [wait, wait + 40.0, wait + 85.0]

            idx = min(len(jx_stages) - 1, self.qte_step)
            x0, x1 = jx_stages[idx]
            self.jx = lerp(x0, x1, p ** 1.3)
            self.sx = sx_stages[idx] + math.sin(self.clock * 9) * 4

            if self.qte_step_t >= win_dur:
                self._qte_finish(False)
        elif self.qte_phase == "result":
            self.zoom_k = 1.0
            if self.qte_result:
                self._update_slap(t, nx, ny)
            else:
                self._update_grab(t, nx, wait)
            if t >= (QTE_PASS_T if self.qte_result else QTE_FAIL_T):
                self.qte_phase, self.qte_t = "zoomout", 0.0
        elif self.qte_phase == "zoomout":
            self.zoom_k = 1.0 - ease_io(t / QTE_ZOOM_OUT)
            if t >= QTE_ZOOM_OUT:
                self.zoom_k = 0.0
                self.qte_phase = None
                self.grab = False
                self.steps = self.steps[: self.i + 1] + (PASS_LINES if self.qte_result else FAIL_LINES)
                self._advance()

    def _update_slap(self, t, nx, ny):
        """Sean's palm shoots out, meets Jayvee's fingertips, and Jayvee's hand is batted back off screen."""
        contact = self.hit_x - JAY_FINGER_DX * HAND_SCALE - 6
        if t < 0.10:
            self.sx = lerp(self.sx0, contact, ease_out(t / 0.10))
            self.jx = self.hit_x
        else:
            if not self.slapped:
                self.slapped = True
                self.shake = 0.3
                self.fx.burst(contact + 30, ny, 26, [(255, 255, 255), (255, 236, 120), (255, 160, 60)],
                              speed=(200, 700), size=(8, 18), gravity=200)
                self.sfx.play("s4_hit", 0.9)
            out = ease_in((t - 0.10) / 0.5)
            self.jx = self.hit_x + out * 1100
            self.sx = contact + min(40.0, (self.jx - self.hit_x) * 0.15)
            if t > 0.65:
                self.sx = (contact + 40.0) - ease_io((t - 0.65) / 0.5) * 700

    def _update_grab(self, t, nx, wait):
        """Jayvee's fist closes on the nugget and drags it off screen to the right; Sean's palm drops away."""
        if t < 0.30:
            self.jx = nx
        else:
            self.jx = nx + ease_in((t - 0.30) / 0.55) * 1100
        self.sx = self.sx0 - ease_io((t - 0.35) / 0.6) * 650

    # ------------------------------------------------------------------ draw
    def _apply_camera(self):
        """World camera: eases from the full 1920x1080 view to a zoom on the nugget box."""
        k = self.zoom_k
        fx, fy = QTE_FOCUS
        cx, cy = lerp(W / 2, fx, k), lerp(H / 2, fy, k)
        if self.shake > 0:
            amp = 8 * min(1.0, self.shake / 0.2) * (0.5 if k > 0 else 1.0)
            cx, cy = cx + random.uniform(-amp, amp), cy + random.uniform(-amp, amp)
        self.camera.zoom = lerp(1.0, QTE_ZOOM, k)
        self.camera.position = (cx, cy)
        self.camera.use()

    def _screen_camera(self):
        self.camera.zoom = 1.0
        self.camera.position = (W / 2, H / 2)
        self.camera.use()

    def on_draw(self):
        self.clear()
        self._apply_camera()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        ui.draw_gradient(0, 0, W, H, (24, 14, 8, 120), (24, 14, 8, 30))
        ui.draw_vignette()

        self._draw_floor_shadows()

        breathe = math.sin(self.clock * 2.4) * 3
        sp = self.sean[SEAN_POSE[self.sean_pose]]
        jp = self.jay[JAY_POSE[self.jay_pose]]
        # the newer sit_4 sprites were drawn on a bigger canvas: match their body height to the others
        sp.draw(SEAN_X, SEAT_Y + breathe, SIT_SCALE * self.sean[0].body_h / sp.body_h)
        if self.jay_pose == "nugget":
            jp.draw(JAY_X + STAND_DX, SEAT_Y + 6 + breathe * 0.4, STAND_SCALE, flip=True)
        else:
            jp.draw(JAY_X, SEAT_Y - breathe * 0.6, SIT_SCALE * self.jay[0].body_h / jp.body_h, flip=True)
        if self.angry_on:
            k = 1.0 + 0.14 * math.sin(self.clock * 16)
            self.angry.draw_center(JAY_X + ANGRY_OFFSET[0] + random.uniform(-1, 1), SEAT_Y + ANGRY_OFFSET[1], ANGRY_SCALE * k)

        self._draw_table()
        self._draw_props()
        self._draw_slash()
        self._draw_hands()
        self.fx.draw()

        # ---- screen space (no zoom): tint, dialogue, QTE prompt, fade
        self._screen_camera()
        if self.qte_phase in ("zoomin", "window"):
            a = int((22 + 14 * math.sin(self.clock * 14)) * (self.zoom_k if self.qte_phase == "zoomin" else 1.0))
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (190, 20, 20, a))
        if self.step["kind"] == "say":
            self.bar.draw()
        elif self.step["kind"] == "qte":
            self._draw_qte()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))

    def _draw_slash(self):
        if self.slash_t <= 0:
            return
        prog = 1.0 - self.slash_t / 0.65
        alpha = int(255 * (1.0 - prog))
        ty = self._surface_y(TRAY_D) + 15
        x1, y1 = TRAY_X - 220, ty - 30
        x2, y2 = TRAY_X + 220, ty + 50

        # Layer 1: Wide electric cyan glow
        arcade.draw_line(x1, y1, x2, y2, (80, 225, 255, int(alpha * 0.60)), 24)
        # Layer 2: Radiant cyan line
        arcade.draw_line(x1, y1, x2, y2, (140, 240, 255, int(alpha * 0.85)), 12)
        # Layer 3: Sharp pure white core blade
        arcade.draw_line(x1, y1, x2, y2, (255, 255, 255, alpha), 4)

        # Center flash impact star with cross flare
        flash_r = max(2.0, 22.0 * (1.0 - prog))
        arcade.draw_circle_filled(TRAY_X, ty + 10, flash_r, (255, 255, 255, alpha))
        if prog < 0.45:
            k = (1.0 - prog / 0.45) * 35.0
            arcade.draw_line(TRAY_X - k, ty + 10, TRAY_X + k, ty + 10, (255, 255, 255, alpha), 3)
            arcade.draw_line(TRAY_X, ty + 10 - k, TRAY_X, ty + 10 + k, (255, 255, 255, alpha), 3)

    def _draw_hands(self):
        if self.step["kind"] != "qte" or self.qte_phase is None:
            return
        alpha = 255 * min(1.0, self.zoom_k * 1.8)
        if alpha <= 0:
            return
        y = self.nug_y
        self.hand_sean.draw(self.sx, y + 4, HAND_SCALE, alpha)
        if self.grab:
            pop = 1.0 + 0.14 * max(0.0, 1 - self.qte_t / 0.18) if self.qte_phase == "result" else 1.0
            self.hand_grab.draw(self.jx, y, HAND_SCALE * pop, alpha)
        else:
            self.hand_open.draw(self.jx, y, HAND_SCALE, alpha)

    def _draw_floor_shadows(self):
        """Contact shadows so the chairs and the table base sit on the floor (drawn under everything)."""
        for x in (SEAN_X, JAY_X):
            arcade.draw_ellipse_filled(x, SEAT_Y + 4, 400, 64, (12, 6, 2, 70))
            arcade.draw_ellipse_filled(x, SEAT_Y + 4, 270, 40, (12, 6, 2, 95))
        # soft shadow the table top throws on the floor + a tight one under the base
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 16, 520, 80, (12, 6, 2, 60))
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 4, 330, 46, (12, 6, 2, 110))

    def _draw_table(self):
        self.table.draw(TABLE_X, FLOOR_Y, TABLE_SCALE)

    def _shadow(self, x, y, w):
        arcade.draw_ellipse_filled(x, y, w, w * 0.16, (30, 16, 8, 90))

    def _surface_y(self, d: float) -> float:
        """Table-top height for a depth d: 0 = front edge, 1 = back edge."""
        return lerp(SURF_FRONT, SURF_BACK, d)

    def _draw_props(self):
        """Everything standing on the table top, drawn back row first so the front items overlap them."""
        items = []                                   # (depth, draw function)

        def add(d, x, im, scale, shadow_w, **kw):
            y = self._surface_y(d) - 4 + kw.pop("dy", 0.0)
            def f(im=im, x=x, y=y, scale=scale, kw=kw, sw=shadow_w):
                if sw:
                    self._shadow(x, y - 2, sw)
                im.draw(x, y, scale, **kw)
            items.append((d, f))

        # each person's own meal: burger in front, drink behind it, fries carton at the back (like a meal set)
        if self.burger_scale > 0.02:
            add(0.10, SEAN_MEAL_X, self.burger, 0.26 * self.burger_scale, 130 * self.burger_scale)
            add(0.10, JAY_MEAL_X, self.burger, 0.26 * self.burger_scale, 130 * self.burger_scale)
        add(0.72, SEAN_DRINK_X, self.drink, 0.21, 52, angle=-self.soda_tilt)
        add(0.72, JAY_DRINK_X, self.drink, 0.21, 52, angle=self.soda_tilt)
        if self.nugget_here:
            add(NUGGET_D, NUGGET_X, self.nuggets, 0.38, 125)
        # shared tray in the middle
        add(TRAY_D, TRAY_X, self.tray, TRAY_SCALE, 340)
        if self.pile_scale > 0:
            add(TRAY_D - 0.02, TRAY_X, self.pile, 112 / self.pile.body_h * self.pile_scale, 0, dy=PILE_LIFT)
        if self.fry_left and self.pile_scale == 0:
            # the single left-over fry lies flat on the tray (rotated about its centre, so draw_center)
            fy = self._surface_y(TRAY_D) + FRY_LIE_Y
            items.append((TRAY_D - 0.02, lambda fy=fy: self.fry.draw_center(
                TRAY_X + FRY_LIE_DX, fy, 60 / self.fry.body_h, angle=FRY_LIE_ANGLE)))
        # fries cartons: full until poured, then tossed away off screen
        if self.cartons == "full":
            add(0.78, SEAN_CARTON_X, self.carton_full, 0.27, 90)
            add(0.78, JAY_CARTON_X, self.carton_full, 0.27, 90)
        elif self.cartons == "empty":
            ct = self.toss_t
            for x0, d in ((SEAN_CARTON_X, -1), (JAY_CARTON_X, 1)):
                y0 = self._surface_y(0.78) - 4
                if ct <= 0:
                    add(0.78, x0, self.carton_empty, 0.53, 90, angle=-18 * d)
                else:
                    x = x0 + d * TOSS_VX * ct
                    y = y0 + TOSS_VY * ct - 0.5 * TOSS_G * ct * ct
                    items.append((2.0, lambda x=x, y=y, d=d, ct=ct:
                                  self.carton_empty.draw(x, y, 0.53, angle=-18 * d + d * 900 * ct)))
        for _, f in sorted(items, key=lambda it: -it[0]):
            f()

    def _draw_qte(self):
        """Screen-space QTE UI: one-by-one sequential pop-in with shrinking countdown ring."""
        ph = self.qte_phase
        if ph == "window":
            win_dur = QTE_STEP_WINDOWS[min(len(QTE_STEP_WINDOWS) - 1, self.qte_step)]
            frac = max(0.0, 1.0 - self.qte_step_t / win_dur)
            cx, cy = W / 2, 820.0
            pulse = 1 + 0.03 * math.sin(self.clock * 16)

            # Central circular backing
            arcade.draw_circle_filled(cx, cy, 112, (10, 12, 24, 220))

            # Shrinking countdown ring (Gold -> Red when urgent)
            ring_col = (255, 214, 60, 255) if frac > 0.35 else (255, 80, 60, 255)
            if frac > 0:
                arcade.draw_arc_outline(cx, cy, 228 * pulse, 228 * pulse, ring_col, 0, 360 * frac, 10)

            # Draw the active keycap - pops in synchronously with the ring
            if self.qte_step < len(QTE_SEQUENCE):
                curr_key = QTE_LABELS[self.qte_step]
                tex, tw = self.qte_keycaps[curr_key]
                pop = ease_back(min(1.0, self.qte_key_t / 0.15))
                pop_scale = max(0.01, pop) * (1.0 + 0.02 * math.sin(self.clock * 10))
                arcade.draw_texture_rect(tex, arcade.rect.XYWH(cx, cy, tex.width * pop_scale, tex.height * pop_scale))

                # Action callout text directly below the keycap (REACT! -> INTERCEPT! -> SLAP!)
                action_txt = self.qte_actions[self.qte_step]
                action_txt.x = cx
                action_txt.y = cy - 85
                action_txt.draw()

        elif ph == "result":
            p = ease_back(self.qte_t / 0.3)
            ok = self.qte_result
            self.result_txt.text = "BLOCKED!" if ok else "TOO SLOW!"
            self.result_txt.color = (120, 235, 140) if ok else (255, 90, 70)
            self.result_txt.font_size = 84 * max(0.05, p)
            self.result_txt.y = 820.0
            self.result_txt.draw()
