"""S1 lobby: the claw machine mini-game (close-up panel on screen, UI coordinates).

The claw swings left and right on its rail. Click / SPACE drops it. If it comes down close enough to a prize
(S1_CLAW_GAME grab_r) it grabs it, carries it to the chute on the left and drops it in: WIN (+Hype, confetti,
jingle). Otherwise it grabs air. 3 tries. ESC leaves early. In demo mode a bot drops it on the 2nd pass over
the middle prize, so recordings always show a win.
Art: prop_claw (claw head), prop_plush_fries + toy_car (prizes); all optional (code shapes as fallback).
"""
import math
import arcade
from .. import config as C
from ..core.assets import get_assets
from ..core.draw import outlined_rounded_rect
from .kitchen_stations import tex

G = C.S1_CLAW_GAME
PRIZES = ("prop_plush_fries", "toy_car", "prop_plush_fries")


class ClawGame:
    def __init__(self, scene, on_close, bot=False):
        self.scene, self.on_close, self.bot = scene, on_close, bot
        self.cx, self.cy, self.w, self.h = G["panel"]
        self.tries = G["tries"]
        self.state = "aim"
        self.t = 0.0                       # time in the current state
        self.phase = 0.0                   # swing phase (only advances while aiming)
        self.x = self.cx                   # claw x (screen)
        self.y = G["rail_y"] - 90          # claw y (bottom of the cable)
        self.open = 1.0                    # 1 = prongs open, 0 = closed
        self.held = None                   # index of the prize in the claw
        self.won = False
        self.result = None                 # "win" / "miss" (shown for a moment)
        self.prizes = [dict(id=PRIZES[i % len(PRIZES)], x=self.cx + dx, y=G["floor_y"] + 40, gone=False)
                       for i, dx in enumerate(G["prizes"])]
        self.pop = 0.0                     # panel pop-in
        self.bot_passes = 0
        self._last_side = 0
        scene.audio.sfx("pop", 0.7)

    # ---------------------------------------------------------------- input
    def drop(self):
        if self.state == "aim":
            self.state, self.t = "drop", 0.0
            self.scene.audio.sfx("toy_whirr", 0.6)

    def close(self):
        if self.state != "closed":
            self.state = "closed"
            self.on_close(self.won)

    # ---------------------------------------------------------------- per frame
    def update(self, dt):
        self.pop = min(1.0, self.pop + dt * 4)
        self.t += dt
        top = G["rail_y"] - 90
        bottom = G["floor_y"] + 95
        if self.state == "aim":
            self.phase += dt * G["sweep_hz"] * math.tau
            self.x = self.cx + math.sin(self.phase) * G["sweep"]
            self.y = top
            self.open = 1.0
            if self.bot:
                self._bot_aim()
        elif self.state == "drop":                          # down the cable
            k = min(1.0, self.t / G["drop_s"])
            self.y = top + (bottom - top) * (1 - (1 - k) ** 2)
            if k >= 1.0:
                self.state, self.t = "grab", 0.0
                self.scene.audio.sfx("thunk_grab", 0.8)
                hit = [i for i, p in enumerate(self.prizes) if not p["gone"] and abs(p["x"] - self.x) <= G["grab_r"]]
                self.held = min(hit, key=lambda i: abs(self.prizes[i]["x"] - self.x)) if hit else None
        elif self.state == "grab":                          # prongs close
            self.open = max(0.0, 1.0 - self.t / 0.35)
            if self.t > 0.45:
                self.state, self.t = "up", 0.0
                self.scene.audio.sfx("toy_whirr", 0.5)
        elif self.state == "up":
            k = min(1.0, self.t / (G["drop_s"] * 0.9))
            self.y = bottom + (top - bottom) * k
            if self.held is not None:                       # the prize rides along (wobbling)
                p = self.prizes[self.held]
                p["x"], p["y"] = self.x + math.sin(self.t * 12) * 4, self.y - 75
            if k >= 1.0:
                self.state, self.t = ("carry" if self.held is not None else "result"), 0.0
                if self.held is None:
                    self._finish_try(False)
        elif self.state == "carry":                         # to the chute
            tx = self.cx + G["chute_x"]
            self.x += (tx - self.x) * min(1.0, dt * 4)
            p = self.prizes[self.held]
            p["x"], p["y"] = self.x, self.y - 75
            if abs(self.x - tx) < 4:
                self.state, self.t = "release", 0.0
        elif self.state == "release":
            self.open = min(1.0, self.t / 0.25)
            p = self.prizes[self.held]
            p["y"] -= 900 * dt * min(1.0, self.t * 3)
            if p["y"] < G["floor_y"] - 60:
                p["gone"] = True
                self.held = None
                self._finish_try(True)
                self.state, self.t = "result", 0.0
        elif self.state == "result":
            if self.t > 1.6:
                if self.won or self.tries <= 0:
                    self.close()
                else:
                    self.state, self.t, self.result = "aim", 0.0, None

    def _finish_try(self, won):
        self.tries -= 1
        sc = self.scene
        if won:
            self.won, self.result = True, "win"
            sc.audio.sfx("jingle_win", 0.8)
            wx, wy = sc.screen_to_world(self.cx + G["chute_x"], G["floor_y"])
            sc.particles.burst("confetti", wx, wy, 60)
        else:
            self.result = "miss"
            sc.audio.sfx("fail_soft", 0.6)

    def _bot_aim(self):
        """Demo: let the claw pass the middle prize once, drop it on the next pass."""
        target = self.prizes[1]["x"]
        side = 1 if self.x > target else -1
        if side != self._last_side and self._last_side != 0:
            self.bot_passes += 1
        self._last_side = side
        if self.bot_passes >= 2 and abs(self.x - target) < 12:
            self.drop()

    # ---------------------------------------------------------------- drawing (UI camera)
    def draw(self):
        if self.state == "closed":
            return
        s = 0.85 + 0.15 * (1 - (1 - self.pop) ** 3)
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (10, 8, 14, int(150 * self.pop)))
        cx, cy, w, h = self.cx, self.cy, self.w * s, self.h * s
        k = C.BLACK
        outlined_rounded_rect(cx, cy, w + 60, h + 60, 30, (214, 48, 48), k, 8)              # cabinet
        arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2, w, h, (200, 236, 252))     # glass
        # prize pile
        fy = G["floor_y"]
        arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2, w, fy - (cy - h / 2), (250, 200, 90))
        for i in range(14):
            bx = cx - w / 2 + 40 + i * (w - 80) / 13
            arcade.draw_circle_filled(bx, fy - 6 + (i % 3) * 8, 26, ((240, 120, 160), (120, 200, 255), (140, 220, 120))[i % 3])
            arcade.draw_circle_outline(bx, fy - 6 + (i % 3) * 8, 26, k, 3)
        chx = cx + G["chute_x"]                                                              # chute
        outlined_rounded_rect(chx, fy - 30, 140, 70, 10, (40, 30, 30), k, 5)
        for i, p in enumerate(self.prizes):
            if p["gone"]:
                continue
            self._draw_prize(p, 0.42)
        # rail + cable + claw
        arcade.draw_lbwh_rectangle_filled(cx - w / 2, G["rail_y"] - 10, w, 20, (110, 110, 120))
        arcade.draw_line(self.x, G["rail_y"], self.x, self.y + 30, (70, 70, 70), 5)
        outlined_rounded_rect(self.x, G["rail_y"], 70, 34, 8, (150, 150, 160), k, 4)        # trolley
        if get_assets().has("prop_claw"):
            t = tex("prop_claw")
            sc = 0.5
            arcade.draw_texture_rect(t, arcade.XYWH(self.x, self.y - 10, t.width * sc * (0.7 + 0.3 * self.open), t.height * sc))
        else:
            spread = 30 * self.open + 8
            for dx in (-spread, 0, spread):
                arcade.draw_line(self.x, self.y + 20, self.x + dx, self.y - 50, (160, 160, 170), 8)
        # glass shine + header
        arcade.draw_polygon_filled([(cx - w / 2 + 40, cy + h / 2), (cx - w / 2 + 120, cy + h / 2),
                                    (cx - w / 2 + 20, cy - h / 2 + 200), (cx - w / 2, cy - h / 2 + 200)], (255, 255, 255, 50))
        txt = self.scene.text
        txt.draw("claw_title", self.scene.text_of("s1.lobby.claw_title"), cx, cy + h / 2 + 4, 34, (255, 245, 210),
                 anchor_x="center", font_name=C.FONT_BOLD)
        tries = self.scene.text_of("s1.lobby.claw_tries").format(n=max(0, self.tries))
        txt.draw("claw_tries", tries, cx + w / 2 - 10, cy - h / 2 - 22, 22, (255, 245, 210),
                 anchor_x="right", font_name=C.FONT_BOLD)
        txt.draw("claw_help", self.scene.text_of("s1.lobby.claw_help"), cx - w / 2 + 10, cy - h / 2 - 22, 20, (255, 235, 200),
                 font_name=C.FONT)
        if self.result:
            word = self.scene.text_of("s1.lobby.claw_win_word" if self.result == "win" else "s1.lobby.claw_miss_word")
            pop = min(1.0, self.t * 5)
            size = max(12, int(70 * (0.6 + 0.4 * pop) / 4) * 4)
            col = C.GOLD if self.result == "win" else (255, 120, 110)
            txt.draw(f"claw_res{size}{self.result}", word, cx + 4, cy + 36, size, (20, 16, 24), anchor_x="center", font_name=C.FONT_BOLD)
            txt.draw(f"claw_resf{size}{self.result}", word, cx, cy + 40, size, col, anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_prize(self, p, scale):
        if get_assets().has(p["id"]):
            t = tex(p["id"])
            arcade.draw_texture_rect(t, arcade.XYWH(p["x"], p["y"], t.width * scale, t.height * scale))
        else:
            arcade.draw_circle_filled(p["x"], p["y"], 45, (255, 200, 80))
            arcade.draw_circle_outline(p["x"], p["y"], 45, C.BLACK, 4)
