"""Shared set for S1 Seat Hunt and S2 Recruitment: the McDonald's front counter (bg_counter_back).

CounterScene is the base class of both story scenes. It owns everything that keeps the counter ALIVE
(Quality Bar 1, "no still scenes"), so S1/S2 only have to write their story beats:
  - background art drawn slightly larger than the screen (camera drift never shows an edge)
  - a crowd of soft silhouettes walking past in the background (parallax depth)
  - the menu board flickers now and then, kiosk / TV screens glow and pulse
  - steam from the kitchen window, dust motes floating in the light
  - the cast (Actor from S3: breathing, talking, walking bob), Joshua the secret inspector sipping coffee
  - floating comic words ("GRRRUMBLE!", "BONK!") that pop up and drift away
  - ambience (crowd + machine hum, docs/08 levels) and one song per story phase (audio.play_track)
"""
import math
import random
import arcade
from .. import config as C
from ..core.scene import Scene
from ..core.tween import Spring, clamp
from ..core.assets import get_assets
from .kitchen_stations import tex
from .kitchen import Actor, script


class CastActor(Actor):
    """The S3 Actor plus two things the counter scenes need:
      - a missing pose (e.g. joshua_talk) falls back to the idle pose instead of the MISSING box
      - `mirror` draws a left-right flipped copy (Jayvee walking left). NEVER used for Sean:
        his polo is asymmetric (blue left / white / red right).
    The drawing maths is the same as Actor.draw (breathing, talk pulse, walking bob, lean)."""
    mirror = False

    def _texture(self, pose):
        asset_id = f"{self.name}_{pose}" if get_assets().has(f"{self.name}_{pose}") else f"{self.name}_idle"
        if not self.mirror or self.name == "sean":
            return tex(asset_id)
        if asset_id not in _MIRRORED:
            _MIRRORED[asset_id] = tex(asset_id).flip_left_right()
        return _MIRRORED[asset_id]

    def draw(self):
        if not self.visible:
            return
        pose = self.pose
        if self.talking and pose == "idle" and math.sin(self.t * 8.5) > 0.1:
            pose = "talk"
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        pulse = self.talk_amt * math.sin(self.t * 8.5) * 0.035
        sq = self.squash.value * 0.06 + pulse
        t = self._texture(pose)
        k = self.scale * C.S12_POSE_SCALE.get(f"{self.name}_{pose}", 1.0)   # some poses are drawn bigger by ChatGPT
        w, h = t.width * k * (1 - sq) / breathe, t.height * k * (1 + sq) * breathe
        bob = abs(math.sin(self.phase)) * 22 * self.walk + self.talk_amt * math.sin(self.t * 8.5 * 0.5) * 5
        ang = math.sin(self.t * 1.3) * 0.7 + self.lean * self.walk + self.talk_amt * math.sin(self.t * 3.1) * 2.0
        cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
        arcade.draw_texture_rect(t, arcade.XYWH(self.x, cy, w, h), alpha=self.alpha, angle=ang)


_MIRRORED: dict = {}


