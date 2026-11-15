"""
Scene 4 Dining Scene Props & Table Renderer.

Handles:
  - Table and floor contact shadows
  - Dining props (burgers, soda cups, nugget box, shared tray, fries cartons)
  - Fry snatch slash impact visual effect
"""

import arcade
from ..common import img, lerp
from .config import (
    SEAN_X, JAY_X, SEAT_Y, TABLE_X, TABLE_SCALE, FLOOR_Y,
    SURF_FRONT, SURF_BACK, SEAN_MEAL_X, JAY_MEAL_X,
    TRAY_X, TRAY_D, PILE_LIFT, FRY_LIE_ANGLE, FRY_LIE_DX, FRY_LIE_Y,
    NUGGET_X, NUGGET_D, TRAY_SCALE, SEAN_CARTON_X, JAY_CARTON_X,
    SEAN_DRINK_X, JAY_DRINK_X, TOSS_VX, TOSS_VY, TOSS_G
)


class DiningPropsRenderer:
    def __init__(self):
        self.table = img("table_toon")
        self.tray = img("tray_brown_toon")
        self.pile = img("fries_pile_toon")
        self.fry = img("fry_single_toon")
        self.carton_full = img("fries_carton_full_toon")
        self.carton_empty = img("fries_carton_empty_toon")
        self.nuggets = img("nugget_box_toon")
        self.burger = img("burger_toon")
        self.drink = img("soda_cup_toon")

    @staticmethod
    def surface_y(d: float) -> float:
        """Table-top height for depth d: 0 = front edge, 1 = back edge."""
        return lerp(SURF_FRONT, SURF_BACK, d)

    def shadow(self, x, y, w):
        arcade.draw_ellipse_filled(x, y, w, w * 0.16, (30, 16, 8, 90))

    def draw_floor_shadows(self):
        for x in (SEAN_X, JAY_X):
            arcade.draw_ellipse_filled(x, SEAT_Y + 4, 400, 64, (12, 6, 2, 70))
            arcade.draw_ellipse_filled(x, SEAT_Y + 4, 270, 40, (12, 6, 2, 95))
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 16, 520, 80, (12, 6, 2, 60))
        arcade.draw_ellipse_filled(TABLE_X, FLOOR_Y + 4, 330, 46, (12, 6, 2, 110))

    def draw_table(self):
        self.table.draw(TABLE_X, FLOOR_Y, TABLE_SCALE)

    def draw_slash(self, slash_t: float):
        if slash_t <= 0:
            return
        prog = max(0.0, min(1.0, 1.0 - slash_t / 0.65))
        alpha = int(max(0, min(255, 255 * (1.0 - prog))))
        ty = self.surface_y(TRAY_D) + 15
        x1, y1 = TRAY_X - 220, ty - 30
        x2, y2 = TRAY_X + 220, ty + 50

        # Layer 1: Wide electric cyan glow
        arcade.draw_line(x1, y1, x2, y2, (80, 225, 255, int(max(0, min(255, alpha * 0.60)))), 24)
        # Layer 2: Radiant cyan line
        arcade.draw_line(x1, y1, x2, y2, (140, 240, 255, int(max(0, min(255, alpha * 0.85)))), 12)
        # Layer 3: Sharp pure white core blade
        arcade.draw_line(x1, y1, x2, y2, (255, 255, 255, alpha), 4)

        # Center flash impact star with cross flare
        flash_r = max(2.0, 22.0 * (1.0 - prog))
        arcade.draw_circle_filled(TRAY_X, ty + 10, flash_r, (255, 255, 255, alpha))
        if prog < 0.45:
            k = (1.0 - prog / 0.45) * 35.0
            arcade.draw_line(TRAY_X - k, ty + 10, TRAY_X + k, ty + 10, (255, 255, 255, alpha), 3)
            arcade.draw_line(TRAY_X, ty + 10 - k, TRAY_X, ty + 10 + k, (255, 255, 255, alpha), 3)

        # Expanding radial shockwave ring on deflection
        if prog < 0.50:
            ring_p = max(0.0, min(1.0, prog / 0.50))
            ring_r = 10.0 + ring_p * 85.0
            ring_a = int(max(0, min(255, 220 * (1.0 - ring_p))))
            arcade.draw_circle_outline(TRAY_X, ty + 10, ring_r, (120, 235, 255, ring_a), max(1.0, 4.5 * (1.0 - ring_p)), num_segments=24)
            arcade.draw_circle_outline(TRAY_X, ty + 10, ring_r * 0.72, (255, 255, 255, int(max(0, min(255, ring_a * 0.75)))), 2, num_segments=20)

    def draw_props(self, view):
        items = []

        def add(d, x, im, scale, shadow_w, **kw):
            y = self.surface_y(d) - 4 + kw.pop("dy", 0.0)
            def f(im=im, x=x, y=y, scale=scale, kw=kw, sw=shadow_w):
                if sw:
                    self.shadow(x, y - 2, sw)
                im.draw(x, y, scale, **kw)
            items.append((d, f))

        if view.burger_scale > 0.02:
            add(0.10, SEAN_MEAL_X, self.burger, 0.26 * view.burger_scale, 130 * view.burger_scale)
            add(0.10, JAY_MEAL_X, self.burger, 0.26 * view.burger_scale, 130 * view.burger_scale)
        add(0.72, SEAN_DRINK_X, self.drink, 0.21, 52, angle=-view.soda_tilt)
        add(0.72, JAY_DRINK_X, self.drink, 0.21, 52, angle=view.soda_tilt)

        if view.nugget_here:
            add(NUGGET_D, NUGGET_X, self.nuggets, 0.38, 125)

        # Shared tray
        add(TRAY_D, TRAY_X, self.tray, TRAY_SCALE, 340)
        if view.pile_scale > 0:
            add(TRAY_D - 0.02, TRAY_X, self.pile, 112 / self.pile.body_h * view.pile_scale, 0, dy=PILE_LIFT)

        if view.fry_left and view.pile_scale == 0:
            fy = self.surface_y(TRAY_D) + FRY_LIE_Y
            items.append((TRAY_D - 0.02, lambda fy=fy: self.fry.draw_center(
                TRAY_X + FRY_LIE_DX, fy, 60 / self.fry.body_h, angle=FRY_LIE_ANGLE)))

        if view.cartons == "full":
            add(0.78, SEAN_CARTON_X, self.carton_full, 0.27, 90)
            add(0.78, JAY_CARTON_X, self.carton_full, 0.27, 90)
        elif view.cartons == "empty":
            ct = view.toss_t
            for x0, d in ((SEAN_CARTON_X, -1), (JAY_CARTON_X, 1)):
                y0 = self.surface_y(0.78) - 4
                if ct <= 0:
                    add(0.78, x0, self.carton_empty, 0.53, 90, angle=-18 * d)
                else:
                    x = x0 + d * TOSS_VX * ct
                    y = y0 + TOSS_VY * ct - 0.5 * TOSS_G * ct * ct
                    items.append((2.0, lambda x=x, y=y, d=d, ct=ct:
                                  self.carton_empty.draw(x, y, 0.53, angle=-18 * d + d * 900 * ct)))

        for _, f in sorted(items, key=lambda it: -it[0]):
            f()
