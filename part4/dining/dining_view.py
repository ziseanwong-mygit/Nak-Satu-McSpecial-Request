"""
Scene 4 - Enjoying the meal, then the QTE that starts the fight.

Core orchestrator / controller that coordinates:
  - DiningPropsRenderer (props.py)
  - QTEManager (qte.py)
  - DialogueBar, Particles, and Sfx (common.py)
"""

import math
import os
import random

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ..common import make_camera, img, Sfx, DialogueBar, Particles, S4_DIR, lerp
from ..transition import VsView
from .config import (
    W, H, SEAN_X, JAY_X, SEAT_Y, SIT_SCALE, TRAY_X, TRAY_D,
    SEAN_MEAL_X, JAY_MEAL_X, SEAN_DRINK_X, JAY_DRINK_X,
    TOSS_T, STAND_SCALE, STAND_DX, ANGRY_OFFSET, ANGRY_SCALE,
    SEAN_POSE, JAY_POSE, QTE_ZOOM, QTE_FOCUS, NUGGET_D, NUG_LIFT,
    SCRIPT
)
from .props import DiningPropsRenderer
from .qte import QTEManager, ease_back


class DiningView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.bg = arcade.Texture(Image.open(os.path.join(S4_DIR, "bg_dining.jpeg")).convert("RGBA"))

        # Characters
        self.sean = [img(f"sean_sit_{i}") for i in range(6)]
        self.jay = [img(f"jayvee_sit_{i}") for i in range(6)]
        self.jay.append(img("jayvee_fight_8"))      # standing, holding stolen nugget
        self.angry = img("fx_angry")

        # Subsystems
        self.props = DiningPropsRenderer()
        self.qte = QTEManager(self.props.surface_y(NUGGET_D) + NUG_LIFT)
        self.bar = DialogueBar()
        self.fx = Particles()

        # Audio
        self.sfx = Sfx("character_eating_sound.wav", "s4_pour.wav", "s4_qte.wav", "s4_qte_ok.wav", "s4_hit.wav",
                       "crowd_background_noise.wav", "s4_round.wav", "click.wav", "tray_block_sound.wav", "s4_whiff.wav",
                       "s4_splash.wav")
        self.crowd = None

        # Scene State
        self.steps = list(SCRIPT)
        self.i = 0
        self.t = 0.0
        self.clock = 0.0
        self.sean_pose = "idle"
        self.jay_pose = "idle"
        self.cartons = "full"     # "full" -> "empty" -> "gone"
        self.toss_t = 0.0
        self.pile_scale = 0.0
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
        self.bubble_timer = 0.0
        self.leaving = False
        self.handicap = False
        self.fade = 255.0
        self.shake = 0.0

        self._enter_step()

    # ------------------------------------------------------------------ view hooks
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
                self.fx.burst(TRAY_X, self.props.surface_y(TRAY_D) + 15, 30,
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
            self.qte.start(self)

    def _advance(self):
        s = self.step
        if s.get("end") or self.i + 1 >= len(self.steps):
            self.leaving = True
            return
        self.i += 1
        self._enter_step()

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            return
        if symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            return
        if self.leaving:
            return

        if self.step["kind"] == "qte" and self.qte.phase == "window":
            self.qte.handle_key(symbol, self)
            return

        if symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN) and self.step["kind"] == "say":
            self._press_say()

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int):
        if not self.leaving and self.step["kind"] == "say":
            self._press_say()

    def _press_say(self):
        if self.bar.typing:
            self.bar.finish()
        else:
            self._advance()

    # ------------------------------------------------------------------ game loop
    def on_update(self, dt: float):
        dt = min(dt, 1 / 20)
        self.clock += dt
        self.t += dt
        self.bar.update(dt)
        self.shake = max(0.0, self.shake - dt)
        self.fx.update(dt)

        if self.slash_t > 0:
            self.slash_t = max(0.0, self.slash_t - dt)

        # Hot food steam (modulated thermal breathing cycle)
        self.steam_timer += dt
        wave = 0.5 + 0.5 * math.sin(self.clock * 2.8)
        steam_interval = 0.08 + 0.07 * wave
        if self.steam_timer >= steam_interval:
            self.steam_timer = 0.0
            if self.burger_scale > 0.05:
                for mx in (SEAN_MEAL_X, JAY_MEAL_X):
                    drift_x = math.sin(self.clock * 1.5 + mx) * 5.0
                    self.fx.burst(mx + drift_x + random.uniform(-14, 14), self.props.surface_y(0.10) + 16, 1,
                                  [(255, 255, 255), (245, 245, 250)],
                                  speed=(14, 38), life=(1.1, 1.7), size=(8, 16), gravity=-48, spread=(75, 105),
                                  kind="steam")
            if self.pile_scale > 0.1:
                # Fry tray emits warm golden-tinted culinary steam
                drift_x = math.sin(self.clock * 1.5) * 6.0
                self.fx.burst(TRAY_X + drift_x + random.uniform(-26, 26), self.props.surface_y(TRAY_D) + 24, 1,
                              [(255, 255, 255), (255, 250, 230), (250, 246, 236)],
                              speed=(14, 40), life=(1.1, 1.7), size=(8, 18), gravity=-48, spread=(75, 105),
                              kind="steam")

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
            self._update_eating(dt)
        elif kind == "qte":
            self.qte.update(dt, self)

        if self.leaving:
            self.fade = min(255.0, self.fade + 420 * dt)
            if self.fade >= 255.0:
                self.window.show_view(VsView(self.handicap))
        else:
            self.fade = max(0.0, self.fade - 420 * dt)

    def _update_eating(self, dt: float):
        # Phase 1: Burgers (2.5s duration, 2 synchronized deliberate bites)
        if self.t < 2.5:
            self.burger_scale = max(0.0, 1.0 - (self.t / 2.0))
            self.soda_tilt = 0.0
            self.pile_scale = 1.0

            bite_times = (0.35, 1.30)
            bite_active = any(bt <= self.t < bt + 0.50 for bt in bite_times)
            self.sean_pose = "burger" if bite_active else "idle"
            self.jay_pose = "burger" if bite_active else "idle"

            if self.burger_bites < len(bite_times) and self.t >= bite_times[self.burger_bites]:
                self.burger_bites += 1
                self.sfx.play("character_eating_sound", 0.75)
                for mx in (SEAN_MEAL_X, JAY_MEAL_X):
                    self.fx.burst(mx, self.props.surface_y(0.10) + 12, 10,
                                  [(220, 170, 70), (190, 130, 45), (250, 215, 130)],
                                  speed=(60, 200), life=(0.5, 0.9), size=(4, 7), gravity=450)
        # Phase 2: Sodas
        elif self.t < 4.2:
            self.burger_scale = 0.0
            tilt_prog = math.sin((self.t - 2.5) / 1.7 * math.pi)
            self.soda_tilt = tilt_prog * 16.0
            self.pile_scale = 1.0
            self.sean_pose = "idle"
            self.jay_pose = "idle"
            if self.t >= 2.6 and not self.soda_fizz_done:
                self.soda_fizz_done = True
                self.sfx.play("s4_splash", 0.75)
            self.bubble_timer += dt
            if self.bubble_timer >= 0.16:
                self.bubble_timer = 0.0
                for dx in (SEAN_DRINK_X, JAY_DRINK_X):
                    for _ in range(random.randint(1, 2)):
                        self.fx.burst(dx + random.uniform(-6, 6), self.props.surface_y(0.72) + 38, 1,
                                      [(180, 225, 255), (210, 240, 255), (255, 255, 255)],
                                      speed=(25, 75), life=(0.8, 1.4), size=(4, 9), gravity=-90, spread=(70, 110),
                                      kind="bubble")
        # Phase 3: Shared Fries (2 natural snack waves matching the tray state)
        else:
            self.burger_scale = 0.0
            self.soda_tilt = 0.0

            fry_munching = (4.25 <= self.t < 4.75) or (5.15 <= self.t < 5.60)
            self.sean_pose = "fry" if fry_munching else "idle"
            self.jay_pose = "eat" if fry_munching else "idle"

            if self.t < 5.1:
                self.pile_scale = 0.45
                if self.t >= 4.25 and not self.fries_crumb_done:
                    self.fries_crumb_done = True
                    self.sfx.play("character_eating_sound", 0.75)
                    self.fx.burst(TRAY_X, self.props.surface_y(TRAY_D) + 15, 12,
                                  [(255, 215, 80), (230, 175, 40)],
                                  speed=(80, 220), life=(0.5, 0.9), size=(4, 8), gravity=500)
            else:
                self.pile_scale = 0.0
                self.fry_left = True
                if self.t >= 5.15 and self.ate == 0:
                    self.ate = 1
                    self.sfx.play("character_eating_sound", 0.75)
                    self.fx.burst(TRAY_X, self.props.surface_y(TRAY_D) + 15, 10,
                                  [(255, 215, 80), (230, 175, 40)],
                                  speed=(60, 180), life=(0.5, 0.9), size=(4, 7), gravity=500)
        if self.t >= 5.9:
            self.sean_pose = self.jay_pose = "idle"
            self._advance()

    # ------------------------------------------------------------------ draw
    def _apply_camera(self):
        k = self.qte.zoom_k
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

        self.props.draw_floor_shadows()

        breathe = math.sin(self.clock * 2.4) * 3
        sp = self.sean[SEAN_POSE[self.sean_pose]]
        jp = self.jay[JAY_POSE[self.jay_pose]]
        sp.draw(SEAN_X, SEAT_Y + breathe, SIT_SCALE * self.sean[0].body_h / sp.body_h)
        if self.jay_pose == "nugget":
            jp.draw(JAY_X + STAND_DX, SEAT_Y + 6 + breathe * 0.4, STAND_SCALE, flip=True)
        else:
            jp.draw(JAY_X, SEAT_Y - breathe * 0.6, SIT_SCALE * self.jay[0].body_h / jp.body_h, flip=True)

        if self.angry_on:
            k = 1.0 + 0.14 * math.sin(self.clock * 16)
            self.angry.draw_center(JAY_X + ANGRY_OFFSET[0] + random.uniform(-1, 1), SEAT_Y + ANGRY_OFFSET[1], ANGRY_SCALE * k)

        self.props.draw_table()
        self.props.draw_props(self)
        self.props.draw_slash(self.slash_t)
        self.qte.draw_hands()
        self.fx.draw()

        # Screen Space
        self._screen_camera()
        if self.qte.phase in ("zoomin", "window"):
            a = int((22 + 14 * math.sin(self.clock * 14)) * (self.qte.zoom_k if self.qte.phase == "zoomin" else 1.0))
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (190, 20, 20, a))

        if self.step["kind"] == "say":
            self.bar.draw()
        elif self.step["kind"] == "qte":
            self.qte.draw_ui(self.clock)

        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (0, 0, 0, int(self.fade)))
