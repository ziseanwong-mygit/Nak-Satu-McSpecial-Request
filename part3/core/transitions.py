"""Scene transitions: fade, iris, wipe, tray-slide.

One Transitions object lives in Flow (it must outlive scenes). A transition has two
halves: COVER (screen fills), then at the midpoint on_mid() swaps the view, then REVEAL.
Progress p runs 0 -> 1 -> 0 style via `s` in [0, 2].
"""
import math
import arcade
from .. import config as C
from .draw import rounded_rect
from .tween import in_out_cubic, out_cubic

COVER = (24, 16, 32)
STRIPE = C.GOLD


class Transitions:
    def __init__(self):
        self.kind = None
        self.s = 0.0            # 0..1 cover, 1..2 reveal
        self.dur = C.TRANSITION_TIME
        self.on_mid = None
        self._mid_done = False

    @property
    def active(self): return self.kind is not None

    def go(self, kind, on_mid, dur=None):
        if self.active:
            return False
        self.kind, self.on_mid, self.s, self._mid_done = kind, on_mid, 0.0, False
        self.dur = dur or C.TRANSITION_TIME
        return True

    def update(self, dt):
        if not self.kind:
            return
        self.s += dt / self.dur
        if self.s >= 1.0 and not self._mid_done:
            self._mid_done = True
            self.s = 1.0
            if self.on_mid:
                cb, self.on_mid = self.on_mid, None
                cb()
        if self.s >= 2.0:
            self.kind = None

    def draw(self):
        if not self.kind:
            return
        s = self.s
        cover_phase = s < 1.0
        p = in_out_cubic(s) if cover_phase else in_out_cubic(2.0 - s)   # 0 clear .. 1 covered
        W, H = C.W, C.H
        if self.kind == "fade":
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (*COVER, int(255 * p)))
        elif self.kind == "iris":
            self._iris(p)
        else:   # wipe / tray share the sliding cover
            if cover_phase:
                front = out_cubic(s) * W
                arcade.draw_lbwh_rectangle_filled(0, 0, front, H, COVER)
            else:
                back = out_cubic(s - 1.0) * W
                arcade.draw_lbwh_rectangle_filled(back, 0, W - back, H, COVER)
                front = back
            edge = front
            if self.kind == "wipe":
                arcade.draw_lbwh_rectangle_filled(edge - 18, 0, 36, H, STRIPE)
            else:
                self._tray(edge)

    def _iris(self, p):
        """Black ring that closes onto the screen centre (S2 -> kitchen 'iris-wipe')."""
        W, H = C.W, C.H
        cx, cy = W / 2, H / 2
        rmax = math.hypot(W, H) / 2 + 20
        r = (1 - p) * rmax
        if r < 2:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, COVER)
            return
        n = 48
        for i in range(n):
            a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
            arcade.draw_polygon_filled([
                (cx + math.cos(a0) * r, cy + math.sin(a0) * r), (cx + math.cos(a1) * r, cy + math.sin(a1) * r),
                (cx + math.cos(a1) * rmax * 1.2, cy + math.sin(a1) * rmax * 1.2), (cx + math.cos(a0) * rmax * 1.2, cy + math.sin(a0) * rmax * 1.2)], COVER)
        arcade.draw_circle_outline(cx, cy, r, STRIPE, 8, num_segments=64)

    def _tray(self, edge):
        """A cafeteria tray carrying burger bits shoves the cover across (S4 -> S5)."""
        tw, th = 300, C.H * 0.78
        x = edge + 20
        rounded_rect(x, C.H / 2, tw, th, 36, (110, 78, 52))
        rounded_rect(x, C.H / 2, tw - 36, th - 36, 28, (150, 108, 72))
        food = ((230, 160, 60), (110, 200, 90), (150, 60, 40), (245, 225, 180))   # bun, lettuce, patty, cheese
        for i, col in enumerate(food):
            arcade.draw_circle_filled(x, C.H * 0.2 + i * 150 + math.sin(edge * 0.02 + i) * 8, 52 - i * 4, col, num_segments=24)
