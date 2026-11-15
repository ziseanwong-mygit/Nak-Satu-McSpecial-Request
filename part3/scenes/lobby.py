"""S1 explore, area 2: the lobby next to the counter ("S1 explore area plan", 14 Nov).

The Lobby is owned by SeatHuntScene and lives in WORLD space right of the counter (x0 = S1_LOBBY_X0), so the camera
can slide from one area to the other with both backgrounds on screen (no black edge). Config positions are
lobby-local; `self.w(x)` turns them into world x.

Things to find (dialogue.json s1.lobby.<id>):
  sauce     ketchup pump squirts way too far -> a puddle stays on the floor
  napkins   take one napkin -> ~30 burst out and flutter down
  window    Sean's line depends on the seat Jayvee went for (S.choices["seat"])
  board     Employee of the Month: Xue Xian's photo (sets up S2)
  claw      claw machine mini-game (scenes/claw.py)
  joshua2   the secret inspector is here too, behind a plant; he hides, then peeks out again
  robot     the cleaning robot (S5's obstacle) patrols the floor
Ambient: a kid runs past on the near floor now and then (only while Sean is in the lobby).
"""
import math
import random
import arcade
from .. import config as C
from ..core.assets import get_assets
from ..core.draw import outlined_rounded_rect
from .kitchen_stations import tex, draw_tex
from .counter import CastActor

L = C.S1_LOBBY_HOTSPOTS


