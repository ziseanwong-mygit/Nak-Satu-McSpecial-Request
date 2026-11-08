"""PlaceholderScene: coloured background + labelled boxes that still EXERCISE the engine.

Every placeholder is alive (Quality Bar 1): camera drift, parallax shapes, steam, walking rig,
breathing/blinking characters, dialogue with blips, HUD, and one signature engine effect per
scene so the whole toolbox is proven from day one. Real scenes replace these one by one.
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.rig import Rig
from ..core.scene import Scene
from ..core.draw import outlined_rounded_rect

DEMO_FX = {  # what each placeholder shows off
    1: "dialogue + blips, camera pan, steam",
    2: "choice menu, ID card slam, iris out",
    3: "camera shake, sparks, smoke, music tense",
    4: "push-in, squash/stretch, tray-slide out",
    5: "slow-mo + hit-stop + FAIL -> retry",
    6: "confetti, stars, hype, hand-off",
}
OTHERS = ("Jayvee", "Xue Xian", "Boss", "Joshua")


class PlaceholderScene(Scene):
    def __init__(self, flow, n):
        self.index = n
        self.bg_color = C.SCENE_BG[n]
        self.music_intensity = {1: 0.1, 2: 0.25, 3: 0.8, 4: 0.3, 5: 0.9, 6: 0.5}[n]
        super().__init__(flow)

    # ------------------------------------------------------------ setup
    def setup(self):
        n = self.index
        self.timer = 0.0
        self.done = False
        self._slipped = False
        self._confetti = False
        self.sean = Rig("sean", 560, 250, 520, ("idle", "talk"), color=(90, 150, 230))
        self.other = Rig("jayvee", 1360, 250, 520, ("idle", "talk"), flip=True, color=(240, 170, 90))
        self.joshua = Rig("joshua", 1700, 560, 220, ("idle",), color=(160, 160, 175))   # secret inspector, in EVERY scene
        self.speaking_rigs = {"Sean": self.sean, **{k: self.other for k in OTHERS}}

        self.particles.emitter("steam", 380, 520, 14, spread=(60, 5))
        self.particles.emitter("dust", 1500, 260, 5, spread=(300, 10))
        if n == 3:
            self.particles.emitter("smoke", 960, 420, 10, spread=(40, 5))
            self.particles.emitter("bubble", 1240, 330, 9, spread=(40, 5))
        self.audio.loop("amb_placeholder", "amb", 0.6)       # scene-scoped: stops on exit

        if self.flow.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self.dialogue.play_key(f"demo.s{n}", anchors=self._anchors())

        if n == 1:
            self.rig.pan_to(C.CX + 90, C.CY, 0.9)
        if n == 2:
            self.tweens.after(0.1, self._ask)
            self.tweens.after(0.6, self.hud.slam_id_card)
        if n == 4:
            self.rig.push_in(1.18, 0.7, focus=(self.sean.x, 560))
            self.tweens.after(0.35, self._land)

    def _land(self):
        self.sean.land_squash()
        self.audio.sfx("thunk")

    def _anchors(self):
        head = (self.other.x, self.other.y + self.other.height)
        return {"Sean": (self.sean.x, self.sean.y + self.sean.height), **{k: head for k in OTHERS}}

    def _ask(self):
        self.dialogue.ask("Window seat or aircon?", ["Window seat", "Aircon", "Wherever"],
                          lambda i, label: S.add_hype(+8 if i == 0 else -4))
        if self.flow.demo:
            self.tweens.after(0.45, lambda: self.dialogue._pick(1))

    # ------------------------------------------------------------ update
    def update_scene(self, dt):
        n = self.index
        self.timer += dt
        self.sean.update(dt); self.other.update(dt); self.joshua.update(dt)
        self.sean.walk_speed = 1.0 if n in (1, 5) else 0.0     # S1/S5 walk with the leg rig
        if n in (1, 5):
            self.sean.x = 560 + math.sin(self.time * 1.2) * 120
        if n == 3 and self.timer < 0.9 and int(self.timer * 10) != int((self.timer - dt) * 10):
            self.particles.burst("spark", 960, 330, 3)
            self.rig.shake(0.12)
        if n == 5 and not self._slipped and self.timer > 0.45 and S.retries.get(5, 0) == 0:
            self._slipped = True
            self.slow_mo(0.35, 0.8); self.hit_stop(0.08); self.rig.shake(0.9)
            self.particles.burst("dust", self.sean.x, 260, 25)
        if n == 6 and self.timer > 0.2 and not self._confetti:
            self._confetti = True
            self.particles.burst("confetti", C.CX, 300, 60)
            self.audio.sfx("chime")

        if self.flow.demo and not self.done:
            if self.timer >= C.DEMO_SCENE_SECONDS + (0.5 if n == 2 else 0):
                self._finish()

    def _finish(self):
        if self.done or self.flow.transitions.active:
            return
        self.done = True
        n = self.index
        if n == C.DEMO_FAIL_SCENE and S.retries.get(n, 0) == 0 and self.flow.demo:
            self.flow.fail(n, "Slipped on the wet floor!")
        else:
            self.flow.complete(n, stars=min(3, 1 + n % 3), hype=+6)

    # ------------------------------------------------------------ draw
    def draw_world(self):
        n, t = self.index, self.time
        W, H = C.W, C.H
        base = C.SCENE_BG[n]
        # wall + floor, then parallax blobs drifting at 3 speeds => depth, never still
        arcade.draw_lbwh_rectangle_filled(-200, 0, W + 400, H, base)
        arcade.draw_lbwh_rectangle_filled(-200, 0, W + 400, 330, tuple(max(0, c - 40) for c in base))
        for speed, y, size, shade in ((18, 760, 120, 18), (40, 640, 80, 32), (80, 520, 56, 48)):
            for i in range(-1, 9):
                x = ((i * 300 + t * speed) % (W + 600)) - 300
                arcade.draw_ellipse_filled(x, y + math.sin(i + t * 0.5) * 10, size * 2.2, size,
                                           tuple(min(255, c + shade) for c in base))
        # labelled boxes (stand-ins for props / background layers)
        self._box(960, 150, 1500, 90, f"FLOOR  bg_{n}_front (placeholder)", (190, 160, 140))
        self._box(520, 900, 700, 110, C.SCENE_TITLES[n], (255, 255, 255), size=34)
        self._box(1380, 900, 640, 80, DEMO_FX[n], (255, 245, 200), size=22)
        self.sean.draw(); self.other.draw()
        self.text.draw("jlabel", "Joshua (inspector)", self.joshua.x, self.joshua.y - 30, 16, C.BLACK,
                       anchor_x="center", font_name=C.FONT)
        self.joshua.draw()
        # Joshua sips: a tiny cup bobbing to his face
        arcade.draw_circle_filled(self.joshua.x - 70, self.joshua.y + 90 + abs(math.sin(t * 1.4)) * 14, 12, (120, 80, 50))

    def _box(self, cx, cy, w, h, label, fill, size=20):
        bob = math.sin(self.time * 1.5 + cx * 0.01) * 4
        outlined_rounded_rect(cx, cy + bob, w, h, 18, fill, C.BLACK, 5)
        self.text.draw(f"box{cx}{cy}", label, cx, cy + bob - size * 0.35, size, C.BLACK,
                       anchor_x="center", bold=True, font_name=C.FONT)

    # ------------------------------------------------------------ input (non-demo)
    def on_press(self, x, y):
        if not self.flow.demo:
            self._finish()

    def on_key_scene(self, sym):
        if sym == arcade.key.SPACE and not self.flow.demo:
            self._finish()
