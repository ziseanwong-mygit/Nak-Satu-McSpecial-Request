"""
Scene 4 Fight Scene Fighters Stance & Animation System.

Handles:
  - Sean pose selection, tray height sync, hurt tint, pummel rush offset
  - Sean super meter golden flame aura
  - Jayvee pose selection, dizzy wobble, overhead danger badge & stun stars
"""

import math
import random

import arcade

import ui
from .config import (
    SEAN_X, JAY_X, GROUND_Y, FIGHT_SCALE, INTRO, PLAY, INTERMISSION, ULT, LOSE
)


class FighterRenderer:
    def __init__(self, s_tray, s_fight, j):
        self.s_tray = s_tray
        self.s_fight = s_fight
        self.j = j
        self.k_tray = self.s_fight[0].body_h / self.s_tray[7].body_h
        self.j_feet = (self.j[0].ax, self.j[0].ay)

    def sean_pose(self, view):
        k = self.k_tray
        if view.state == INTERMISSION:
            return self.s_fight[6], 1.0
        if view.sean_exhaust > 0:
            if view.sean_hurt > 0:
                return self.s_fight[3], 1.0
            return self.s_fight[7], 1.0
        if view.pummel_t > 0:
            return self.s_tray[3], k
        if view.lift_qte is not None:
            return (self.s_fight[2], 1.0) if view.lift_qte["prog"] < 0.35 else (self.s_fight[1], 1.0)
        if view.state == ULT:
            return (self.s_fight[4] if view.state_t < 0.45 else self.s_fight[5]), 1.0
        if view.state == LOSE:
            return self.s_tray[6], k
        if view.sean_hurt > 0:
            return self.s_tray[6], k
        if view.bash_t > 0 or view.sean_block > 0.1 and view.bash_hit:
            return (self.s_tray[3] if view.lane == 2 else self.s_tray[4]), k
        if view.sean_block > 0:
            return self.s_tray[5], k
        if view.bash_cd > 0:
            return self.s_tray[7], k
        return self.s_tray[(2, 1, 0)[view.lane]], k

    def draw_sean(self, view):
        im, k = self.sean_pose(view)
        bob = math.sin(view.t * 4) * 3 if (
            view.state in (INTRO, PLAY)
            and view.bash_t <= 0
            and view.lift_qte is None
            and view.sean_exhaust <= 0
            and view.pummel_t <= 0
        ) else 0
        tint = (255, 150, 150) if view.sean_hurt > 0 and int(view.t * 20) % 2 == 0 else None

        # Dash rush offset during tray pummel
        pummel_x = 0.0
        if view.pummel_t > 0:
            prog = 1.0 - (view.pummel_t / 0.25)
            reach = JAY_X - 160 - SEAN_X
            if prog < 0.45:
                p = prog / 0.45
                pummel_x = reach * math.sin(p * math.pi / 2)
            else:
                p = (prog - 0.45) / 0.55
                pummel_x = reach * (1.0 - math.sin(p * math.pi / 2))

        im.draw(SEAN_X + pummel_x, GROUND_Y + bob, FIGHT_SCALE * k, tint=tint)

    def jay_pose(self, view):
        if view.ultimate.jay_fly is not None:
            return self.j[5]
        if view.state == LOSE and view.jay_laugh > 0:
            return self.j[7]
        if view.state == INTERMISSION:
            return self.j[6] if view.state_t < 1.3 else (self.j[4] if view.state_t < 2.0 else self.j[0])
        if view.lift_qte is not None or view.jay_exhaust > 0:
            return self.j[4] if int(view.t * 5) % 2 == 0 else self.j[6]
        if view.jay_hurt > 0:
            return self.j[4]
        if view.projectiles.throw_phase:
            return {"wind": self.j[1], "release": self.j[2], "follow": self.j[3]}[view.projectiles.throw_phase[0]]
        return self.j[0]

    def draw_jayvee(self, view):
        if view.ultimate.jay_fly is not None:
            x, y, ang = view.ultimate.jay_fly[0], view.ultimate.jay_fly[1], view.ultimate.jay_fly[2]
            self.j[5].draw_center(x, y + 240, FIGHT_SCALE, 255, -ang, flip=True)
            return

        im = self.jay_pose(view)
        bob = math.sin(view.t * 6) * 4 if view.jay_exhaust > 0 else (
            math.sin(view.t * 4 + 1) * 3 if im is self.j[0] else 0
        )
        tint = (255, 150, 150) if view.jay_hurt > 0 and int(view.t * 20) % 2 == 0 else None
        im.draw(JAY_X, GROUND_Y + bob, FIGHT_SCALE, flip=True, feet=self.j_feet, tint=tint)

        # Overhead Retro "!" Danger Badge during heavy throw windup
        if view.projectiles.danger_telegraph and view.state == PLAY:
            badge_x = JAY_X - 15
            badge_y = GROUND_Y + 500
            pulse = 1.0 + 0.10 * math.sin(view.t * 24)
            ui.draw_retro_plate(badge_x, badge_y, 56 * pulse, 44 * pulse, (255, 40, 40, 255), cut=6)
            pal = "white" if int(view.t * 20) % 2 == 0 else "red"
            ui.draw_pixel_text("!", badge_x, badge_y, pal_name=pal, scale=3)

        # Overhead Dizzy Stars while Jayvee is stunned during lift QTE or exhaust
        if (view.lift_qte is not None or view.jay_exhaust > 0) and view.state == PLAY:
            self.draw_dizzy_stars(view)

    def draw_dizzy_stars(self, view):
        cx, cy = JAY_X - 15, GROUND_Y + 490
        rx, ry = 42.0, 14.0
        for i in range(3):
            ang = view.t * 5.0 + i * (math.tau / 3)
            sx = cx + math.cos(ang) * rx
            sy = cy + math.sin(ang) * ry
            size = 7.0 + 2.0 * math.sin(ang)
            pts = [(sx, sy + size), (sx + size * 0.7, sy), (sx, sy - size), (sx - size * 0.7, sy)]
            arcade.draw_polygon_filled(pts, (255, 230, 80) if i != 1 else (255, 255, 180))
            arcade.draw_polygon_outline(pts, (200, 140, 20), 1.5)

    def draw_aura(self, view):
        cx, cy = SEAN_X + 10, GROUND_Y + 230
        pulse = math.sin(view.t * 9)
        for i in range(6):
            sc = 1.0 + i * 0.13 + 0.04 * pulse
            arcade.draw_ellipse_filled(cx, cy, 330 * sc, 560 * sc, (255, 214, 60, max(14, 78 - 12 * i)))
        for k in range(16):
            a = k / 16 * math.tau + view.t * 0.8
            r = 215 + 12 * math.sin(view.t * 11 + k)
            length = 70 + 45 * math.sin(view.t * 13 + k * 1.7)
            bx, by = cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 1.18
            tx, ty = cx + math.cos(a) * (r + length) * 0.78, cy + math.sin(a) * (r + length) * 1.18
            px, py = -math.sin(a) * 22, math.cos(a) * 22
            arcade.draw_triangle_filled(bx + px, by + py, bx - px, by - py, tx, ty, (255, 232, 90, 150))
