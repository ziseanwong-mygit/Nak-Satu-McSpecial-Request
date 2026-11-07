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
LANE_COOLDOWN = 0.13         # seconds before the tray can change height again
DOUBLE_FROM = 0.45           # round progress after which Jayvee may throw two items in a row ...
DOUBLE_CHANCE = 0.5          # ... with this chance, the second one in a different lane
DOUBLE_DELAY = 0.40          # seconds between the two items of a double throw
HEAVY_CHIP = 5.0             # heavy (red-ringed) items punch through a plain block for this much damage;
                             # only a PARRY stops them cleanly
PARRY_WINDOW = 0.18          # how long a tray bash can parry
PARRY_REACH = 260.0          # an item this close (px) to the tray can be parried
BASH_COOLDOWN = 0.55         # tray is lowered (can't block) after a whiffed bash
LANE_REPEAT = 0.0            # (taps only)

# ------------------------------------------------------------------ layout
SEAN_X, JAY_X, GROUND_Y = 260.0, 1660.0, 120.0      # fighters stand almost at the screen edges
CHAIR_FLIGHT = 0.55                                # seconds the thrown chair takes to reach Jayvee
FIGHT_SCALE = 1.75
LANE_Y = (GROUND_Y + 125, GROUND_Y + 235, GROUND_Y + 365)        # tray centre: low, middle, high
HIT_X = SEAN_X + 150.0
JAY_HIT_X = JAY_X - 130.0

