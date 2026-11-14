"""
Scene 4 - the 1v1 fight (Sean vs Jayvee) in the retro 16-bit arena.

How it plays (matches the pre-production report):
  * Jayvee throws restaurant items at Sean across the checkered floor.  Sean holds a red tray and the
    player moves it UP / DOWN between three heights (W / S or the arrow keys) to deflect each item.
  * Deflecting an item prevents damage and charges the Super Meter; a missed item costs health.
  * Extra: TRAY BASH (F).  Pressed just as an item arrives it is a PARRY - the item is sent back at Jayvee
    for a big meter gain.  Pressed with nothing coming it whiffs and leaves the tray lowered for a moment.
  * The meter drains slowly if the player stops making plays.  At 100 an aura appears; SPACE then launches
    the "McD-Chair Slam" ultimate which is the only thing that can finish Jayvee.
  * 60 second limit: run out of time (or health) and Jayvee wins -> game over.

All the numbers worth tuning are at the top of this file.
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT, FONT_BOLD
from s4_common import (make_camera, img, Sfx, Particles, ease_back, lerp, IMAGE_DIR, S4_DIR)

W, H = SCREEN_WIDTH, SCREEN_HEIGHT

# ------------------------------------------------------------------ tuning
FIGHT_SECONDS = 60.0         # round timer
SEAN_MAX_HP = 100.0
HANDICAP_HP = 65.0           # Sean's health when the QTE was failed
HIT_DAMAGE = 10.0            # health lost when an item gets through
METER_MAX = 100.0
BLOCK_METER = 6.0            # normal tray block
PARRY_METER = 11.0           # well-timed tray bash
HIT_METER_LOSS = 10.0        # meter lost when Sean is hit
METER_DECAY = 3.0            # per second ...
METER_DECAY_DELAY = 2.0      # ... once this many seconds pass without a block / parry
JAY_REFLECT_DAMAGE = 8.0     # damage to Jayvee from a reflected item
JAY_FLOOR = 20.0             # reflected items cannot take Jayvee below this %, only the ultimate can
THROW_GAP_START = 1.15       # seconds between throws at the start of the round ...
THROW_GAP_END = 0.60         # ... and at the end
ITEM_SPEED = (900.0, 1160.0) # px/s (fast, because the fighters are far apart); ramps up by +45% over the round
SPEED_RAMP = 0.45
WIND_UP = 0.20               # Jayvee's throw telegraph (seconds)
WIND_UP_HEAVY = 0.38         # extended telegraph window for heavy unblockable items (danger tell)
LANE_COOLDOWN = 0.13         # seconds before the tray can change height again
DOUBLE_FROM = 0.45           # round progress after which Jayvee may throw two items in a row ...
DOUBLE_CHANCE = 0.5          # ... with this chance, the second one in a different lane
DOUBLE_DELAY = 0.40          # seconds between the two items of a double throw
TRICK_FROM = 0.30            # round progress after which Jayvee may throw trick items (curve / arc)
TRICK_CHANCE = 0.40          # chance that a throw is a trick throw after TRICK_FROM
ARC_HEIGHT = 140.0           # vertical apex height offset for high lob throws
HEAVY_CHIP = 5.0             # heavy (red-ringed) items punch through a plain block for this much damage;
                             # only a PARRY stops them cleanly
PARRY_WINDOW = 0.18          # how long a tray bash can parry
PARRY_REACH = 260.0          # an item this close (px) to the tray can be parried
BASH_COOLDOWN = 0.55         # tray is lowered (can't block) after a whiffed bash
LANE_REPEAT = 0.0            # (taps only)
EXHAUST_DUR = 2.5            # Jayvee finish window duration (seconds)
RECOVER_HP = 30.0            # Jayvee health restored if kill window missed / QTE failed
PENALTY_METER = 50.0         # Sean's meter level after QTE failure
LIFT_TIME = 2.2              # Time limit for space-spam chair lift QTE
LIFT_TAP_GAIN = 0.16         # Progress gain per space tap
LIFT_DECAY = 0.28            # Progress decay per second during lift QTE
SEAN_EXHAUST_DUR = 2.6       # Sean exhausted recovery duration after failed QTE

# ------------------------------------------------------------------ layout
SEAN_X, JAY_X, GROUND_Y = 260.0, 1660.0, 120.0      # fighters stand almost at the screen edges
CHAIR_FLIGHT = 0.55                                # seconds the thrown chair takes to reach Jayvee
FIGHT_SCALE = 1.75
LANE_Y = (GROUND_Y + 125, GROUND_Y + 235, GROUND_Y + 365)        # tray centre: low, middle, high
HIT_X = SEAN_X + 150.0
JAY_HIT_X = JAY_X - 130.0

INTRO, PLAY, INTERMISSION, ULT, LOSE = range(5)

# items Jayvee throws: (image, scale, spin deg/s, heavy)
ITEMS = (("soda_pixel", 1.05, 380.0, True), ("trash_burger", 0.62, -300.0, False), ("trash_bottle", 0.42, 520.0, False))


class FightView(arcade.View):
    def __init__(self, handicap: bool = False):
        super().__init__()
        self.camera = make_camera()
        self.handicap = handicap
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_fight.jpeg")).convert("RGBA"))

        # sprites -------------------------------------------------------------------------
        self.s_tray = [img(f"sean_tray_{i}") for i in range(8)]
        self.s_fight = [img(f"sean_fight_{i}") for i in range(8)]
        self.j = [img(f"jayvee_fight_{i}") for i in range(8)]
        self.k_tray = self.s_fight[0].body_h / self.s_tray[7].body_h      # both sets drawn at the same height
        self.j_feet = (self.j[0].ax, self.j[0].ay)
        self.b_round, self.b_ko = img("banner_round1"), img("banner_ko")
        self.b_max, self.b_slam = img("banner_max"), img("banner_slam")
        self.chair = img("chair_tipped")
        self.splash = img("fx_splash")
        self.hud_tex = img("hud_healthbar")
        self._hud_bar_geometry()
        self.portraits = {"sean": self._portrait(self.s_fight[0]), "jayvee": self._portrait(self.j[0])}

        self.sfx = Sfx("tray_block_sound.wav", "s4_parry.wav", "s4_throw.wav", "s4_hit.wav", "s4_whiff.wav",
                       "s4_meter_full.wav", "s4_splash.wav", "chair_smash_sound.wav", "s4_ko.wav", "s4_round.wav",
                       "phonk_menu.wav", "s4_qte_ok.wav", "s4_qte.wav", "click.wav")
        self.music = None

        # state ---------------------------------------------------------------------------
        self.state = INTRO
        self.t = 0.0
        self.state_t = 0.0
        self.lane = 1
        self.sean_hp = HANDICAP_HP if handicap else SEAN_MAX_HP
        self.jay_hp = 100.0
        self.meter = 0.0
        self.ready = False
        self.ready_t = 0.0
        self.since_gain = 0.0
        self.time_left = FIGHT_SECONDS
        self.items = []
        self.fx = Particles()
        self.splashes = []             # [x, y, age, scale]
        self.throw_timer = 1.1
        self.throw_phase = None        # None / ("wind"|"release"|"follow", time left, item spec)
        self.last_lanes = []
        self.bash_t = 0.0              # >0 while a bash can still parry
        self.bash_hit = False
        self.bash_cd = 0.0
        self.lane_cd = 0.0
        self.pending = None            # second item of a double throw: [delay left, item spec]
        self.sean_hurt = 0.0
        self.sean_block = 0.0
        self.jay_hurt = 0.0
        self.jay_laugh = 0.0
        self.shake = 0.0
        self.shake_amp = 0.0
        self.flash = 0.0
        self.fade = 255.0
        self.leaving = None            # "win" / "hp" / "time" once the closing fade starts
        self.lose_kind = None
        self.ult_chair = None
        self.ult_fired = False
        self.jay_fly = None            # [x, y, angle] after the ultimate lands
        self.max_banner_t = 0.0
        self.aura_spark = 0.0
        self.ko_t = None
        self._round_snd = False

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
        self.pummel_t = 0.0            # active duration of tray pummel rush
        self.pummel_cd = 0.0           # input cooldown for pummel strikes
        self.note_txt = arcade.Text("The nugget is gone!  Sean starts with less health.", W / 2, H - 290,
                                    (255, 214, 140), font_size=24, font_name=FONT_BOLD, anchor_x="center",
                                    anchor_y="center")
        self.over_txt = arcade.Text("TIME UP!", W / 2, H / 2 + 40, (255, 90, 70), font_size=110, font_name=FONT_BOLD,
                                    anchor_x="center", anchor_y="center")
        # Combo & Hype Streak system
        self.combo = 0
        self.combo_pop = 0.0
        self.combo_break_t = 0.0
        # Danger telegraph state for heavy unblockable throws
        self.danger_telegraph = None
        # Option 5: Desperation, Lift QTE & Exhaust states
        self.round = 1                 # Round 1 (Warmup / Fundamentals) vs Round 2 (Final Round / Climax)
        self.jay_heavy_hits = 0        # Count of reflected heavy sodas that hit Jayvee (0 to 3)
        self.jay_exhaust = 0.0         # > 0 while Jayvee is in dizzy exhaust window
        self.lift_qte = None           # None or {"t": float, "prog": float}
        self.sean_exhaust = 0.0        # > 0 while Sean is exhausted after failed QTE
        self.camera_zoom = 1.0
        self.cam_base = (W / 2, H / 2)

        self.mouse_x = W / 2
        self.mouse_y = H / 2
        self.mouse_visible = False

        self.hints = [
            (["W"], "High"),
            (["D"], "Mid"),
            (["S"], "Low"),
            (["F"], "Bash / Pummel"),
            (["Space"], "Super")
        ]
        self.hint_txt = [arcade.Text(c, 0, 0, ui.MUTED, font_size=20, font_name=FONT, anchor_y="center")
                         for _, c in self.hints]

    # ------------------------------------------------------------------ setup helpers
    def _hud_bar_geometry(self):
        """Finds where the red bar sits inside hud_healthbar.png (the heart is on the left of it)."""
        import numpy as np
        a = np.asarray(Image.open(os.path.join(S4_DIR, "hud_healthbar.png")).convert("RGBA"))
        hh, ww = a.shape[:2]
        row = a[hh // 2]
        red = np.where((row[:, 0] > 180) & (row[:, 1] < 90) & (row[:, 3] > 200))[0]
        gaps = np.where(np.diff(red) > 3)[0]
        x0 = int(red[gaps[0] + 1]) if len(gaps) else int(red.min())      # first red column after the heart
        x1 = int(red.max())
        col = a[:, (x0 + x1) // 2]
        ys = np.where((col[:, 0] > 180) & (col[:, 1] < 90) & (col[:, 3] > 200))[0]
        self.bar_x0, self.bar_x1 = x0, x1 + 1
        self.bar_y0, self.bar_y1 = int(ys.min()), int(ys.max()) + 1       # image rows (top-down)

    @staticmethod
    def _portrait(im):
        pil = Image.open(os.path.join(S4_DIR, im.name + ".png")).convert("RGBA")
        bb = pil.getbbox()
        head = pil.crop((bb[0], bb[1], bb[2], bb[1] + int((bb[3] - bb[1]) * 0.42)))
        side = max(head.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(head, ((side - head.width) // 2, 0))
        return arcade.Texture(sq)

    # ------------------------------------------------------------------ view hooks
    def on_show_view(self):
        self.fade = 255.0
        if self.window:
            self.window.set_mouse_visible(False)
        if self.music is None:
            self.music = self.sfx.loop("phonk_menu", 0.22)

    def on_hide_view(self):
        if self.window:
            self.window.set_mouse_visible(True)
        Sfx.stop(self.music)
        self.music = None

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int):
        self.mouse_x = x
        self.mouse_y = y
        self.mouse_visible = True
        if self.state == PLAY and self.sean_exhaust <= 0:
            target = 2 if y > 420 else (0 if y < 300 else 1)
            if target != self.lane and self.lane_cd <= 0:
                self.lane = target
                self.lane_cd = LANE_COOLDOWN

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int):
        self.mouse_x = x
        self.mouse_y = y
        self.mouse_visible = True
        if self.lift_qte is not None:
            if button == arcade.MOUSE_BUTTON_LEFT:
                self.lift_qte["prog"] = min(1.0, self.lift_qte["prog"] + LIFT_TAP_GAIN)
                self.sfx.play("click", 0.6)
                self.fx.burst(SEAN_X + 60, GROUND_Y + 110 + self.lift_qte["prog"] * 160, 4,
                              [(255, 230, 120), (255, 255, 255)], speed=(40, 140))
                if self.lift_qte["prog"] >= 1.0:
                    self._start_ultimate()
            return

        if self.state != PLAY or self.sean_exhaust > 0:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            if self.jay_exhaust > 0 and self.lift_qte is None:
                self._pummel_jayvee()
            else:
                self._bash()
        elif button == arcade.MOUSE_BUTTON_RIGHT and self.ready:
            if self.jay_exhaust > 0:
                self._start_lift_qte()
            else:
                self._punish_unsafe_super()

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        if symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            return

        # Handle Lifting QTE Space Spam
        if self.lift_qte is not None:
            if symbol == arcade.key.SPACE:
                self.lift_qte["prog"] = min(1.0, self.lift_qte["prog"] + LIFT_TAP_GAIN)
                self.sfx.play("click", 0.6)
                self.fx.burst(SEAN_X + 60, GROUND_Y + 110 + self.lift_qte["prog"] * 160, 4,
                              [(255, 230, 120), (255, 255, 255)], speed=(40, 140))
                if self.lift_qte["prog"] >= 1.0:
                    self._start_ultimate()
            return

        if self.state != PLAY or self.sean_exhaust > 0:
            return
        target_lane = None
        if symbol in (arcade.key.W, arcade.key.UP):
            target_lane = 2
        elif symbol in (arcade.key.D, arcade.key.RIGHT):
            target_lane = 1
        elif symbol in (arcade.key.S, arcade.key.DOWN):
            target_lane = 0

        if target_lane is not None and target_lane != self.lane and self.lane_cd <= 0:
            self.lane = target_lane
            self.lane_cd = LANE_COOLDOWN
        elif symbol == arcade.key.F:
            if self.jay_exhaust > 0 and self.lift_qte is None:
                self._pummel_jayvee()
            else:
                self._bash()
        elif symbol == arcade.key.SPACE and self.ready:
            if self.jay_exhaust > 0:
                self._start_lift_qte()
            else:
                self._punish_unsafe_super()

    # ------------------------------------------------------------------ actions
    def _pummel_jayvee(self):
        if self.pummel_cd > 0 or self.state != PLAY or self.sean_exhaust > 0:
            return
        self.pummel_cd = 0.20
        self.pummel_t = 0.25

        # Use back super meter calculation for success parry
        self._on_combo_inc(1)
        mult = self._combo_mult()
        self._add_meter(PARRY_METER * mult)

        # Jayvee takes damage and flinches
        self.jay_hp = max(JAY_FLOOR, self.jay_hp - 8.0)
        self.jay_hurt = 0.28
        self.shake, self.shake_amp = 0.14, 5

        # Audio & Visual Impact
        self.sfx.play("tray_block_sound", 0.95)
        self.sfx.play("s4_parry", 0.85)

        hx, hy = JAY_X - 120, GROUND_Y + 280
        self.splashes.append([hx, hy, 0.0, 0.85])
        self.fx.burst(hx, hy, 16,
                      [(255, 230, 80), (255, 255, 255), (255, 120, 60), (255, 80, 40)],
                      speed=(140, 440), size=(4, 9))

    def _bash(self):
        if self.bash_cd > 0 or self.bash_t > 0:
            return
        self.bash_t = PARRY_WINDOW
        self.bash_hit = False
        self.sfx.play("s4_whiff", 0.5)

    def _add_meter(self, amount: float):
        if self.ready:
            return
        self.meter = max(0.0, min(METER_MAX, self.meter + amount))
        if amount > 0:
            self.since_gain = 0.0
        if self.meter >= METER_MAX:
            self.ready = True
            self.ready_t = 0.0
            self.max_banner_t = 1.2
            self.sfx.play("s4_meter_full", 0.8)

    def _hit_sound(self, item, vol):
        """Soda cups burst with a liquid splash; everything else is a plain thud."""
        if item.get("heavy"):
            self.sfx.play("s4_splash", min(1.0, vol + 0.15))
            self.sfx.play("s4_hit", vol * 0.4)
        else:
            self.sfx.play("s4_hit", vol)

    def _break_combo(self):
        if self.combo >= 3:
            self.combo_break_t = 0.8
            self.sfx.play("s4_whiff", 0.7)
            self.fx.burst(HIT_X, GROUND_Y + 280, 12, [(255, 80, 70), (180, 40, 30)], speed=(80, 260), size=(4, 8))
        self.combo = 0

    def _sean_hit(self, item):
        self._break_combo()
        self.sean_hp = max(0.0, self.sean_hp - HIT_DAMAGE)
        self._add_meter(-HIT_METER_LOSS)
        self.sean_hurt = 0.35
        self.shake, self.shake_amp = 0.2, 9
        self.splashes.append([item["x"], item["y"], 0.0, 0.9])
        self._hit_sound(item, 0.8)
        if self.sean_hp <= 0 and self.state == PLAY:
            self._lose("hp")

    def _chip(self, item):
        """A heavy item smashes through a plain tray block: small damage, no meter, must be parried instead."""
        self._break_combo()
        self.sean_hp = max(0.0, self.sean_hp - HEAVY_CHIP)
        self.sean_hurt = 0.2
        self.shake, self.shake_amp = 0.12, 5
        self.splashes.append([item["x"], item["y"], 0.0, 0.7])
        self._hit_sound(item, 0.55)
        if self.sean_hp <= 0 and self.state == PLAY:
            self._lose("hp")

    def _combo_mult(self) -> float:
        if self.combo < 3:
            return 1.0
        elif self.combo < 6:
            return 1.25
        elif self.combo < 10:
            return 1.5
        else:
            return 2.0

    def _on_combo_inc(self, amount: int = 1):
        prev = self.combo
        self.combo += amount
        self.combo_pop = 0.25
        if self.combo >= 3 and prev < 3:
            self.sfx.play("s4_qte_ok", 0.75)
        elif self.combo >= 6 and prev < 6:
            self.sfx.play("s4_qte_ok", 0.9)
        elif self.combo >= 10 and prev < 10:
            self.sfx.play("s4_meter_full", 0.85)

    def _block(self, item):
        self._on_combo_inc(1)
        mult = self._combo_mult()
        self._add_meter(BLOCK_METER * mult)
        self.sean_block = 0.14
        if self.combo < 3:
            colors = [(255, 255, 255), (255, 220, 120)]
        elif self.combo < 6:
            colors = [(120, 220, 255), (255, 255, 255), (60, 180, 255)]
        elif self.combo < 10:
            colors = [(255, 214, 60), (255, 255, 255), (255, 160, 40)]
        else:
            colors = [(255, 80, 40), (255, 220, 60), (255, 255, 255)]
        count = 10 if self.combo < 6 else (14 if self.combo < 10 else 20)
        self.fx.burst(HIT_X + 20, item["y"], count, colors, speed=(120, 420), size=(4, 9))
        self.sfx.play("tray_block_sound", 0.8)

    def _parry(self, item):
        self.bash_hit = True
        self.bash_cd = 0.0
        self._on_combo_inc(2)
        mult = self._combo_mult()
        self._add_meter(PARRY_METER * mult)
        item["state"] = "out"
        item["vx"] = abs(item["speed"]) * 1.5
        item["spin"] *= -1.6
        self.sean_block = 0.18
        if self.combo < 6:
            colors = [(255, 255, 255), (120, 220, 255), (255, 236, 120)]
        elif self.combo < 10:
            colors = [(255, 214, 60), (255, 255, 255), (120, 220, 255), (255, 140, 40)]
        else:
            colors = [(255, 80, 40), (255, 220, 60), (255, 255, 255), (255, 140, 40)]
        count = 18 if self.combo < 6 else (24 if self.combo < 10 else 32)
        self.fx.burst(HIT_X + 20, item["y"], count, colors, speed=(160, 560), size=(5, 12))
        self.sfx.play("s4_parry", 0.9)
        if item.get("heavy"):
            self.flash = 0.22
            self.shake, self.shake_amp = 0.18, 7
            if self.danger_telegraph and self.danger_telegraph.get("lane") == item.get("lane"):
                self.danger_telegraph = None

    def _win_round_1(self):
        self.state = INTERMISSION
        self.state_t = 0.0
        self.items.clear()
        self.throw_phase = None
        self.pending = None
        self.danger_telegraph = None
        self.pummel_t = 0.0
        self.pummel_cd = 0.0
        self.jay_hurt = 1.4
        self.shake, self.shake_amp = 0.28, 10
        self.sfx.play("s4_ko", 0.9)

    def _lose(self, kind: str):
        self.state = LOSE
        self.state_t = 0.0
        self.lose_kind = kind
        self.combo = 0
        self.items.clear()
        self.pending = None
        self.jay_laugh = 99.0
        self.sfx.play("s4_ko", 0.8)

    def _start_lift_qte(self):
        self.lift_qte = {"t": LIFT_TIME, "prog": 0.0}
        self.jay_exhaust = 0.0
        self.pummel_t = 0.0
        self.pummel_cd = 0.0
        for it in self.items:
            self.fx.burst(it["x"], it["y"], 6, [(255, 255, 255)], speed=(80, 260))
        self.items.clear()
        self.throw_phase = None
        self.pending = None
        self.sfx.play("s4_meter_full", 0.75)

    def _fail_lift_qte(self):
        self.lift_qte = None
        self.sean_exhaust = SEAN_EXHAUST_DUR
        self.meter = PENALTY_METER
        self.since_gain = 0.0
        self.ready = False
        self.jay_heavy_hits = 0
        self.jay_exhaust = 0.0
        self.jay_hp = min(100.0, self.jay_hp + RECOVER_HP)
        self.sfx.play("tray_block_sound", 0.95)
        self.sfx.play("chair_smash_sound", 0.6)
        self.shake, self.shake_amp = 0.25, 8
        self.fx.burst(SEAN_X + 90, GROUND_Y + 50, 16, [(120, 110, 100), (200, 200, 200)], speed=(60, 220))

        # Jayvee immediately starts attacking exhausted Sean!
        self.throw_phase = ("wind", 0.08, (random.choice(ITEMS), random.choice((0, 1)), None))
        self.throw_timer = 0.35
        self.sfx.play("s4_throw", 0.8)

    def _punish_unsafe_super(self):
        """Sean tried to use Super while Jayvee was active; Jayvee immediately punishes and exhausts Sean."""
        self.sfx.play("s4_whiff", 0.7)
        self.sfx.play("s4_hit", 0.9)
        self.sfx.play("tray_block_sound", 0.95)
        self.sfx.play("chair_smash_sound", 0.7)
        self.shake, self.shake_amp = 0.35, 12
        self.flash = 0.25

        # Sean takes hit damage and drops the chair immediately
        self.sean_hp = max(0.0, self.sean_hp - HIT_DAMAGE * 1.5)
        self.sean_hurt = 0.40
        self.sean_exhaust = SEAN_EXHAUST_DUR
        self.meter = PENALTY_METER
        self.since_gain = 0.0
        self.ready = False

        # Splashes and dust at Sean
        self.splashes.append([SEAN_X + 60, GROUND_Y + 180, 0.0, 1.0])
        self.fx.burst(SEAN_X + 60, GROUND_Y + 180, 24,
                      [(255, 60, 40), (255, 140, 40), (255, 255, 255)], speed=(120, 440))
        self.fx.burst(SEAN_X + 90, GROUND_Y + 50, 16, [(120, 110, 100), (200, 200, 200)], speed=(60, 220))

        # Jayvee immediately retaliates and starts rapid throw assault
        self.throw_phase = ("wind", 0.08, (random.choice(ITEMS), random.choice((0, 1)), None))
        self.throw_timer = 0.35
        self.sfx.play("s4_throw", 0.8)

        if self.sean_hp <= 0 and self.state == PLAY:
            self._lose("hp")

    def _start_ultimate(self):
        self.lift_qte = None
        self.jay_heavy_hits = 0
        self.jay_exhaust = 0.0
        self.state = ULT
        self.state_t = 0.0
        self.ult_fired = False
        self.ult_chair = None
        for it in self.items:
            self.fx.burst(it["x"], it["y"], 6, [(255, 255, 255)], speed=(80, 260))
        self.items.clear()
        self.throw_phase = None
        self.pending = None
        self.sfx.play("s4_meter_full", 0.9)

    # ------------------------------------------------------------------ update
    def on_update(self, dt: float):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.state_t += dt
        self.fx.update(dt)
        for s in self.splashes:
            s[2] += dt
        self.splashes = [s for s in self.splashes if s[2] < 0.45]
        self.sean_hurt = max(0.0, self.sean_hurt - dt)
        self.sean_block = max(0.0, self.sean_block - dt)
        self.jay_hurt = max(0.0, self.jay_hurt - dt)
        self.flash = max(0.0, self.flash - dt * 3.0)
        self.max_banner_t = max(0.0, self.max_banner_t - dt)
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt)
            amp = self.shake_amp * min(1.0, self.shake / 0.2) if self.shake > 0 else 0
            sx, sy = random.uniform(-amp, amp), random.uniform(-amp, amp)
            self.camera.position = (self.cam_base[0] + sx, self.cam_base[1] + sy)
        else:
            self.camera.position = self.cam_base
            if self.state != ULT:
                self.cam_base = (W / 2, H / 2)
                self.camera.zoom = 1.0

        if self.state == INTRO:
            self.fade = max(0.0, self.fade - 600 * dt)
            if self.state_t > 0.35 and not self._round_snd:
                self._round_snd = True
                self.sfx.play("s4_round", 0.8)
            if self.state_t >= 2.7:
                self.state = PLAY
                self.state_t = 0.0
        elif self.state == PLAY:
            self._update_play(dt)
        elif self.state == INTERMISSION:
            self._update_intermission(dt)
        elif self.state == ULT:
            self._update_ult(dt)
        elif self.state == LOSE:
            if self.state_t > 1.9 and self.leaving is None:
                self.leaving = self.lose_kind

        if self.leaving:
            self.fade = min(255.0, self.fade + 420 * dt)
            if self.fade >= 255.0:
                from result_scene import WinView, FightOverView
                self.window.show_view(WinView() if self.leaving == "win" else FightOverView(self.leaving, self.handicap))

    def _update_intermission(self, dt: float):
        if self.state_t >= 1.3 and self.state_t - dt < 1.3:
            # Jayvee stands back up enraged!
            self.jay_hurt = 0.0
            self.sfx.play("s4_hit", 0.7)
            self.sfx.play("s4_whiff", 0.85)
            # Angry steam particles burst from Jayvee
            self.fx.burst(JAY_X - 15, GROUND_Y + 460, 16,
                          [(240, 240, 255), (200, 200, 220), (255, 255, 255)],
                          speed=(30, 140), gravity=-80, life=(0.4, 0.8))

        if self.state_t >= 1.6 and self.state_t - dt < 1.6:
            self.sfx.play("s4_round", 0.9)

        if self.state_t >= 2.8:
            self.round = 2
            self.state = PLAY
            self.state_t = 0.0
            self.jay_hp = 100.0
            self.time_left = FIGHT_SECONDS
            self.throw_timer = 0.7

    def _update_play(self, dt: float):
        self.time_left -= dt
        progress = 1.0 - max(0.0, self.time_left) / FIGHT_SECONDS
        self.bash_cd = max(0.0, self.bash_cd - dt)
        self.lane_cd = max(0.0, self.lane_cd - dt)
        self.pummel_cd = max(0.0, self.pummel_cd - dt)
        if self.pummel_t > 0:
            self.pummel_t = max(0.0, self.pummel_t - dt)

        # Sean exhaustion recovery timer & rapid Jayvee assault
        if self.sean_exhaust > 0:
            self.sean_exhaust = max(0.0, self.sean_exhaust - dt)
            self.throw_timer = min(self.throw_timer, 0.45)
            if self.sean_exhaust > 0 and random.random() < 0.25:
                self.fx.burst(SEAN_X + 20, GROUND_Y + 330, 1, [(140, 210, 255)], speed=(15, 45), gravity=180)

        # Jayvee exhaust window countdown (if no super is triggered, Jayvee recovers)
        if self.jay_exhaust > 0 and self.lift_qte is None:
            self.jay_exhaust = max(0.0, self.jay_exhaust - dt)
            if self.jay_exhaust <= 0:
                self.jay_hp = min(100.0, self.jay_hp + RECOVER_HP)
                self.jay_heavy_hits = 0
                self.sfx.play("s4_whiff", 0.8)
                self.fx.burst(JAY_X, GROUND_Y + 300, 22, [(255, 220, 80), (255, 255, 255)], speed=(90, 320))
                self.jay_laugh = 0.8
                self.sfx.play("s4_hit", 0.6)

        # Handle Lifting QTE loop
        if self.lift_qte is not None:
            self.lift_qte["t"] -= dt
            self.lift_qte["prog"] = max(0.0, self.lift_qte["prog"] - LIFT_DECAY * dt)
            if self.lift_qte["prog"] >= 1.0:
                self._start_ultimate()
            elif self.lift_qte["t"] <= 0:
                self._fail_lift_qte()
            return

        # Combo timers & streak particles
        if self.combo_pop > 0:
            self.combo_pop = max(0.0, self.combo_pop - dt)
        if self.combo_break_t > 0:
            self.combo_break_t = max(0.0, self.combo_break_t - dt)

        # Danger telegraph timer
        if self.danger_telegraph:
            self.danger_telegraph["t"] -= dt
            if self.danger_telegraph["t"] <= 0:
                self.danger_telegraph = None

        if self.combo >= 6 and self.state == PLAY:
            tray_y = LANE_Y[self.lane]
            if self.combo >= 10:
                self.fx.burst(HIT_X - 10 + random.uniform(-15, 15), tray_y + random.uniform(-20, 20), 1,
                              [(255, 90, 40), (255, 220, 60), (255, 160, 40)],
                              speed=(20, 80), life=(0.3, 0.6), size=(4, 9), gravity=-120, spread=(70, 110))
            else:
                self.fx.burst(HIT_X - 10 + random.uniform(-15, 15), tray_y + random.uniform(-20, 20), 1,
                              [(255, 214, 60), (255, 255, 180)],
                              speed=(15, 60), life=(0.25, 0.5), size=(3, 7), gravity=-80, spread=(70, 110))

        # tray bash window: ends with a whiff if nothing was parried
        if self.bash_t > 0:
            self.bash_t -= dt
            if self.bash_t <= 0 and not self.bash_hit:
                self.bash_cd = BASH_COOLDOWN

        # super meter drain
        self.since_gain += dt
        if self.ready:
            self.ready_t += dt
            self.aura_spark -= dt
            if self.aura_spark <= 0:
                self.aura_spark = 0.05
                self.fx.burst(SEAN_X + random.uniform(-90, 90), GROUND_Y + random.uniform(40, 120), 1,
                              [(255, 236, 110), (255, 190, 60)], speed=(40, 120), life=(0.6, 1.0), size=(6, 12),
                              gravity=-260, spread=(70, 110))
        elif self.since_gain > METER_DECAY_DELAY:
            self.meter = max(0.0, self.meter - METER_DECAY * dt)

        if self.jay_exhaust <= 0:
            self._update_thrower(dt, progress)
        self._update_items(dt)

        if self.time_left <= 0 and self.state == PLAY:
            self.time_left = 0.0
            self._lose("time")

    def _update_thrower(self, dt: float, progress: float):
        if self.pending:
            self.pending[0] -= dt
            pending_spec = self.pending[1]
            if self.round >= 2 and pending_spec[0][3] and self.pending[0] <= WIND_UP_HEAVY and not self.danger_telegraph:
                self.danger_telegraph = {"lane": pending_spec[1], "t": self.pending[0], "dur": WIND_UP_HEAVY}
                self.sfx.play("s4_qte", 0.8)
            if self.pending[0] <= 0:
                spec = self.pending[1]
                self.pending = None
                self._spawn_item(spec, progress)
        if self.throw_phase:
            name, left, spec = self.throw_phase
            left -= dt
            if name == "wind" and left <= 0:
                self._spawn_item(spec, progress)
                self.throw_phase = ("release", 0.12, spec)
            elif name == "release" and left <= 0:
                self.throw_phase = ("follow", 0.2, spec)
            elif name == "follow" and left <= 0:
                self.throw_phase = None
            else:
                self.throw_phase = (name, left, spec)
            return
        self.throw_timer -= dt
        if self.throw_timer <= 0:
            lane = random.randint(0, 2)
            while len(self.last_lanes) >= 2 and self.last_lanes[-1] == self.last_lanes[-2] == lane:
                lane = random.randint(0, 2)
            self.last_lanes.append(lane)
            item_choice = random.choice(ITEMS)

            trick = None
            if self.round >= 2 and progress >= TRICK_FROM and random.random() < TRICK_CHANCE:
                if random.random() < 0.5:
                    adj = [1] if lane in (0, 2) else [0, 2]
                    trick = {"type": "curve", "start_lane": lane, "target_lane": random.choice(adj)}
                else:
                    trick = {"type": "arc", "height": ARC_HEIGHT}

            spec = (item_choice, lane, trick)
            is_heavy = item_choice[3]
            wind_dur = WIND_UP_HEAVY if is_heavy else WIND_UP
            if self.round >= 2 and progress >= DOUBLE_FROM and random.random() < DOUBLE_CHANCE:
                other = random.choice([l for l in range(3) if l != lane])
                self.pending = [wind_dur + DOUBLE_DELAY, (random.choice(ITEMS), other, None)]
            self.throw_phase = ("wind", wind_dur, spec)
            self.throw_timer = lerp(THROW_GAP_START, THROW_GAP_END, progress)
            if is_heavy:
                if self.round >= 2:
                    self.danger_telegraph = {"lane": lane, "t": wind_dur, "dur": wind_dur}
                    self.sfx.play("s4_qte", 0.85)
                else:
                    self.sfx.play("s4_throw", 0.7)
            else:
                self.sfx.play("s4_throw", 0.55)

    def _spawn_item(self, spec, progress: float):
        if len(spec) == 3:
            (name, scale, spin, heavy), lane, trick = spec
        else:
            (name, scale, spin, heavy), lane = spec
            trick = None
        hx, hy = self.j[2].hand(flip=True, scale=FIGHT_SCALE)
        x0, y0 = JAY_X + hx, GROUND_Y + hy
        speed = lerp(*ITEM_SPEED, random.random()) * (1.0 + SPEED_RAMP * progress)
        self.items.append({"img": img(name), "scale": scale, "spin": spin, "angle": 0.0, "x": x0, "y": y0,
                           "x0": x0, "y0": y0, "lane": lane, "vx": -speed, "speed": speed, "state": "in",
                           "heavy": heavy, "trick": trick, "curved": False})

    @staticmethod
    def _eval_item_y(it, p: float) -> float:
        trick = it.get("trick")
        if not trick:
            return lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)

        ttype = trick.get("type")
        if ttype == "curve":
            start_l = trick["start_lane"]
            target_l = trick["target_lane"]
            if p < 0.35:
                cur_lane_y = LANE_Y[start_l]
            elif p <= 0.70:
                q = (p - 0.35) / 0.35
                smooth_q = 0.5 - 0.5 * math.cos(q * math.pi)
                cur_lane_y = lerp(LANE_Y[start_l], LANE_Y[target_l], smooth_q)
            else:
                cur_lane_y = LANE_Y[target_l]
            return lerp(it["y0"], cur_lane_y, ease_back(p) if p < 1 else 1.0)

        elif ttype == "arc":
            base_y = lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)
            arc_offset = math.sin(p * math.pi) * trick.get("height", ARC_HEIGHT)
            return base_y + arc_offset

        return lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)

    def _update_items(self, dt: float):
        keep = []
        for it in self.items:
            it["x"] += it["vx"] * dt
            it["angle"] += it["spin"] * dt
            if it["heavy"] and it["state"] == "in":
                self.fx.burst(it["x"] + 20, it["y"] + random.uniform(-6, 6), 1,
                              [(255, 50, 40), (255, 140, 40), (200, 20, 20)],
                              speed=(20, 60), spread=(160, 200), life=(0.15, 0.3), size=(3, 7))
            if it["state"] == "in":
                p = max(0.0, min(1.0, (it["x0"] - it["x"]) / (it["x0"] - HIT_X)))
                it["y"] = self._eval_item_y(it, p)

                # Curve transition triggers whoosh sound and air vortex
                if it.get("trick") and it["trick"].get("type") == "curve":
                    if p >= 0.50:
                        it["lane"] = it["trick"]["target_lane"]
                        if not it["curved"]:
                            it["curved"] = True
                            self.sfx.play("s4_whiff", 0.75)
                            self.fx.burst(it["x"], it["y"], 14,
                                          [(255, 255, 255), (150, 220, 255), (210, 240, 255)],
                                          speed=(80, 260), life=(0.25, 0.45), size=(4, 9))

                # Arc apex floaty droplets
                elif it.get("trick") and it["trick"].get("type") == "arc":
                    if 0.30 < p < 0.70 and random.random() < 0.35:
                        self.fx.burst(it["x"], it["y"] - 10, 1,
                                      [(255, 240, 180), (255, 255, 255)],
                                      speed=(10, 35), gravity=150, life=(0.2, 0.4), size=(3, 6))

                dx = it["x"] - HIT_X
                on_lane = it["lane"] == self.lane
                # a bash inside the window parries an item that is close enough, in the tray's lane
                if self.bash_t > 0 and on_lane and -30.0 <= dx <= PARRY_REACH:
                    self._parry(it)
                elif dx <= 0:
                    if on_lane and self.bash_cd <= 0 and self.sean_exhaust <= 0:
                        if it["heavy"]:
                            self._chip(it)
                        else:
                            self._block(it)
                    else:
                        self._sean_hit(it)
                    continue
            else:      # reflected, flying back at Jayvee
                if it["x"] >= JAY_HIT_X:
                    floor_hp = 0.0 if self.round == 1 else JAY_FLOOR
                    self.jay_hp = max(floor_hp, self.jay_hp - JAY_REFLECT_DAMAGE)
                    self.jay_hurt = 0.35
                    self.splashes.append([it["x"], it["y"], 0.0, 0.9])
                    self._hit_sound(it, 0.6)
                    self.shake, self.shake_amp = 0.12, 5

                    # In Round 1, depleting Jayvee's HP wins Round 1!
                    if self.round == 1 and self.jay_hp <= 0:
                        self._win_round_1()
                        continue

                    # Option A + B: 3 Reflected Heavy Sodas trigger Jayvee Exhaust (Round 2+)
                    if self.round >= 2 and it.get("heavy") and self.jay_exhaust <= 0 and self.lift_qte is None:
                        self.jay_heavy_hits = min(3, self.jay_heavy_hits + 1)
                        self.fx.burst(JAY_HIT_X, it["y"], 20,
                                      [(255, 60, 40), (255, 220, 80), (255, 255, 255)], speed=(100, 360))
                        if self.jay_heavy_hits >= 3:
                            self.jay_exhaust = EXHAUST_DUR
                            self.sfx.play("s4_qte", 0.95)
                            # Clear incoming items so Jayvee is fully stunned
                            for active_it in self.items:
                                if active_it is not it and active_it.get("state") == "in":
                                    self.fx.burst(active_it["x"], active_it["y"], 6, [(255, 255, 255)])
                            self.throw_phase = None
                            self.pending = None

                    continue
            keep.append(it)
        self.items = keep

    def _update_ult(self, dt: float):
        t = self.state_t
        hx, hy = self.s_fight[5].hand(scale=FIGHT_SCALE)

        if t < 0.45:
            # Zoom into Sean hoisting the chair
            p = min(1.0, t / 0.20)
            self.camera.zoom = lerp(1.0, 1.35, p)
            self.cam_base = (lerp(W / 2, SEAN_X + 110, p), lerp(H / 2, GROUND_Y + 280, p))
        else:
            # Pull camera back smoothly as Sean hurls the chair
            q = min(1.0, (t - 0.45) / 0.25)
            self.camera.zoom = lerp(1.35, 1.0, q)
            self.cam_base = (lerp(SEAN_X + 110, W / 2, q), lerp(GROUND_Y + 280, H / 2, q))

        if self.shake <= 0:
            self.camera.position = self.cam_base

        if t >= 0.45 and not self.ult_fired:
            self.ult_fired = True
            self.ult_chair = {"x0": SEAN_X + hx, "y0": GROUND_Y + hy, "t": 0.0}
            self.sfx.play("s4_throw", 0.95)
            self.fx.burst(SEAN_X + hx, GROUND_Y + hy, 16, [(255, 255, 255), (255, 214, 80)], speed=(100, 360))

        if self.ult_chair is not None and self.jay_fly is None:
            c = self.ult_chair
            c["t"] += dt
            if c["t"] >= CHAIR_FLIGHT:
                self._ult_impact()

        if self.jay_fly is not None:
            f = self.jay_fly
            f[0] += 980 * dt
            f[1] += (520 - 900 * (self.state_t - f[3])) * dt
            f[2] += 540 * dt

        if t >= 3.0 and self.leaving is None:
            self.leaving = "win"

    def _ult_impact(self):
        self.jay_hp = 0.0
        self.jay_fly = [JAY_X, GROUND_Y, 0.0, self.state_t]
        self.ult_chair = None
        self.flash = 1.0
        self.shake, self.shake_amp = 0.65, 28
        self.fx.burst(JAY_HIT_X, GROUND_Y + 260, 56,
                      [(255, 255, 255), (255, 214, 80), (210, 160, 90), (140, 90, 40), (255, 120, 40)],
                      speed=(260, 980), size=(6, 18), gravity=350)
        self.sfx.play("chair_smash_sound", 1.0)
        self.sfx.play("s4_ko", 0.8)
        self.ko_t = self.state_t

    # ------------------------------------------------------------------ draw
    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))
        if self.state == ULT and self.state_t < 2.2:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (10, 6, 24, int(150 * min(1.0, self.state_t / 0.25))))
        elif self.lift_qte is not None and self.state == PLAY:
            # Cinematic dim spotlight on the fighters during lifting QTE
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (10, 6, 20, 130))

        # ground shadows
        for x in (SEAN_X, JAY_X):
            arcade.draw_ellipse_filled(x, GROUND_Y - 6, 300, 44, (0, 0, 0, 90))

        if self.ready and self.state == PLAY and self.lift_qte is None and self.sean_exhaust <= 0:
            self._draw_aura()
        self._draw_jayvee()
        self._draw_sean()
        self._draw_items()
        self._draw_chair()
        for x, y, age, sc in self.splashes:
            a = 255 * (1 - age / 0.45)
            self.splash.draw_center(x, y, sc * (0.5 + age * 1.2) * 0.75, int(a))
        self.fx.draw()
        if self.state == ULT:
            self._draw_speed_lines()

        self._draw_hud()
        self._draw_qte_hud()
        self._draw_banners()
        self._draw_wipe()
        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (255, 255, 255, int(235 * min(1.0, self.flash))))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))
        self._draw_custom_cursor()

    # --- characters
    def _sean_pose(self):
        """-> (image, scale multiplier) for Sean's current pose."""
        k = self.k_tray
        if self.state == INTERMISSION:
            return self.s_tray[0], k
        if self.sean_exhaust > 0:
            if self.sean_hurt > 0:
                return self.s_fight[3], 1.0
            return self.s_fight[7], 1.0
        if self.pummel_t > 0:
            return self.s_tray[3], k
        if self.lift_qte is not None:
            return (self.s_fight[2], 1.0) if self.lift_qte["prog"] < 0.35 else (self.s_fight[1], 1.0)
        if self.state == ULT:
            return (self.s_fight[4] if self.state_t < 0.45 else self.s_fight[5]), 1.0
        if self.state == LOSE:
            return self.s_tray[6], k
        if self.sean_hurt > 0:
            return self.s_tray[6], k
        if self.bash_t > 0 or self.sean_block > 0.1 and self.bash_hit:
            return (self.s_tray[3] if self.lane == 2 else self.s_tray[4]), k
        if self.sean_block > 0:
            return self.s_tray[5], k
        if self.bash_cd > 0:
            return self.s_tray[7], k
        return self.s_tray[(2, 1, 0)[self.lane]], k

    def _draw_sean(self):
        im, k = self._sean_pose()
        bob = math.sin(self.t * 4) * 3 if self.state in (INTRO, PLAY) and self.bash_t <= 0 and self.lift_qte is None and self.sean_exhaust <= 0 and self.pummel_t <= 0 else 0
        tint = (255, 150, 150) if self.sean_hurt > 0 and int(self.t * 20) % 2 == 0 else None

        # Dash rush offset during tray pummel
        pummel_x = 0.0
        if self.pummel_t > 0:
            prog = 1.0 - (self.pummel_t / 0.25)
            reach = JAY_X - 160 - SEAN_X
            if prog < 0.45:
                p = prog / 0.45
                pummel_x = reach * math.sin(p * math.pi / 2)
            else:
                p = (prog - 0.45) / 0.55
                pummel_x = reach * (1.0 - math.sin(p * math.pi / 2))

        im.draw(SEAN_X + pummel_x, GROUND_Y + bob, FIGHT_SCALE * k, tint=tint)

    def _jay_pose(self):
        if self.jay_fly is not None:
            return self.j[5]
        if self.state == LOSE and self.jay_laugh > 0:
            return self.j[7]
        if self.state == INTERMISSION:
            # Knocked down on floor during early intermission, then rises up enraged!
            return self.j[6] if self.state_t < 1.3 else (self.j[4] if self.state_t < 2.0 else self.j[0])
        if self.lift_qte is not None or self.jay_exhaust > 0:
            return self.j[4] if int(self.t * 5) % 2 == 0 else self.j[6]
        if self.jay_hurt > 0:
            return self.j[4]
        if self.throw_phase:
            return {"wind": self.j[1], "release": self.j[2], "follow": self.j[3]}[self.throw_phase[0]]
        return self.j[0]

    def _draw_jayvee(self):
        if self.jay_fly is not None:
            x, y, ang = self.jay_fly[0], self.jay_fly[1], self.jay_fly[2]
            self.j[5].draw_center(x, y + 240, FIGHT_SCALE, 255, -ang, flip=True)
            return
        im = self._jay_pose()
        bob = math.sin(self.t * 6) * 4 if self.jay_exhaust > 0 else (math.sin(self.t * 4 + 1) * 3 if im is self.j[0] else 0)
        tint = (255, 150, 150) if self.jay_hurt > 0 and int(self.t * 20) % 2 == 0 else None
        im.draw(JAY_X, GROUND_Y + bob, FIGHT_SCALE, flip=True, feet=self.j_feet, tint=tint)

        # Overhead Retro "!" Danger Badge during heavy throw windup
        if self.danger_telegraph and self.state == PLAY:
            badge_x = JAY_X - 15
            badge_y = GROUND_Y + 500
            pulse = 1.0 + 0.10 * math.sin(self.t * 24)
            ui.draw_retro_plate(badge_x, badge_y, 56 * pulse, 44 * pulse, (255, 40, 40, 255), cut=6)
            pal = "white" if int(self.t * 20) % 2 == 0 else "red"
            ui.draw_pixel_text("!", badge_x, badge_y, pal_name=pal, scale=3)

        # Overhead Dizzy Stars while Jayvee is stunned during lift QTE or exhaust
        if (self.lift_qte is not None or self.jay_exhaust > 0) and self.state == PLAY:
            self._draw_dizzy_stars()

    def _draw_dizzy_stars(self):
        cx, cy = JAY_X - 15, GROUND_Y + 490
        rx, ry = 42.0, 14.0
        for i in range(3):
            ang = self.t * 5.0 + i * (math.tau / 3)
            sx = cx + math.cos(ang) * rx
            sy = cy + math.sin(ang) * ry
            size = 7.0 + 2.0 * math.sin(ang)
            pts = [(sx, sy + size), (sx + size * 0.7, sy), (sx, sy - size), (sx - size * 0.7, sy)]
            arcade.draw_polygon_filled(pts, (255, 230, 80) if i != 1 else (255, 255, 180))
            arcade.draw_polygon_outline(pts, (200, 140, 20), 1.5)

    def _draw_aura(self):
        cx, cy = SEAN_X + 10, GROUND_Y + 230
        pulse = math.sin(self.t * 9)
        for i in range(6):
            sc = 1.0 + i * 0.13 + 0.04 * pulse
            arcade.draw_ellipse_filled(cx, cy, 330 * sc, 560 * sc, (255, 214, 60, max(14, 78 - 12 * i)))
        for k in range(16):
            a = k / 16 * math.tau + self.t * 0.8
            r = 215 + 12 * math.sin(self.t * 11 + k)
            length = 70 + 45 * math.sin(self.t * 13 + k * 1.7)
            bx, by = cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 1.18
            tx, ty = cx + math.cos(a) * (r + length) * 0.78, cy + math.sin(a) * (r + length) * 1.18
            px, py = -math.sin(a) * 22, math.cos(a) * 22
            arcade.draw_triangle_filled(bx + px, by + py, bx - px, by - py, tx, ty, (255, 232, 90, 150))

    # --- items
    def _draw_items(self):
        for it in self.items:
            r = max(it["img"].w, it["img"].h) * it["scale"] * 0.5

            # Ghost trail afterimages along curved/arc trick trajectory
            if it.get("trick") and it["state"] == "in":
                ghost_col = (130, 220, 255) if it["trick"]["type"] == "curve" else (255, 220, 130)
                for g in (2, 1):
                    gx = it["x"] - it["vx"] * (g * 0.024)
                    gp = max(0.0, min(1.0, (it["x0"] - gx) / (it["x0"] - HIT_X)))
                    gy = self._eval_item_y(it, gp)
                    ghost_a = int(90 * (1 - g * 0.35))
                    it["img"].draw_center(gx, gy, it["scale"] * 0.92, ghost_a, it["angle"] - g * 14, tint=ghost_col)

            arcade.draw_circle_filled(it["x"], it["y"], r, (10, 8, 20, 120))
            if it["heavy"] and it["state"] == "in":
                pulse = 1.0 + 0.08 * math.sin(self.t * 16)
                arcade.draw_circle_outline(it["x"], it["y"], r * 1.15 * pulse, (255, 70, 60, 235), 6)
            else:
                arcade.draw_circle_outline(it["x"], it["y"], r, (255, 255, 255, 150), 3)
            it["img"].draw_center(it["x"], it["y"], it["scale"], 255, it["angle"])
        # lane marker for the nearest incoming item
        near = [it for it in self.items if it["state"] == "in" and it["x"] - HIT_X < 420]
        if near and self.state == PLAY:
            it = min(near, key=lambda i: i["x"])
            ly = LANE_Y[it["lane"]]
            a = int(120 + 100 * math.sin(self.t * 18))
            arcade.draw_triangle_filled(HIT_X + 62, ly, HIT_X + 96, ly + 18, HIT_X + 96, ly - 18, (255, 70, 60, a))

    def _draw_chair(self):
        # 1. Flying chair during ULT
        c = self.ult_chair
        if c:
            p = min(1.0, c["t"] / CHAIR_FLIGHT)
            for g in range(4):
                q = max(0.0, p - g * 0.06)
                x = lerp(c["x0"], JAY_HIT_X, q)
                y = lerp(c["y0"], GROUND_Y + 250, q) + math.sin(q * math.pi) * 60
                self.chair.draw_center(x, y, 0.62, int(255 * (1 - g * 0.27)), -q * 720 - g * 8)
            return

        # 2. Hoisted overhead behind head during ULT windup (t < 0.45)
        if self.state == ULT and self.state_t < 0.45:
            self.chair.draw_center(SEAN_X + 45, GROUND_Y + 390, 0.62, 255, -35)
            return

        # 3. During Lifting QTE
        if self.lift_qte is not None:
            prog = self.lift_qte["prog"]
            if prog < 0.35:
                self.chair.draw_center(SEAN_X + 95, GROUND_Y + 85, 0.60, 255, -75)
            else:
                lift_f = (prog - 0.35) / 0.65
                cy = lerp(GROUND_Y + 85, GROUND_Y + 280, lift_f)
                cx = SEAN_X + 85 + random.uniform(-2, 2)
                ang = lerp(-75, 15, lift_f)
                self.chair.draw_center(cx, cy, 0.60, 255, ang)
            return

        # 4. Dropped on floor if Sean failed QTE
        if self.sean_exhaust > 0:
            self.chair.draw_center(SEAN_X + 105, GROUND_Y + 80, 0.60, 255, -80)
            return

    def _draw_speed_lines(self):
        t = self.state_t
        if t > 2.0:
            return
        a = int(190 * min(1.0, t / 0.3) * (1 - max(0.0, (t - 1.5) / 0.5)))
        cx, cy = (W / 2, H / 2)
        for _ in range(44):
            ang = random.uniform(0, math.tau)
            r0 = random.uniform(420, 760)
            r1 = r0 + random.uniform(300, 700)
            arcade.draw_line(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * 0.7,
                             cx + math.cos(ang) * r1, cy + math.sin(ang) * r1 * 0.7, (255, 255, 255, a),
                             random.uniform(2, 6))

    # --- HUD
    def _draw_bar(self, x, y, s, frac, mirror: bool):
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
            left = x + x0 * s if not mirror else x + x0 * s
            if mirror:      # drains from the left end
                arcade.draw_lbwh_rectangle_filled(x + x0 * s, yb, empty, bh, (38, 14, 18, 255))
            else:           # drains from the right end
                arcade.draw_lbwh_rectangle_filled(x + x1 * s - empty, yb, empty, bh, (38, 14, 18, 255))

    def _draw_hud(self):
        s = 0.95
        # portraits
        for who, cx in (("sean", 112), ("jayvee", W - 112)):
            arcade.draw_circle_filled(cx, H - 112, 62, (18, 22, 40, 255))
            arcade.draw_texture_rect(self.portraits[who], arcade.rect.XYWH(cx, H - 112, 104, 104))
            arcade.draw_circle_outline(cx, H - 112, 62, ui.GOLD, 4)
        bar_w = self.hud_tex.w * s
        self._draw_bar(190, H - 150, s, self.sean_hp / 100.0, False)
        self._draw_bar(W - 190 - bar_w, H - 150, s, self.jay_hp / 100.0, True)
        for t in (self.name_sean, self.name_jay):
            tx = t.x if t.anchor_x == "left" else t.x - t.content_width
            ui.draw_panel(tx - 14, t.y - 21, t.content_width + 28, 42, radius=21, top=(10, 12, 24, 215),
                          bottom=(10, 12, 24, 215), shadow=False, pad=2)
            t.draw()

        # super meter
        mx, my, mw, mh = 232, H - 226, 392, 22
        arcade.draw_lbwh_rectangle_filled(mx - 3, my - 3, mw + 6, mh + 6, (10, 10, 20, 235))
        frac = self.meter / METER_MAX
        if frac > 0:
            top, bot = ((255, 250, 190, 255), (255, 214, 60, 255)) if self.ready and int(self.t * 8) % 2 == 0 \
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
        if self.round >= 2:
            arcade.draw_lbwh_rectangle_filled(jx - 3, my - 3, mw + 6, mh + 6, (10, 10, 20, 235))
            arcade.draw_lbwh_rectangle_outline(jx - 3, my - 3, mw + 6, mh + 6, (255, 255, 255, 120), 2)
            gap = 6
            seg_w = (mw - 2 * gap) / 3
            for i in range(3):
                sx = jx + i * (seg_w + gap)
                if i < self.jay_heavy_hits:
                    if self.jay_exhaust > 0:
                        s_top, s_bot = ((255, 240, 160, 255), (255, 80, 40, 255)) if int(self.t * 8) % 2 == 0 \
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

        # timer
        ui.draw_pill(W / 2, H - 100, 200, 110, (24, 28, 48, 240), (10, 12, 24, 240), border=ui.GOLD + (255,), border_w=3)
        secs = max(0, math.ceil(self.time_left))
        self.timer_txt.text = str(secs)
        low = secs <= 10 and self.state == PLAY
        self.timer_txt.color = (255, 80, 64) if low and int(self.t * 4) % 2 == 0 else ui.WHITE
        self.timer_lbl.draw()
        self.timer_txt.draw()

        if self.handicap and self.state in (INTRO, PLAY) and self.t < 4.5:
            self.note_txt.draw()
        self._draw_combo()
        self._draw_hints()

    def _draw_combo(self):
        if self.combo < 2 and self.combo_break_t <= 0:
            return

        cx, cy = 240, H - 280

        # If combo was broken recently:
        if self.combo_break_t > 0:
            prog = 1.0 - self.combo_break_t / 0.8
            alpha = int(255 * (1.0 - prog))
            ui.draw_retro_plate(cx, cy, 230, 48, (255, 70, 60, alpha), cut=6)
            ui.draw_pixel_text("COMBO BREAK!", cx, cy, pal_name="red", scale=2)
            return

        # Active Combo UI
        pop_scale = 1.0 + (ease_back(self.combo_pop / 0.25) * 0.35 if self.combo_pop > 0 else 0.0)

        # Determine tier style & palette name
        if self.combo >= 10:
            tier_name = "ON FIRE!"
            pal_name = "fire"
            border_col = (255, 90, 40)
            mult_txt = "x2.0"
        elif self.combo >= 6:
            tier_name = "GREAT!"
            pal_name = "gold"
            border_col = (255, 214, 60)
            mult_txt = "x1.5"
        elif self.combo >= 3:
            tier_name = "GOOD!"
            pal_name = "cyan"
            border_col = (120, 220, 255)
            mult_txt = "x1.2"
        else:
            tier_name = "STREAK"
            pal_name = "white"
            border_col = (200, 210, 230)
            mult_txt = "x1.0"

        # 16-bit arcade beveled plate with scanlines
        ui.draw_retro_plate(cx, cy, 236, 68, border_col, cut=8)

        # Left: Big chunky 16-bit pixel combo number
        num_scale = max(2, min(5, int(4 * pop_scale)))
        ui.draw_pixel_text(f"{self.combo}", cx - 62, cy, pal_name=pal_name, scale=num_scale)

        # Right Top: Pixel word "COMBO"
        ui.draw_pixel_text("COMBO", cx + 28, cy + 14, pal_name="white", scale=2)

        # Right Bottom: Tier label + Multiplier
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

    def _draw_qte_hud(self):
        # 1. Jayvee Exhausted Window: Overhead recovery fuse timer & Finish prompt
        if self.jay_exhaust > 0 and self.state == PLAY and self.lift_qte is None:
            cx, cy = W / 2, H - 250
            t_left = max(0.0, self.jay_exhaust)
            t_frac = max(0.0, min(1.0, t_left / EXHAUST_DUR))
            ui.draw_retro_plate(cx, cy, 540, 115, (255, 80, 70), cut=10)
            ui.draw_pixel_text("JAYVEE EXHAUSTED!", cx, cy + 32, pal_name="red" if int(self.t * 6) % 2 == 0 else "gold", scale=3)
            sub_txt = "PRESS [SPACE] TO SLAM!" if self.ready else "MASH [F] TO PUMMEL!"
            sub_pal = "gold" if self.ready else "cyan"
            ui.draw_pixel_text(sub_txt, cx, cy + 6, pal_name=sub_pal, scale=2)

            # Fuse timer bar
            bar_w, bar_h = 440, 14
            by = cy - 26
            arcade.draw_lbwh_rectangle_filled(cx - bar_w / 2 - 2, by - 2, bar_w + 4, bar_h + 4, (14, 12, 24, 240))
            f_col = (255, 90, 70) if t_frac > 0.3 else (255, 214, 60)
            arcade.draw_lbwh_rectangle_filled(cx - bar_w / 2, by, bar_w * t_frac, bar_h, f_col)
            arcade.draw_lbwh_rectangle_outline(cx - bar_w / 2 - 2, by - 2, bar_w + 4, bar_h + 4, (255, 255, 255, 120), 1)

        # 2. Lifting QTE: Segmented Power Gauge + "SPAM [SPACE]!"
        elif self.lift_qte is not None and self.state == PLAY:
            cx, cy = W / 2, H - 250
            prog = self.lift_qte["prog"]
            t_left = max(0.0, self.lift_qte["t"])
            ui.draw_retro_plate(cx, cy, 520, 115, (255, 214, 60), cut=10)
            ui.draw_pixel_text("SPAM [SPACE]!", cx, cy + 32, pal_name="fire", scale=3)
            ui.draw_pixel_text("LIFT THE CHAIR!", cx, cy + 6, pal_name="white", scale=2)

            # Segmented Power Meter (10 chunks)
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
                    # Color ramp across progress: Cyan -> Gold -> Fire Orange
                    if i < 4:
                        scol = (120, 220, 255)
                    elif i < 7:
                        scol = (255, 220, 60)
                    else:
                        scol = (255, 80, 40)
                    arcade.draw_lbwh_rectangle_filled(sx, my, seg_w, meter_h, scol)
                else:
                    arcade.draw_lbwh_rectangle_filled(sx, my, seg_w, meter_h, (35, 30, 45, 200))
            arcade.draw_lbwh_rectangle_outline(cx - meter_w / 2 - 3, my - 3, meter_w + 6, meter_h + 6, (255, 255, 255, 120), 1)

            # Underneath: Time gauge
            t_frac = max(0.0, min(1.0, t_left / LIFT_TIME))
            ty = my - 14
            arcade.draw_lbwh_rectangle_filled(cx - meter_w / 2, ty, meter_w * t_frac, 6, (255, 80, 70, 220))

        # 3. Sean Exhausted Plate
        elif self.sean_exhaust > 0 and self.state == PLAY:
            cx, cy = SEAN_X + 20, GROUND_Y + 490
            ui.draw_retro_plate(cx, cy, 210, 44, (255, 70, 60), cut=6)
            ui.draw_pixel_text("EXHAUSTED!", cx, cy, pal_name="red", scale=2)

    # --- banners / transitions
    def _pop(self, im, cx, cy, t, width, hold=0.9, out=0.35):
        """Pop-in banner: overshoots in over 0.28s, holds, then fades."""
        if t < 0:
            return
        sc = width / im.w * (ease_back(t / 0.28) if t < 0.28 else 1.0)
        alpha = 255 * (1.0 - max(0.0, (t - hold) / out))
        if alpha > 0 and sc > 0:
            im.draw_center(cx, cy, sc, int(alpha))

    def _draw_banners(self):
        if self.state == INTRO:
            self._pop(self.b_round, W / 2, H / 2 + 90, self.state_t - 0.5, 800, hold=1.7, out=0.4)
        if self.state == INTERMISSION:
            if self.state_t < 1.3:
                p = min(1.0, self.state_t / 0.25)
                sc = ease_back(p)
                ui.draw_retro_plate(W / 2, H / 2 + 90, 600 * sc, 120 * sc, (255, 214, 60), cut=12)
                ui.draw_pixel_text("ROUND 1 WON!", W / 2, H / 2 + 90, pal_name="gold", scale=max(1, int(4 * sc)))
            else:
                p = min(1.0, (self.state_t - 1.3) / 0.25)
                sc = ease_back(p)
                pulse = 1.0 + 0.06 * math.sin(self.state_t * 14)
                ui.draw_retro_plate(W / 2, H / 2 + 90, 640 * sc * pulse, 130 * sc * pulse, (255, 60, 50), cut=14)
                ui.draw_pixel_text("FINAL ROUND!", W / 2, H / 2 + 106, pal_name="red" if int(self.state_t * 8) % 2 == 0 else "fire", scale=max(1, int(4 * sc)))
                ui.draw_pixel_text("FIGHT!", W / 2, H / 2 + 70, pal_name="white", scale=max(1, int(3 * sc)))
        if self.max_banner_t > 0:
            self._pop(self.b_max, SEAN_X + 470, GROUND_Y + 640, 1.2 - self.max_banner_t, 520, hold=0.8, out=0.4)
        if self.state == ULT:
            self._pop(self.b_slam, W / 2, H / 2 + 250, self.state_t - 0.1, 900, hold=0.75, out=0.25)
            if self.ko_t is not None and self.jay_fly is not None:
                self._pop(self.b_ko, W / 2, H / 2 - 10, self.state_t - self.ko_t, 820, hold=1.6, out=0.3)
        if self.state == LOSE:
            if self.lose_kind == "hp":
                self._pop(self.b_ko, W / 2, H / 2 + 40, self.state_t, 900, hold=2.5)
            else:
                sc = ease_back(self.state_t / 0.3)
                self.over_txt.font_size = 110 * max(0.01, sc)
                self.over_txt.draw()

    def _draw_wipe(self):
        """Retro 'blinds' transition at the start of the round."""
        if self.state != INTRO:
            return
        n = 12
        band = H / n
        for i in range(n):
            p = max(0.0, min(1.0, (self.state_t - 0.05 * i) / 0.45))
            h = band * (1 - p)
            if h > 0.5:
                arcade.draw_lbwh_rectangle_filled(0, i * band + (band - h) / 2, W, h, (8, 6, 16, 255))

    def _draw_custom_cursor(self):
        if not self.mouse_visible or self.fade > 200:
            return
        mx, my = self.mouse_x, self.mouse_y

        # 16-bit retro arcade pointer arrow (pointing up-left)
        sh_pts = [
            (mx + 3, my - 3),
            (mx + 25, my - 17),
            (mx + 16, my - 17),
            (mx + 22, my - 30),
            (mx + 16, my - 33),
            (mx + 10, my - 20),
            (mx + 3, my - 25)
        ]
        arcade.draw_polygon_filled(sh_pts, (0, 0, 0, 140))

        out_pts = [
            (mx, my),
            (mx + 22, my - 14),
            (mx + 13, my - 14),
            (mx + 19, my - 27),
            (mx + 13, my - 30),
            (mx + 7, my - 17),
            (mx, my - 22)
        ]
        arcade.draw_polygon_filled(out_pts, (16, 18, 32, 255))
        arcade.draw_polygon_outline(out_pts, (255, 255, 255, 180), 1.5)

        in_pts = [
            (mx + 2, my - 3),
            (mx + 18, my - 14),
            (mx + 11, my - 14),
            (mx + 17, my - 25),
            (mx + 13, my - 27),
            (mx + 8, my - 16),
            (mx + 2, my - 20)
        ]
        col = (255, 240, 140, 255) if self.bash_t > 0 else (255, 214, 60, 255)
        arcade.draw_polygon_filled(in_pts, col)
