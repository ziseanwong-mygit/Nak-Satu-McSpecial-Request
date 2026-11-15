"""Opening of Part 3: a dark screen on which the game logo (title_card) slams in, then S1 is revealed.

The view itself is almost empty: the slam, the confetti and the sound belong to the Transitions
object (core/transitions.py), which can show a card while the screen is covered. This view only
exists so that something is on screen (and updating) before the first real scene is built.
"""
import arcade
from .. import config as C
from ..core.scene import Scene
from ..core.transitions import COVER


class OpeningView(Scene):
    bg_color = COVER
    index = 0

    def setup(self):
        hold = C.W2_OPENING_HOLD_BOT if self.flow.demo else C.W2_OPENING_HOLD
        card = dict(logo=True, small=C.W2_OPENING_SUB)
        self.flow.transitions.open_covered(lambda: self.flow._show(1), card, hold)

    def draw_world(self):
        arcade.draw_lbwh_rectangle_filled(-200, -200, C.W + 400, C.H + 400, COVER)
