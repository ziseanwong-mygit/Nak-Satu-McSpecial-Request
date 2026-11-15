"""
Scene 4 - the 1v1 fight (Sean vs Jayvee) in the retro 16-bit arena.

Core orchestrator / controller that coordinates:
  - FightHUD (hud.py)
  - ProjectileManager (projectiles.py)
  - UltimateController (ultimate.py)
  - FighterRenderer (fighters.py)
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
from ..common import make_camera, img, Sfx, Particles, S4_DIR
from ..result import WinView, FightOverView
from .config import (
    W, H, FIGHT_SECONDS, SEAN_MAX_HP, HANDICAP_HP, HIT_DAMAGE, METER_MAX,
    BLOCK_METER, PARRY_METER, HIT_METER_LOSS, METER_DECAY, METER_DECAY_DELAY,
    LANE_COOLDOWN, PARRY_WINDOW, BASH_COOLDOWN, RECOVER_HP, PENALTY_METER,
    LIFT_TIME, LIFT_TAP_GAIN, LIFT_DECAY, SEAN_EXHAUST_DUR, HEAVY_CHIP,
    SEAN_X, JAY_X, GROUND_Y, HIT_X, LANE_Y, INTRO, PLAY, INTERMISSION, ULT, LOSE, ITEMS
)
from .hud import FightHUD
from .projectiles import ProjectileManager
from .ultimate import UltimateController
from .fighters import FighterRenderer


class FightView(arcade.View):
    def __init__(self, handicap: bool = False, start_round: int = 1):
        super().__init__()
        self.camera = make_camera()
        self.handicap = handicap
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_fight.jpeg")).convert("RGBA"))

        # Sprite sheets
        self.s_tray = [img(f"sean_tray_{i}") for i in range(8)]
        self.s_fight = [img(f"sean_fight_{i}") for i in range(8)]
        self.j = [img(f"jayvee_fight_{i}") for i in range(8)]
        self.splash = img("fx_splash")

        # Subsystems
        self.hud = FightHUD(self.s_fight[0], self.j[0])
        self.projectiles = ProjectileManager()
        self.ultimate = UltimateController()
        self.fighters = FighterRenderer(self.s_tray, self.s_fight, self.j)

        # Audio
        self.sfx = Sfx("tray_block_sound.wav", "s4_parry.wav", "s4_throw.wav", "s4_hit.wav", "s4_whiff.wav",
                       "s4_meter_full.wav", "s4_splash.wav", "chair_smash_sound.wav", "s4_ko.wav", "s4_round.wav",
                       "phonk_menu.wav", "s4_qte_ok.wav", "s4_qte.wav", "click.wav")
        self.music = None

        # Combat & Round State
        self.round = start_round
        self.state = INTRO
        self.t = 0.0
        self.state_t = 0.0
        self.lane = 1
        # When Round 2 starts, both characters have health restored to full (100 HP)
        if start_round == 2:
            self.sean_hp = SEAN_MAX_HP
            self.jay_hp = 100.0
        else:
            self.sean_hp = HANDICAP_HP if handicap else SEAN_MAX_HP
            self.jay_hp = 100.0
        self.meter = 0.0
        self.ready = False
        self.ready_t = 0.0
        self.since_gain = 0.0
        self.time_left = FIGHT_SECONDS
        self.fx = Particles()
        self.splashes = []             # [x, y, age, scale]

        self.bash_t = 0.0              # >0 while a bash can still parry
        self.bash_hit = False
        self.bash_cd = 0.0
        self.parry_rings = []          # [x, y, age, max_age, max_r]
        self.hitstop = 0.0             # micro-freeze hitstop on heavy clashes/parries
        self.lane_cd = 0.0
        self.sean_hurt = 0.0
        self.sean_block = 0.0
        self.jay_hurt = 0.0
        self.jay_laugh = 0.0
        self.shake = 0.0
        self.shake_amp = 0.0
        self.flash = 0.0
        self.fade = 255.0
        self.leaving = None            # "win" / "hp" / "time" once closing fade starts
        self.lose_kind = None
        self.max_banner_t = 0.0
        self.aura_spark = 0.0
        self._round_snd = False

        self.pummel_t = 0.0
        self.pummel_cd = 0.0
        self.combo = 0
        self.combo_pop = 0.0
        self.combo_break_t = 0.0

        self.jay_heavy_hits = 0
        self.jay_exhaust = 0.0
        self.lift_qte = None           # None or {"t": float, "prog": float}
        self.sean_exhaust = 0.0
        self.camera_zoom = 1.0
        self.cam_base = (W / 2, H / 2)

        self.mouse_x = W / 2
        self.mouse_y = H / 2
        self.mouse_visible = False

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
        self.mouse_x, self.mouse_y = x, y
        self.mouse_visible = True
        if self.state == PLAY and self.sean_exhaust <= 0:
            target = 2 if y > 420 else (0 if y < 300 else 1)
            if target != self.lane and self.lane_cd <= 0:
                self.lane = target
                self.lane_cd = LANE_COOLDOWN

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int):
        self.mouse_x, self.mouse_y = x, y
        self.mouse_visible = True
        if self.lift_qte is not None:
            if button == arcade.MOUSE_BUTTON_LEFT:
                self._tap_lift_qte()
            return

        if self.state != PLAY or self.sean_exhaust > 0:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            if self.jay_exhaust > 0 and self.lift_qte is None:
                self._pummel_jayvee()
            else:
                self._bash()
        elif button == arcade.MOUSE_BUTTON_RIGHT and self.ready:
            if self.round == 1 or self.jay_exhaust > 0:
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

        if self.lift_qte is not None:
            if symbol == arcade.key.SPACE:
                self._tap_lift_qte()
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
            if self.round == 1 or self.jay_exhaust > 0:
                self._start_lift_qte()
            else:
                self._punish_unsafe_super()

    def _tap_lift_qte(self):
        self.lift_qte["prog"] = min(1.0, self.lift_qte["prog"] + LIFT_TAP_GAIN)
        self.sfx.play("click", 0.6)
        self.fx.burst(SEAN_X + 60, GROUND_Y + 110 + self.lift_qte["prog"] * 160, 4,
                      [(255, 230, 120), (255, 255, 255)], speed=(40, 140))
        if self.lift_qte["prog"] >= 1.0:
            self.ultimate.start(self)

    # ------------------------------------------------------------------ combat actions
    def _pummel_jayvee(self):
        if self.pummel_cd > 0 or self.state != PLAY or self.sean_exhaust > 0:
            return
        self.pummel_cd = 0.20
        self.pummel_t = 0.25

        self._on_combo_inc(1)
        mult = self._combo_mult()
        self._add_meter(PARRY_METER * mult)

        self.jay_hp = max(20.0, self.jay_hp - 8.0)
        self.jay_hurt = 0.28
        self.shake, self.shake_amp = 0.14, 5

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
        # Defensive warm-amber / copper crumbs & sparks bouncing down
        colors = [(255, 205, 80), (240, 150, 40), (255, 235, 150)]
        count = 10 if self.combo < 6 else (14 if self.combo < 10 else 18)
        self.fx.burst(HIT_X + 20, item["y"], count, colors, speed=(80, 260), size=(3, 7), gravity=600)
        self.sfx.play("tray_block_sound", 0.8)
        self.shake = max(self.shake, 0.06)
        self.shake_amp = 3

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
        # High-voltage electric cyan & neon blue lightning parry sparks
        if self.combo < 6:
            colors = [(100, 240, 255), (255, 255, 255), (50, 190, 255)]
        elif self.combo < 10:
            colors = [(120, 245, 255), (255, 255, 255), (255, 236, 120), (60, 200, 255)]
        else:
            colors = [(255, 240, 140), (100, 240, 255), (255, 255, 255), (255, 120, 60)]
        count = 20 if self.combo < 6 else (28 if self.combo < 10 else 36)
        self.fx.burst(HIT_X + 20, item["y"], count, colors, speed=(240, 720), size=(5, 13), gravity=150)
        self.sfx.play("s4_parry", 0.95)

        # Expanding circular parry shockwave ring
        ring_r = 135.0 if item.get("heavy") else 95.0
        ring_dur = 0.28 if item.get("heavy") else 0.22
        self.parry_rings.append([HIT_X + 20, item["y"], 0.0, ring_dur, ring_r])
        self.hitstop = 0.04  # brief hitstop crunch

        if item.get("heavy"):
            self.flash = 0.25
            self.shake, self.shake_amp = 0.20, 8
            if self.projectiles.danger_telegraph and self.projectiles.danger_telegraph.get("lane") == item.get("lane"):
                self.projectiles.danger_telegraph = None

    def _win_round_1(self):
        self.state = INTERMISSION
        self.state_t = 0.0
        self.projectiles.clear()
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
        self.projectiles.clear()
        self.jay_laugh = 99.0
        self.sfx.play("s4_ko", 0.8)

    def _start_lift_qte(self):
        self.lift_qte = {"t": LIFT_TIME, "prog": 0.0}
        self.jay_exhaust = 0.0
        self.pummel_t = 0.0
        self.pummel_cd = 0.0
        for it in self.projectiles.items:
            self.fx.burst(it["x"], it["y"], 6, [(255, 255, 255)], speed=(80, 260))
        self.projectiles.clear()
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

        self.projectiles.throw_phase = ("wind", 0.08, (random.choice(ITEMS), random.choice((0, 1)), None))
        self.projectiles.throw_timer = 0.35
        self.sfx.play("s4_throw", 0.8)

    def _punish_unsafe_super(self):
        self.sfx.play("s4_whiff", 0.7)
        self.sfx.play("s4_hit", 0.9)
        self.sfx.play("tray_block_sound", 0.95)
        self.sfx.play("chair_smash_sound", 0.7)
        self.shake, self.shake_amp = 0.35, 12
        self.flash = 0.25

        self.sean_hp = max(0.0, self.sean_hp - HIT_DAMAGE * 1.5)
        self.sean_hurt = 0.40
        self.sean_exhaust = SEAN_EXHAUST_DUR
        self.meter = PENALTY_METER
        self.since_gain = 0.0
        self.ready = False

        self.splashes.append([SEAN_X + 60, GROUND_Y + 180, 0.0, 1.0])
        self.fx.burst(SEAN_X + 60, GROUND_Y + 180, 24,
                      [(255, 60, 40), (255, 140, 40), (255, 255, 255)], speed=(120, 440))
        self.fx.burst(SEAN_X + 90, GROUND_Y + 50, 16, [(120, 110, 100), (200, 200, 200)], speed=(60, 220))

        self.projectiles.throw_phase = ("wind", 0.08, (random.choice(ITEMS), random.choice((0, 1)), None))
        self.projectiles.throw_timer = 0.35
        self.sfx.play("s4_throw", 0.8)

        if self.sean_hp <= 0 and self.state == PLAY:
            self._lose("hp")

    # ------------------------------------------------------------------ game loop
    def on_update(self, dt: float):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.state_t += dt
        self.fx.update(dt)
        for s in self.splashes:
            s[2] += dt
        self.splashes = [s for s in self.splashes if s[2] < 0.45]
        for r in self.parry_rings:
            r[2] += dt
        self.parry_rings = [r for r in self.parry_rings if r[2] < r[3]]

        if self.hitstop > 0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return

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
            self.ultimate.update(dt, self)
        elif self.state == LOSE:
            if self.state_t > 1.9 and self.leaving is None:
                self.leaving = self.lose_kind

        if self.leaving:
            self.fade = min(255.0, self.fade + 420 * dt)
            if self.fade >= 255.0:
                if self.leaving == "vs_round2":
                    from ..transition import VsView
                    self.window.show_view(VsView(self.handicap, round_num=2))
                elif self.leaving == "win":
                    self.window.show_view(WinView())
                else:
                    self.window.show_view(FightOverView(self.leaving, self.handicap))

    def _update_intermission(self, dt: float):
        if self.state_t >= 1.6 and self.leaving is None:
            self.leaving = "vs_round2"

    def _update_play(self, dt: float):
        self.time_left -= dt
        progress = 1.0 - max(0.0, self.time_left) / FIGHT_SECONDS
        self.bash_cd = max(0.0, self.bash_cd - dt)
        self.lane_cd = max(0.0, self.lane_cd - dt)
        self.pummel_cd = max(0.0, self.pummel_cd - dt)
        if self.pummel_t > 0:
            self.pummel_t = max(0.0, self.pummel_t - dt)

        if self.sean_exhaust > 0:
            self.sean_exhaust = max(0.0, self.sean_exhaust - dt)
            self.projectiles.throw_timer = min(self.projectiles.throw_timer, 0.45)
            if self.sean_exhaust > 0 and random.random() < 0.25:
                self.fx.burst(SEAN_X + 20, GROUND_Y + 330, 1, [(140, 210, 255)], speed=(15, 45), gravity=180)

        if self.jay_exhaust > 0 and self.lift_qte is None:
            self.jay_exhaust = max(0.0, self.jay_exhaust - dt)
            if self.jay_exhaust <= 0:
                self.jay_hp = min(100.0, self.jay_hp + RECOVER_HP)
                self.jay_heavy_hits = 0
                self.sfx.play("s4_whiff", 0.8)
                self.fx.burst(JAY_X, GROUND_Y + 300, 22, [(255, 220, 80), (255, 255, 255)], speed=(90, 320))
                self.jay_laugh = 0.8
                self.sfx.play("s4_hit", 0.6)

        if self.lift_qte is not None:
            self.lift_qte["t"] -= dt
            self.lift_qte["prog"] = max(0.0, self.lift_qte["prog"] - LIFT_DECAY * dt)
            if self.lift_qte["prog"] >= 1.0:
                self.ultimate.start(self)
            elif self.lift_qte["t"] <= 0:
                self._fail_lift_qte()
            return

        if self.combo_pop > 0:
            self.combo_pop = max(0.0, self.combo_pop - dt)
        if self.combo_break_t > 0:
            self.combo_break_t = max(0.0, self.combo_break_t - dt)

        if self.projectiles.danger_telegraph:
            self.projectiles.danger_telegraph["t"] -= dt
            if self.projectiles.danger_telegraph["t"] <= 0:
                self.projectiles.danger_telegraph = None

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

        if self.bash_t > 0:
            self.bash_t -= dt
            if self.bash_t <= 0 and not self.bash_hit:
                self.bash_cd = BASH_COOLDOWN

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
            self.projectiles.update_thrower(dt, progress, self)
        self.projectiles.update_items(dt, self)

        if self.time_left <= 0 and self.state == PLAY:
            self.time_left = 0.0
            self._lose("time")

    # ------------------------------------------------------------------ draw
    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, W, H))

        if self.state == ULT and self.state_t < 2.2:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (10, 6, 24, int(150 * min(1.0, self.state_t / 0.25))))
        elif self.lift_qte is not None and self.state == PLAY:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (10, 6, 20, 130))

        # Ground shadows
        for x in (SEAN_X, JAY_X):
            arcade.draw_ellipse_filled(x, GROUND_Y - 6, 300, 44, (0, 0, 0, 90))

        if self.ready and self.state == PLAY and self.lift_qte is None and self.sean_exhaust <= 0:
            self.fighters.draw_aura(self)

        self.fighters.draw_jayvee(self)
        self.fighters.draw_sean(self)
        self.projectiles.draw(self)
        self.ultimate.draw_chair(self)

        for x, y, age, sc in self.splashes:
            a = int(max(0, min(255, 255 * (1 - age / 0.45))))
            self.splash.draw_center(x, y, sc * (0.5 + age * 1.2) * 0.75, a)

        # Expanding circular parry shockwave rings
        for rx, ry, age, max_age, max_r in self.parry_rings:
            p = max(0.0, min(1.0, age / max_age))
            rad = 14.0 + p * max_r
            ra = int(max(0, min(255, 240 * (1.0 - p ** 1.4))))
            arcade.draw_circle_outline(rx, ry, rad, (100, 240, 255, ra), max(2.0, 5.0 * (1.0 - p)), num_segments=24)
            arcade.draw_circle_outline(rx, ry, rad * 0.72, (255, 255, 255, int(max(0, min(255, ra * 0.8)))), 2, num_segments=20)

        self.fx.draw()

        if self.state == ULT:
            self.ultimate.draw_speed_lines(self)

        self.hud.draw(self)
        self.hud.draw_qte_hud(self)
        self.hud.draw_banners(self)
        self.hud.draw_wipe(self)

        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (255, 255, 255, int(235 * min(1.0, self.flash))))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))

        self.hud.draw_custom_cursor(self)