class Lobby:
    def __init__(self, scene):
        self.scene = scene
        self.x0 = C.S1_LOBBY_X0
        jx, jy, js = C.S1_LOBBY_JOSHUA
        self.joshua = CastActor("joshua", self.w(jx), jy, js)
        self.joshua.pose = "sip" if get_assets().has("joshua_sip") else "idle"
        self.joshua_home = self.joshua.x
        self.puddle_a = 0.0                      # 0..255, appears after the sauce gag
        self.napkins: list[dict] = []
        rx = C.S1_ROBOT
        self.robot = dict(x=self.w(rx["x"][0]), dir=1, spin=0.0, bump=0.0)
        self.kid = None
        self.kid_in = random.uniform(*C.S1_KID.get("first", (2.0, 4.0)))
        self.board_wobble = 0.0
        self.claw_glow = 0.0

    def w(self, local_x):
        return self.x0 + local_x

    # ================================================================ hotspots (world rects + where Sean stands)
    def hotspots(self):
        out = {}
        for hid, (cx, cy, w, h, sx) in L.items():
            if hid == "robot":
                r = self.robot
                out[hid] = ((r["x"], C.S1_ROBOT["y"] + 60, w, h), r["x"] - 230)
            else:
                out[hid] = ((self.w(cx), cy, w, h), self.w(sx))
        return out

    # ================================================================ gags (called when Sean has arrived)
    def act(self, hid):
        sc = self.scene
        if hid == "sauce":
            nx, ny = C.S1_SAUCE_NOZZLE
            sc.particles.burst("ketchup", self.w(nx), ny, 26)
            sc.audio.sfx("sauce_squirt", 0.9)
            sc.tweens.after(0.35, lambda: sc.audio.sfx("splash", 0.5))
            sc.tweens.to(self, "puddle_a", 255.0, 0.5, "out_cubic", delay=0.3)
            sc.floater(sc.text_of("s1.lobby.sauce_word"), self.w(nx + 120), ny + 40, (230, 50, 40), 50)
            sc.sean.squash.kick(4)
            sc.say_key("s1.lobby.sauce")
        elif hid == "napkins":
            fx, fy = C.S1_NAPKIN_FROM
            for _ in range(C.S1_NAPKIN_N):
                self.napkins.append(dict(x=self.w(fx), y=fy, vx=random.uniform(-260, 330), vy=random.uniform(150, 520),
                                         a=random.uniform(0, 360), va=random.uniform(-300, 300), t=0.0,
                                         floor=random.uniform(60, 220), s=random.uniform(0.8, 1.3)))
            sc.audio.sfx("whoosh_flick", 0.8)
            sc.floater(sc.text_of("s1.lobby.napkins_word"), self.w(fx + 60), fy + 90, C.WHITE, 46)
            sc.say_key("s1.lobby.napkins")
        elif hid == "window":
            from ..state import S
            seat = S.choices.get("seat", "anywhere")
            sc.say_key(f"s1.lobby.window.{seat}" if f"s1.lobby.window.{seat}" in _keys() else "s1.lobby.window.anywhere")
        elif hid == "board":
            self.board_wobble = 1.0
            sc.audio.sfx("pop", 0.6)
            sc.say_key("s1.lobby.board")
        elif hid == "joshua2":
            from ..state import S
            S.joshua_noticed = True
            j = self.joshua
            j.squash.kick(6)
            sc.audio.sfx("whoosh", 0.5)
            sc.tweens.to(j, "x", self.joshua_home + C.S1_JOSHUA_HIDE_DX, 0.25, "out_cubic")   # ducks behind the plant

            def peek():                          # after Sean's line: he slides back out, sips, then answers
                sc.tweens.to(j, "x", self.joshua_home, 0.45, "in_out_quad")
                sc.sip_then_say(j, "s1.lobby.joshua2_reply", lead=0.5)
            sc.say_key("s1.lobby.joshua2", on_done=peek)
        elif hid == "robot":
            self.robot["spin"] = 1.0
            self.robot["bump"] = 1.0
            sc.audio.sfx("bot_beep", 0.8)
            sc.say_key("s1.lobby.robot")

    # ================================================================ per frame
    def update(self, dt):
        self.joshua.update(dt)
        self.board_wobble = max(0.0, self.board_wobble - dt * 1.4)
        self.claw_glow += dt
        # robot patrol
        r, rc = self.robot, C.S1_ROBOT
        lo, hi = self.w(rc["x"][0]), self.w(rc["x"][1])
        if r["spin"] <= 0:
            r["x"] += r["dir"] * rc["speed"] * dt
            if r["x"] > hi or r["x"] < lo:
                r["dir"] *= -1
                r["x"] = min(hi, max(lo, r["x"]))
        r["spin"] = max(0.0, r["spin"] - dt * 0.8)
        r["bump"] = max(0.0, r["bump"] - dt * 2.5)
        # napkins: fly out, flutter down, lie on the floor a while, fade
        for n in self.napkins:
            n["t"] += dt
            if n["y"] > n["floor"]:
                n["vy"] -= 900 * dt
                n["vx"] *= (1 - 1.6 * dt)
                n["vy"] = max(n["vy"], -160 + 40 * math.sin(n["t"] * 9))   # air drag: they flutter, not drop
                n["x"] += (n["vx"] + math.sin(n["t"] * 7 + n["a"]) * 60) * dt
                n["y"] += n["vy"] * dt
                n["a"] += n["va"] * dt
        self.napkins = [n for n in self.napkins if n["t"] < 9.0]
        # a kid runs past now and then: in from off-screen right, out off-screen left, on the near floor
        sc = self.scene
        in_lobby = getattr(sc, "area", "lobby") == "lobby" and not getattr(sc, "sliding", False)
        if self.kid is None:
            if in_lobby:
                self.kid_in -= dt
            if self.kid_in <= 0 and in_lobby and get_assets().has("kid_running"):
                half = tex("kid_running").width * C.S1_KID["scale"] / 2
                self.kid = dict(x=self.w(C.W) + half + 20, t=0.0, half=half)
                sc.audio.sfx("whoosh", 0.45)
        else:
            self.kid["x"] -= C.S1_KID["speed"] * dt
            self.kid["t"] += dt
            if self.kid["x"] < self.w(0) - self.kid["half"] - 20:
                self.kid = None
                self.kid_in = random.uniform(*C.S1_KID["every"])

    # ================================================================ drawing (world space)
    def draw_back(self):
        """Background + everything that stands in the room (drawn before Sean)."""
        if get_assets().has(C.S1_LOBBY_BG):
            arcade.draw_texture_rect(tex(C.S1_LOBBY_BG), arcade.XYWH(self.w(960), C.CY, C.W * 1.05, C.H * 1.05))
        else:                                    # art missing: plain wall + floor so the scene still runs
            arcade.draw_lbwh_rectangle_filled(self.w(-48), 0, C.W * 1.05, C.H, (226, 150, 70))
            arcade.draw_lbwh_rectangle_filled(self.w(-48), 0, C.W * 1.05, 310, (232, 214, 190))
        self._draw_eotm()
        if self.puddle_a > 1 and get_assets().has("puddle"):
            px, py, ps = C.S1_PUDDLE
            draw_tex("puddle", self.w(px), py, ps, a=self.puddle_a, color=(235, 70, 55))
        self._draw_robot()
        self._draw_claw_machine()
        self.joshua.draw()
        px, py, ps = C.S1_PLANT
        if get_assets().has("prop_potted_plant"):
            t = tex("prop_potted_plant")
            sway = math.sin(self.claw_glow * 1.3) * 0.8
            arcade.draw_texture_rect(t, arcade.XYWH(self.w(px), py + t.height * ps / 2, t.width * ps, t.height * ps), angle=sway)
        self._draw_kid()                         # nearest thing in the room: after every prop, before Sean

    def _draw_kid(self):
        """Running kid: one drawing, so the run is sold by a hop per stride, a squash on landing and a little lean."""
        if not self.kid:
            return
        k, kc = self.kid, C.S1_KID
        ph = k["t"] * 11.0                       # strides per second * pi
        hop = abs(math.sin(ph)) * kc["hop"]
        land = 1.0 - abs(math.sin(ph))           # 1 at the moment a foot lands
        sy, sx = 1.0 - 0.06 * land, 1.0 + 0.04 * land
        h = tex("kid_running").height * kc["scale"]
        arcade.draw_ellipse_filled(k["x"], kc["y"] + 4, 150 * kc["scale"] * (1 - hop / 80), 26 * kc["scale"], (40, 24, 14, 70))
        draw_tex("kid_running", k["x"], kc["y"] + hop + h * sy / 2, kc["scale"], angle=math.sin(ph * 2) * 3, sx=sx, sy=sy)

    def draw_front(self):
        """Napkins flutter in front of everything (they fly at the camera)."""
        for n in self.napkins:
            a = int(255 * max(0.0, min(1.0, (9.0 - n["t"]) / 1.5)))
            w, h = 34 * n["s"], 26 * n["s"]
            arcade.draw_rect_filled(arcade.XYWH(n["x"], n["y"], w, h), (250, 250, 245, a), n["a"])
            arcade.draw_rect_outline(arcade.XYWH(n["x"], n["y"], w, h), (150, 150, 150, a), 2, n["a"])

    def _draw_eotm(self):
        """Employee of the Month: Xue Xian's photo in the empty frame (+ a gold star and '14 months!')."""
        cx, cy, w, h = C.S1_EOTM
        x = self.w(cx)
        wob = math.sin(self.board_wobble * 20) * 6 * self.board_wobble
        arcade.draw_rect_filled(arcade.XYWH(x, cy, w, h), (255, 236, 200), wob)
        if get_assets().has("xuexian_eotm"):              # the real photo (cut-out, 168:186 like the frame): fills it, shoulders on the bottom edge
            t = tex("xuexian_eotm")
            k = w / t.width
            th = t.height * k
            arcade.draw_texture_rect(t, arcade.XYWH(x, cy - h / 2 + th / 2, w, th), angle=wob)
        elif get_assets().has("xuexian_idle"):
            t = tex("xuexian_idle")
            k = (h * 0.92) / t.height                     # the whole figure, small enough to fit the frame
            arcade.draw_texture_rect(t, arcade.XYWH(x, cy - h * 0.02, t.width * k, t.height * k), angle=wob)
        star_y = cy + h / 2 - 6
        arcade.draw_polygon_filled(_star(x + w / 2 - 6, star_y, 22, 10), C.GOLD)
        arcade.draw_polygon_outline(_star(x + w / 2 - 6, star_y, 22, 10), C.BLACK, 3)
        self.scene.text.draw("eotm", self.scene.text_of("s1.lobby.eotm_label"), x, cy - h / 2 - 30, 15, (60, 40, 20),
                             anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_robot(self):
        if not get_assets().has("cleaning_bot"):
            return
        r, rc = self.robot, C.S1_ROBOT
        t = tex("cleaning_bot")
        s = rc["scale"]
        flip = r["dir"] < 0
        ang = math.sin(r["spin"] * 30) * 25 * r["spin"]
        hop = abs(math.sin(r["bump"] * 9)) * 18 * r["bump"]
        w = t.width * s * (-1 if flip else 1)
        tt = t.flip_left_right() if flip else t
        arcade.draw_texture_rect(tt, arcade.XYWH(r["x"], rc["y"] + t.height * s / 2 + hop, abs(w), t.height * s), angle=ang)

    def _draw_claw_machine(self):
        """The claw machine is drawn in code: red + yellow cabinet, glass box, prize pile, marquee, red button."""
        cx, base, w, h = C.S1_CLAW_CAB
        x = self.w(cx)
        k = C.BLACK
        # cabinet
        outlined_rounded_rect(x, base + h * 0.2, w, h * 0.4, 14, (214, 48, 48), k, 5)        # lower body
        outlined_rounded_rect(x, base + h * 0.66, w, h * 0.52, 10, (250, 196, 50), k, 5)     # glass frame
        outlined_rounded_rect(x, base + h * 0.96, w * 1.04, h * 0.12, 12, (214, 48, 48), k, 5)  # marquee
        glow = 0.5 + 0.5 * math.sin(self.claw_glow * 5)
        for i in range(6):                                                                   # marquee bulbs
            bx = x - w * 0.4 + i * w * 0.16
            on = (i + int(self.claw_glow * 4)) % 2 == 0
            arcade.draw_circle_filled(bx, base + h * 0.96, 7, (255, 240, 150) if on else (150, 90, 60))
        # glass box: prizes at the bottom, claw hanging at the top
        gx0, gy0, gw, gh = x - w * 0.42, base + h * 0.43, w * 0.84, h * 0.46
        arcade.draw_lbwh_rectangle_filled(gx0, gy0, gw, gh, (190, 230, 250, 255))
        for i, (px, py, col) in enumerate(((-0.3, 0.12, (240, 120, 160)), (0.0, 0.1, (120, 200, 255)), (0.3, 0.13, (140, 220, 120)),
                                           (-0.15, 0.2, (255, 200, 80)), (0.17, 0.21, (230, 90, 90)))):
            arcade.draw_circle_filled(x + px * gw, gy0 + py * gh, 18, col)
            arcade.draw_circle_outline(x + px * gw, gy0 + py * gh, 18, k, 3)
        if get_assets().has("prop_plush_fries"):
            draw_tex("prop_plush_fries", x - gw * 0.05, gy0 + gh * 0.3, 0.17)
        swing = math.sin(self.claw_glow * 1.6) * gw * 0.25
        top = gy0 + gh - 8
        arcade.draw_line(x + swing, top, x + swing, top - 50, (90, 90, 90), 3)
        if get_assets().has("prop_claw"):
            draw_tex("prop_claw", x + swing, top - 70, 0.17)
        arcade.draw_lbwh_rectangle_filled(gx0, gy0 + gh * 0.55, gw, gh * 0.12, (255, 255, 255, int(40 + 30 * glow)))  # shine
        arcade.draw_lbwh_rectangle_outline(gx0, gy0, gw, gh, k, 4)
        # control panel: joystick + big red button + prize flap
        arcade.draw_line(x - w * 0.22, base + h * 0.36, x - w * 0.22, base + h * 0.42, k, 6)
        arcade.draw_circle_filled(x - w * 0.22, base + h * 0.43, 10, (30, 30, 30))
        arcade.draw_circle_filled(x + w * 0.18, base + h * 0.38, 15, (255, 60, 60))
        arcade.draw_circle_outline(x + w * 0.18, base + h * 0.38, 15, k, 3)
        outlined_rounded_rect(x - w * 0.22, base + h * 0.14, w * 0.3, h * 0.13, 6, (60, 30, 30), k, 4)
        self.scene.text.draw("claw_sign", self.scene.text_of("s1.lobby.claw_sign"), x, base + h * 0.96 - 12, 22,
                             (255, 250, 230), anchor_x="center", font_name=C.FONT_BOLD)


def _star(cx, cy, r_out, r_in, n=5):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi / 2 + i * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def _keys():
    from .kitchen import script
    return script()