INTRO, PLAY, ULT, LOSE = range(4)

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
                       "s4_meter_full.wav", "s4_splash.wav", "chair_smash_sound.wav", "s4_ko.wav", "s4_round.wav", "phonk_menu.wav")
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
        self.press_txt = arcade.Text("PRESS  [SPACE]", SEAN_X + 40, GROUND_Y + 640, (255, 236, 120), font_size=40,
                                     font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.note_txt = arcade.Text("The nugget is gone!  Sean starts with less health.", W / 2, H - 290,
                                    (255, 214, 140), font_size=24, font_name=FONT_BOLD, anchor_x="center",
                                    anchor_y="center")
        self.over_txt = arcade.Text("TIME UP!", W / 2, H / 2 + 40, (255, 90, 70), font_size=110, font_name=FONT_BOLD,
                                    anchor_x="center", anchor_y="center")
        self.hints = [(["W", "S"], "Tray up / down"), (["F"], "Bash: parry red items"), (["Space"], "Super (meter full)")]
        self.hint_txt = [arcade.Text(c, 0, 0, ui.MUTED, font_size=22, font_name=FONT, anchor_y="center")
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
        if self.music is None:
            self.music = self.sfx.loop("phonk_menu", 0.22)

    def on_hide_view(self):
        Sfx.stop(self.music)
        self.music = None

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        if symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            return
        if self.state != PLAY:
            return
        if symbol in (arcade.key.W, arcade.key.UP, arcade.key.S, arcade.key.DOWN):
            step = 1 if symbol in (arcade.key.W, arcade.key.UP) else -1
            new = max(0, min(2, self.lane + step))
            if new != self.lane and self.lane_cd <= 0:
                self.lane = new
                self.lane_cd = LANE_COOLDOWN
        elif symbol == arcade.key.F:
            self._bash()
        elif symbol == arcade.key.SPACE and self.ready:
            self._start_ultimate()

    # ------------------------------------------------------------------ actions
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

    def _sean_hit(self, item):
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
        self.sean_hp = max(0.0, self.sean_hp - HEAVY_CHIP)
        self.sean_hurt = 0.2
        self.shake, self.shake_amp = 0.12, 5
        self.splashes.append([item["x"], item["y"], 0.0, 0.7])
        self._hit_sound(item, 0.55)
        if self.sean_hp <= 0 and self.state == PLAY:
            self._lose("hp")

    def _block(self, item):
        self._add_meter(BLOCK_METER)
        self.sean_block = 0.14
        self.fx.burst(HIT_X + 20, item["y"], 10, [(255, 255, 255), (255, 220, 120)], speed=(120, 380), size=(4, 9))
        self.sfx.play("tray_block_sound", 0.8)

    def _parry(self, item):
        self.bash_hit = True
        self.bash_cd = 0.0
        self._add_meter(PARRY_METER)
        item["state"] = "out"
        item["vx"] = abs(item["speed"]) * 1.5
        item["spin"] *= -1.6
        self.sean_block = 0.18
        self.fx.burst(HIT_X + 20, item["y"], 18, [(255, 255, 255), (120, 220, 255), (255, 236, 120)],
                      speed=(160, 520), size=(5, 11))
        self.sfx.play("s4_parry", 0.9)

    def _lose(self, kind: str):
        self.state = LOSE
        self.state_t = 0.0
        self.lose_kind = kind
        self.items.clear()
        self.pending = None
        self.jay_laugh = 99.0
        self.sfx.play("s4_ko", 0.8)

    def _start_ultimate(self):
        self.state = ULT
        self.state_t = 0.0
        self.ult_fired = False
        self.ult_chair = None
        for it in self.items:
            self.fx.burst(it["x"], it["y"], 6, [(255, 255, 255)], speed=(80, 260))
        self.items.clear()
        self.throw_phase = None
        self.pending = None
        self.sfx.play("s4_meter_full", 0.6)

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
            self.camera.position = (W / 2 + random.uniform(-amp, amp), H / 2 + random.uniform(-amp, amp))
        else:
            self.camera.position = (W / 2, H / 2)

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

    def _update_play(self, dt: float):
        self.time_left -= dt
        progress = 1.0 - max(0.0, self.time_left) / FIGHT_SECONDS
        self.bash_cd = max(0.0, self.bash_cd - dt)
        self.lane_cd = max(0.0, self.lane_cd - dt)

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

        self._update_thrower(dt, progress)
        self._update_items(dt)

        if self.time_left <= 0 and self.state == PLAY:
            self.time_left = 0.0
            self._lose("time")

    def _update_thrower(self, dt: float, progress: float):
        if self.pending:
            self.pending[0] -= dt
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
            spec = (random.choice(ITEMS), lane)
            if progress >= DOUBLE_FROM and random.random() < DOUBLE_CHANCE:
                other = random.choice([l for l in range(3) if l != lane])
                self.pending = [WIND_UP + DOUBLE_DELAY, (random.choice(ITEMS), other)]
            self.throw_phase = ("wind", WIND_UP, spec)
            self.throw_timer = lerp(THROW_GAP_START, THROW_GAP_END, progress)
            self.sfx.play("s4_throw", 0.55)

    def _spawn_item(self, spec, progress: float):
        (name, scale, spin, heavy), lane = spec
        hx, hy = self.j[2].hand(flip=True, scale=FIGHT_SCALE)
        x0, y0 = JAY_X + hx, GROUND_Y + hy
        speed = lerp(*ITEM_SPEED, random.random()) * (1.0 + SPEED_RAMP * progress)
        self.items.append({"img": img(name), "scale": scale, "spin": spin, "angle": 0.0, "x": x0, "y": y0,
                           "x0": x0, "y0": y0, "lane": lane, "vx": -speed, "speed": speed, "state": "in", "heavy": heavy})

    def _update_items(self, dt: float):
        keep = []
        for it in self.items:
            it["x"] += it["vx"] * dt
            it["angle"] += it["spin"] * dt
            if it["state"] == "in":
                p = max(0.0, min(1.0, (it["x0"] - it["x"]) / (it["x0"] - HIT_X)))
                it["y"] = lerp(it["y0"], LANE_Y[it["lane"]], ease_back(p) if p < 1 else 1.0)
                dx = it["x"] - HIT_X
                on_lane = it["lane"] == self.lane
                # a bash inside the window parries an item that is close enough, in the tray's lane
                if self.bash_t > 0 and on_lane and -30.0 <= dx <= PARRY_REACH:
                    self._parry(it)
                elif dx <= 0:
                    if on_lane and self.bash_cd <= 0:
                        if it["heavy"]:
                            self._chip(it)
                        else:
                            self._block(it)
                    else:
                        self._sean_hit(it)
                    continue
            else:      # reflected, flying back at Jayvee
                if it["x"] >= JAY_HIT_X:
                    self.jay_hp = max(JAY_FLOOR, self.jay_hp - JAY_REFLECT_DAMAGE)
                    self.jay_hurt = 0.35
                    self.splashes.append([it["x"], it["y"], 0.0, 0.9])
                    self._hit_sound(it, 0.6)
                    self.shake, self.shake_amp = 0.12, 5
                    continue
            keep.append(it)
        self.items = keep

    def _update_ult(self, dt: float):
        t = self.state_t
        hx, hy = self.s_fight[5].hand(scale=FIGHT_SCALE)
        if t >= 0.55 and not self.ult_fired:
            self.ult_fired = True
            self.ult_chair = {"x0": SEAN_X + hx, "y0": GROUND_Y + hy, "t": 0.0}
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
        self.shake, self.shake_amp = 0.55, 24
        self.fx.burst(JAY_HIT_X, GROUND_Y + 260, 46, [(255, 255, 255), (255, 214, 80), (255, 120, 40)],
                      speed=(250, 900), size=(8, 18), gravity=300)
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

        # ground shadows
        for x in (SEAN_X, JAY_X):
            arcade.draw_ellipse_filled(x, GROUND_Y - 6, 300, 44, (0, 0, 0, 90))

        if self.ready and self.state == PLAY:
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
        self._draw_banners()
        self._draw_wipe()
        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (255, 255, 255, int(235 * min(1.0, self.flash))))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))

    # --- characters
    def _sean_pose(self):
        """-> (image, scale multiplier) for Sean's current pose."""
        k = self.k_tray
        if self.state == ULT:
            return (self.s_fight[4] if self.state_t < 0.55 else self.s_fight[5]), 1.0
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
        bob = math.sin(self.t * 4) * 3 if self.state in (INTRO, PLAY) and self.bash_t <= 0 else 0
        tint = (255, 150, 150) if self.sean_hurt > 0 and int(self.t * 20) % 2 == 0 else None
        im.draw(SEAN_X, GROUND_Y + bob, FIGHT_SCALE * k, tint=tint)

    def _jay_pose(self):
        if self.jay_fly is not None:
            return self.j[5]
        if self.state == LOSE and self.jay_laugh > 0:
            return self.j[7]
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
        bob = math.sin(self.t * 4 + 1) * 3 if im is self.j[0] else 0
        tint = (255, 150, 150) if self.jay_hurt > 0 and int(self.t * 20) % 2 == 0 else None
        im.draw(JAY_X, GROUND_Y + bob, FIGHT_SCALE, flip=True, feet=self.j_feet, tint=tint)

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
        c = self.ult_chair
        if not c:
            return
        p = min(1.0, c["t"] / CHAIR_FLIGHT)
        for g in range(4):
            q = max(0.0, p - g * 0.06)
            x = lerp(c["x0"], JAY_HIT_X, q)
            y = lerp(c["y0"], GROUND_Y + 250, q) + math.sin(q * math.pi) * 60
            self.chair.draw_center(x, y, 0.62, int(255 * (1 - g * 0.27)), -q * 720 - g * 8)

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
        if self.ready and self.state == PLAY:
            cx, cy = SEAN_X + 20, GROUND_Y + 640 + math.sin(self.t * 6) * 6
            ui.draw_pill(cx, cy, 420, 80, (22, 26, 48, 245), (8, 10, 22, 245), border=ui.GOLD + (255,),
                         glow=(255, 200, 40, 140), border_w=4)
            self.press_txt.x, self.press_txt.y = cx, cy
            self.press_txt.color = (255, 236, 120, int(215 + 40 * math.sin(self.t * 10)))
            self.press_txt.draw()
        self._draw_hints()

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
