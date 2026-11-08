"""Comedic game-over card (retry) and the placeholder for Jayvee's DiningView hand-off."""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect
from ..core.scene import Scene


class GameOverView(Scene):
    bg_color = (40, 16, 24)
    music_intensity = 1.0

    def __init__(self, flow, scene_index, reason):
        self.scene_index, self.reason = scene_index, reason
        self.index = 0
        super().__init__(flow)

    def setup(self):
        self.timer = 0.0
        self.card_y = 1500.0
        self.tweens.to(self, "card_y", C.CY, 0.55, "out_bounce")
        self.tweens.after(0.1, self._crash)
        self.particles.emitter("smoke", C.CX, 300, 14, spread=(300, 10))
        S.add_hype(-10)

    def _crash(self):
        self.rig.shake(0.8)
        self.audio.sfx("fail")

    def update_scene(self, dt):
        self.timer += dt
        if self.flow.demo and self.timer > C.DEMO_GAMEOVER_SECONDS:
            self._retry()

    def _retry(self):
        if not self.flow.transitions.active:
            self.flow.retry(self.scene_index)

    def draw_world(self):
        arcade.draw_lbwh_rectangle_filled(-200, -200, C.W + 400, C.H + 400, (60, 20, 30))
        for i in range(12):   # slow rotating sunburst keeps the card alive
            a = math.radians(i * 30 + self.time * 12)
            arcade.draw_triangle_filled(C.CX, C.CY, C.CX + math.cos(a) * 1500, C.CY + math.sin(a) * 1500,
                                        C.CX + math.cos(a + .2) * 1500, C.CY + math.sin(a + .2) * 1500, (80, 26, 40))

    def draw_ui(self):
        wob = math.sin(self.time * 8) * 1.5
        outlined_rounded_rect(C.CX, self.card_y, 1000, 420, 36, (255, 244, 214), C.BLACK, 8)
        self.text.draw("go_t", "YOU'RE FIRED!", C.CX, self.card_y + 90 + wob, 84, C.RED, anchor_x="center", bold=True, font_name=C.FONT)
        self.text.draw("go_r", self.reason, C.CX, self.card_y + 10, 36, C.BLACK, anchor_x="center", font_name=C.FONT)
        self.text.draw("go_h", f"Attempt {S.retries.get(self.scene_index, 1)}   -   press R / click to retry",
                       C.CX, self.card_y - 90, 28, (90, 60, 40), anchor_x="center", font_name=C.FONT)

    def on_press(self, x, y): self._retry()

    def on_key_scene(self, sym):
        if sym in (arcade.key.R, arcade.key.SPACE, arcade.key.ENTER):
            self._retry()


class HandoffPlaceholder(Scene):
    """Stands in for DiningView in standalone dev (docs/15). Shows the hand-off state."""
    bg_color = (20, 24, 40)

    def __init__(self, flow):
        self.index = 7
        super().__init__(flow)

    def setup(self):
        self.particles.emitter("confetti", C.CX, C.H + 20, 18, spread=(900, 10), angle=(260, 280), speed=(50, 120))

    def draw_ui(self):
        self.text.draw("h1", "HAND-OFF  ->  DiningView (Jayvee, Part 4)", C.CX, C.CY + 60, 56, C.GOLD,
                       anchor_x="center", bold=True, font_name=C.FONT)
        self.text.draw("h2", f"hype {S.hype:.0f}   stars {S.total_stars}   burger {S.burger_quality:.2f}   retries {sum(S.retries.values())}",
                       C.CX, C.CY - 20, 36, C.WHITE, anchor_x="center", font_name=C.FONT)
