"""ThoughtChoice: Sean's choices shown as a comic thought bubble with one icon button per option (S2, Wow 7).

Used instead of the plain choice cards of core/dialogue.py for moments where Sean is THINKING.
Everything is drawn in code except the three icons (assets/gen/props/icon_*.png):
  - three small puffs pop up from Sean's head, one after the other
  - the cloud (a ring of overlapping circles) pops open with an overshoot
  - the icon buttons drop in one by one; the one under the mouse wobbles and grows
  - on a pick, the chosen icon jumps forward, the others shrink, the cloud closes, then on_pick(i, label) runs

The scene forwards input:  on_move(x, y), on_click(x, y) -> bool, on_key(sym) -> bool   (screen px, 1920x1080)
"""
import math
import arcade
from .. import config as C
from ..core.assets import get_assets
from ..core.tween import Spring, Value, clamp, out_back

INK = (20, 16, 24)
PAPER = (255, 255, 255)


class ThoughtChoice:
    def __init__(self, scene, prompt, options, on_pick, icons=C.W2_THOUGHT_ICONS):
        self.scene, self.prompt, self.options, self.on_pick = scene, prompt, list(options), on_pick
        self.icons = [get_assets().texture(i, (200, 200)) for i in icons[:len(self.options)]]
        self.open = Value(0.0)               # 0 closed .. 1 open
        self.t = 0.0
        self.hover = -1
        self.picked = -1
        self.done = False
        self.wobble = [Spring(0.0, 0.0, 260, 8) for _ in self.options]
        scene.tweens.to(self.open, "v", 1.0, C.W2_THOUGHT_POP_S, "linear")
        scene.audio.sfx("pop", 0.9)

    # ---- layout ----
    def pos(self, i):
        cx, cy = C.W2_THOUGHT_POS
        return cx + (i - (len(self.options) - 1) / 2) * C.W2_THOUGHT_SPACING, cy - 30

    def _hit(self, x, y):
        r = C.W2_THOUGHT_SPACING / 2 - 10
        for i in range(len(self.options)):
            px, py = self.pos(i)
            if abs(x - px) < r and abs(y - py) < 130:
                return i
        return -1

    # ---- input ----
    def on_move(self, x, y):
        if self.picked >= 0 or self.open.v < 0.9:
            return
        h = self._hit(x, y)
        if h != self.hover and h >= 0:
            self.wobble[h].kick(9)
            self.scene.audio.sfx("tick_timer", 0.5)
        self.hover = h

    def on_click(self, x, y) -> bool:
        if self.done:
            return False
        h = self._hit(x, y)
        if h >= 0:
            self.pick(h)
        return True                           # while the bubble is open it swallows every click

    def on_key(self, sym) -> bool:
        i = sym - arcade.key.KEY_1
        if not self.done and 0 <= i < len(self.options):
            self.pick(i)
            return True
        return False

    def pick(self, i):
        if self.picked >= 0 or self.open.v < 0.9:
            return
        self.picked = i
        self.wobble[i].kick(16)
        self.scene.audio.sfx("chime", 0.9)
        tw = self.scene.tweens
        tw.to(self.open, "v", 0.0, 0.3, "in_cubic", delay=0.45, on_done=self._closed)

    def _closed(self):
        self.done = True
        self.on_pick(self.picked, self.options[self.picked])

    # ---- per frame ----
    def update(self, dt):
        self.t += dt
        for w in self.wobble:
            w.update(dt)

    def draw(self):
        if self.done:
            return
        o = self.open.v
        cx, cy = C.W2_THOUGHT_POS
        w, h = C.W2_THOUGHT_SIZE
        tx, ty = C.W2_THOUGHT_TAIL_TO
        # 1. the tail: three puffs from Sean's head up to the cloud, each popping a little later
        for i, (k, r) in enumerate(((0.12, 16), (0.30, 26), (0.52, 38))):
            s = out_back(clamp((o - i * 0.12) * 4))
            if s <= 0:
                continue
            x = tx + (cx + w * 0.3 - tx) * k
            y = ty + (cy - h * 0.45 - ty) * k + math.sin(self.t * 3 + i) * 4
            arcade.draw_circle_filled(x, y, (r + 6) * s, INK)
            arcade.draw_circle_filled(x, y, r * s, PAPER)
        # 2. the cloud: a ring of bumps around an ellipse (all outlines first, then all fills)
        s = out_back(clamp((o - 0.3) / 0.7)) if self.picked < 0 else clamp(o)
        if s <= 0.01:
            return
        bumps = []
        n = 14
        for i in range(n):
            a = math.tau * i / n
            br = (74 + 16 * math.sin(i * 2.4)) * s + math.sin(self.t * 2 + i) * 3      # bumps breathe
            bumps.append((cx + math.cos(a) * (w / 2 - 60) * s, cy + math.sin(a) * (h / 2 - 50) * s, br))
        for x, y, r in bumps:
            arcade.draw_circle_filled(x, y, r + 7, INK, num_segments=24)
        arcade.draw_ellipse_filled(cx, cy, (w - 90) * s, (h - 60) * s, PAPER)
        for x, y, r in bumps:
            arcade.draw_circle_filled(x, y, r, PAPER, num_segments=24)
        if s < 0.8:
            return
        self.scene.text.draw("th_prompt", self.prompt, cx, cy + h / 2 - 84, 28, (90, 80, 100), anchor_x="center",
                             bold=True, font_name=C.FONT)
        # 3. the icon buttons
        for i, label in enumerate(self.options):
            self._draw_option(i, label, o)

    def _draw_option(self, i, label, o):
        x, y = self.pos(i)
        appear = out_back(clamp((o - 0.55 - i * 0.1) * 5)) if self.picked < 0 else 1.0
        if self.picked >= 0:                                   # after the pick: winner grows, losers shrink
            appear = (1.25 if i == self.picked else 0.55) * clamp(o * 1.5)
        if appear <= 0.02:
            return
        hov = i == self.hover or i == self.picked
        sc = appear * (1.14 if hov else 1.0) + self.wobble[i].value * 0.012
        ang = self.wobble[i].value * 1.5 + (math.sin(self.t * 5 + i) * 3 if hov else 0)
        bob = math.sin(self.t * 2.2 + i * 1.4) * 5
        if hov:                                                # soft gold disc behind the hovered icon
            arcade.draw_circle_filled(x, y + 20 + bob, 96 * sc, (255, 215, 90, 150))
        t = self.icons[i]
        k = C.W2_THOUGHT_ICON_BOX / max(t.width, t.height) * sc
        arcade.draw_texture_rect(t, arcade.XYWH(x, y + 22 + bob, t.width * k, t.height * k), angle=ang)
        col = C.RED if hov else INK
        self.scene.text.draw(f"th_num{i}", f"{i + 1}", x - 104, y + 84 + bob, 22, (150, 140, 160), anchor_x="center",
                             bold=True, font_name=C.FONT)
        self.scene.text.draw(f"th_opt{i}{hov}", label, x, y - 92, 22, col, anchor_x="center", bold=True, font_name=C.FONT)