class CounterScene(Scene):
    bg_color = (40, 30, 26)
    music_intensity = 0.15

    # ================================================================ shared setup
    def setup_counter(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.floaters: list[dict] = []
        sc, fy = C.S12_CAST_SCALE, C.S12_FEET_Y
        self.sean = CastActor("sean", C.S12_SEAN_X, fy, sc)
        jx, jy, js = C.S12_JOSHUA
        self.joshua = CastActor("joshua", jx, jy, js)
        self.joshua_sip = Spring(0.0, 0.0, 200, 9)
        self.crowd = [self._new_walker(random.uniform(*C.S12_CROWD["x_range"])) for _ in range(C.S12_CROWD["count"])]

        sx, sy = C.S12_STEAM
        self.particles.emitter("steam", sx, sy, 6, spread=(70, 6))
        self.particles.emitter("mote", C.CX, C.CY + 120, 5, spread=(900, 400))
        for name, vol in C.S12_AMB:                 # docs/03: crowd + machine beds in S1 and S2
            self.audio.loop(name, "amb", vol)
        self.rig.push_in(C.S12_PUSH_IN[0], C.S12_PUSH_IN[1], focus=(C.CX, C.CY - 80), ease="linear")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT

    def music(self, name):
        self.audio.play_track(name, C.S12_MUSIC_VOL)

    def say_key(self, key, on_done=None):
        """Play a dialogue.json key with every speaker's bubble anchored above their head."""
        self.dialogue.play_key(key, self.anchors(), on_done=on_done)

    def say_lines(self, lines, on_done=None):
        self.dialogue.play(lines, self.anchors(), on_done=on_done)

    def anchors(self):
        out = {}
        for name, actor in self.speaking_rigs.items():
            hx, hy = actor.head
            out[name] = (hx, min(hy, C.H - 330))       # keep tall bubbles on screen
        return out

    def floater(self, text, x, y, color=C.GOLD, size=54):
        self.floaters.append(dict(text=text, x=x, y=y, t=0.0, color=color, size=size))

    # ================================================================ shared update
    def update_counter(self, dt):
        self.state_t += dt
        self.joshua_sip.update(dt)
        if int(self.time / 4.0) != int((self.time - dt) / 4.0):     # every 4 s Joshua takes a sip
            self.joshua_sip.kick(5)
        for w in self.crowd:
            w["x"] += w["v"] * dt
            w["phase"] += abs(w["v"]) * dt * 0.05
            lo, hi = C.S12_CROWD["x_range"]
            if w["x"] < lo - 200 or w["x"] > hi + 200:
                w.update(self._new_walker(hi + 150 if w["v"] < 0 else lo - 150))
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.4]

    def _new_walker(self, x):
        cr = C.S12_CROWD
        v = random.uniform(*cr["speed"]) * random.choice((-1, 1))
        return dict(x=x, y=random.uniform(*cr["y"]), v=v, s=random.uniform(*cr["scale"]),
                    phase=random.random() * 6, shade=random.randint(30, 70))

    # ================================================================ shared drawing (world space)
    def draw_set(self):
        """Background + everything that lives in it (drawn before the cast)."""
        arcade.draw_texture_rect(tex(C.S12_BG), arcade.XYWH(C.CX, C.CY, C.W * 1.05, C.H * 1.05))
        self._draw_screens()
        if C.S12_CROWD_ON:
            self._draw_crowd()

    def _draw_screens(self):
        t = self.time
        # menu board: a rare double flicker, like a real light box
        cx, cy, w, h = C.S12_MENU_RECT
        flick = math.sin(t * 13.0) * math.sin(t * 7.1 + 1.0)
        if flick > 0.93:
            arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2, w, h, (255, 255, 255, 60))
        # kiosk / TV screens: slow glow pulse, each on its own beat
        for i, (sx, sy, sw, sh) in enumerate(C.S12_KIOSK_SCREENS):
            a = int(18 + 16 * (0.5 + 0.5 * math.sin(t * 1.7 + i * 1.9)))
            arcade.draw_ellipse_filled(sx, sy, sw * 1.6, sh * 1.3, (170, 225, 255, a))

    def _draw_crowd(self):
        """Background customers as soft silhouettes (no art needed, reads as depth)."""
        a = C.S12_CROWD["alpha"]
        for w in sorted(self.crowd, key=lambda k: -k["y"]):
            s = w["s"]
            bob = abs(math.sin(w["phase"])) * 6 * s
            col = (w["shade"], w["shade"] - 10, w["shade"] + 5, a)
            x, y = w["x"], w["y"] + bob
            arcade.draw_ellipse_filled(x, y + 95 * s, 70 * s, 150 * s, col)          # body
            arcade.draw_circle_filled(x, y + 200 * s, 30 * s, col)                    # head
            swing = math.sin(w["phase"]) * 14 * s
            arcade.draw_line(x - 12 * s, y + 25 * s, x - 12 * s + swing, y - 30 * s, col, 14 * s)   # legs
            arcade.draw_line(x + 12 * s, y + 25 * s, x + 12 * s - swing, y - 30 * s, col, 14 * s)

    def draw_joshua(self):
        """Joshua sips his coffee: a little lift + squash every few seconds (he is ALWAYS watching)."""
        j = self.joshua
        base = j.feet_y
        j.feet_y = base + max(0.0, self.joshua_sip.value) * 3
        j.draw()
        j.feet_y = base

    def draw_floaters(self):
        for f in self.floaters:
            k = f["t"] / 1.4
            pop = min(1.0, f["t"] * 8) * (1 + 0.25 * math.sin(min(1.0, f["t"] * 6) * math.pi))
            a = int(255 * clamp(1.6 - k * 1.6))
            # font size must stay > 0 (Windows DirectWrite rejects size 0) and is snapped to 4 px steps,
            # so the pop-in does not build a brand-new font for every frame
            size = max(12, int(f["size"] * pop / 4) * 4)
            y = f["y"] + 120 * k
            self._floater_text(f"fl{id(f)}s", f["text"], f["x"] + 4, y - 4, size, (20, 16, 24, a))   # shadow
            self._floater_text(f"fl{id(f)}", f["text"], f["x"], y, size, (*f["color"][:3], a))

    def _floater_text(self, key, text, x, y, size, rgba):
        """Pop-in size comes from the cache key; the fade-out alpha is set here every frame
        (TextCache only updates the colour when the RGB changes)."""
        # one cached Text per 4 px size step: changing font_size on a live Text crashes pyglet
        t = self.text.get(f"{key}@{size}", text, size, rgba, anchor_x="center", bold=True, font_name=C.FONT)
        if tuple(t.color) != tuple(rgba):
            t.color = rgba
        t.x, t.y = x, y
        t.draw()

    # ================================================================ helpers
    @property
    def iris_focus(self):
        """Where an iris transition closes / opens in this scene: on Sean's face (docs/03, S2 exit)."""
        hx, hy = self.sean.head
        return clamp(hx, 0, C.W), clamp(hy - C.W2_IRIS_HEAD_DROP, 0, C.H)

    def world_mouse(self, x, y):
        """Window pixels -> world coordinates (the camera zooms and drifts)."""
        p = self.camera.unproject((x, y))
        return p[0], p[1]

    @staticmethod
    def text_of(key):
        return script()[key]
