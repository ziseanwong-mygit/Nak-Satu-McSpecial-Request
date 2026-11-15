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
        self.timer = 0.0
        self.text = arcade.Text("Sean and Jayvee are inside McDonald's.",
                                SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, arcade.color.WHITE, font_size=30,
                                multiline=True, width=SCREEN_WIDTH, align="center",
                                anchor_x="center", anchor_y="center")

    def on_show_view(self):
        self._continue()      # no "they are inside" screen: go straight to the menu scene

    def on_update(self, dt: float):
        pass

    def _continue(self):
        from part2.ordering_scene import OrderingScene

        def _part3():
            from part3.entry import Part3Start
            return Part3Start()

        def _ordering():
            return OrderingScene(next_view=_part3)

        from part3.entry import Part3Prologue
        self.window.show_view(Part3Prologue(_ordering))   # S0: find the menu -> then the ordering scene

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
