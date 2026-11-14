"""
Placeholder for the inside of McDonald's. The hunger cutscene and the walkable
restaurant will be built here next.
"""

import arcade

from constants import SCREEN_WIDTH, SCREEN_HEIGHT


class InsideScene(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = arcade.Camera2D(
            projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
            position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
        )
        self.fade = 255.0
        self.text = arcade.Text("Sean and Jayvee are inside McDonald's.\n(Hunger cutscene comes next)",
                                SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, arcade.color.WHITE, font_size=30,
                                multiline=True, width=SCREEN_WIDTH, align="center",
                                anchor_x="center", anchor_y="center")

    def on_update(self, dt: float):
        self.fade = max(0.0, self.fade - 250 * dt)

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.ESCAPE:
            arcade.exit()

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (42, 30, 24))
        self.text.draw()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))
