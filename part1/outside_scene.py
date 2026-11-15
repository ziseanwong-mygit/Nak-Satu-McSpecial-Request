"""
Scene 1 - Outside McDonald's.
Sean (player) and Jayvee (follows) walk across the plaza photo toward the entrance.
The sliding doors open by themselves as Sean gets close; walking into the doorway takes both
characters inside and hands over to the inside scene.
"""

import math
import os

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
from part1.character import Character, BODY_H
import ui
from ui import FONT, FONT_BOLD

ASSET_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

# The background is laid out on a 1024x572 grid (the image itself is 2x that); positions below are
# measured in those units, then mapped to the screen.
PHOTO_W, PHOTO_H = 1024, 572
KX = SCREEN_WIDTH / PHOTO_W
KY = SCREEN_HEIGHT / PHOTO_H


def world_x(ix: float) -> float:
    return ix * KX


def world_y(iy: float) -> float:
    return SCREEN_HEIGHT - iy * KY


def photo_y(wy: float) -> float:
    return (SCREEN_HEIGHT - wy) / KY


def depth_scale(wy: float) -> float:
    """Sprite scale at a screen height: people in the photo grow ~0.7 px per px toward the camera."""
    return 0.78 * (photo_y(wy) - 261) * KY / BODY_H


# Entrance glass doors (photo pixels): left, top, right, sill
DOOR_L, DOOR_T, DOOR_R, DOOR_SILL = 490, 265, 539, 326
DOOR_CX = world_x((DOOR_L + DOOR_R) / 2)
DOOR_W = world_x(DOOR_R - DOOR_L)
DOOR_BOTTOM = world_y(DOOR_SILL)
DOOR_TOP = world_y(DOOR_T)

# Where characters may walk (photo y range of the paved plaza) and the line they cross to go in
WALK_BOUNDS = (110.0, SCREEN_WIDTH - 110.0, world_y(470), world_y(352))
GATE_Y = world_y(362)
INSIDE_Y = world_y(314)
SENSOR_RANGE = 380.0     # the door opens when Sean is this close (screen px)

FOLLOW_FAR, FOLLOW_NEAR = 200.0, 130.0

PLAY, ENTERING, CLOSING, FADING = range(4)


class OutsideScene(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = arcade.Camera2D(
            projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
            position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
        )
        photo = Image.open(os.path.join(ASSET_DIR, "images", "mcdoutside.jpg")).convert("RGBA")
        self.bg = arcade.Texture(photo)
        # the two door leaves are cut from the image so they can slide apart
        k = photo.width / PHOTO_W
        mid = (DOOR_L + DOOR_R) // 2

        def leaf(l, r):
            return arcade.Texture(photo.crop((int(l * k), int(DOOR_T * k), int(r * k), int(DOOR_SILL * k))))
        self.leaf_l = leaf(DOOR_L, mid)
        self.leaf_r = leaf(mid, DOOR_R)

        # restaurant lobby seen through the opening, rendered once
        lobby = Image.new("RGBA", (1, 64))
        for i in range(64):
            f = i / 63
            lobby.putpixel((0, i), (int(38 + 70 * f), int(30 + 56 * f), int(26 + 44 * f), 255))
        self.lobby = arcade.Texture(lobby)

        self.sounds = {}
        for key, file in (("chime", "door_chime.wav"), ("step", "footstep.wav"), ("jingle", "mcd_jingle.wav")):
            try:
                self.sounds[key] = arcade.load_sound(os.path.join(ASSET_DIR, "sounds", file))
            except Exception:
                pass

        start_y = world_y(440)
        self.sean = Character("sean", 860.0, start_y, depth_scale, speed=300.0)
        self.jayvee = Character("jayvee", 700.0, start_y + 6, depth_scale, speed=315.0)

        self.state = PLAY
        self.keys = set()
        self.target = None            # click-to-walk destination (x, y)
        self.door_open = 0.0          # 0 closed .. 1 open
        self.door_wanted = False
        self.sean_alpha = 255
        self.jayvee_alpha = 255
        self.jayvee_go = False
        self.following = False
        self.timer = 0.0
        self.fade = 255.0
        self.t = 0.0

        self.txt_scene = arcade.Text("SCENE 1", 74, SCREEN_HEIGHT - 40, ui.GOLD, font_size=13,
                                     font_name=FONT_BOLD)
        self.txt_title = arcade.Text("Outside McDonald's", 74, SCREEN_HEIGHT - 66, ui.WHITE, font_size=22,
                                     font_name=FONT_BOLD)
        self.txt_goal_label = arcade.Text("OBJECTIVE", SCREEN_WIDTH - 74, SCREEN_HEIGHT - 40, ui.GOLD,
                                          font_size=13, font_name=FONT_BOLD, anchor_x="right")
        self.txt_goal = arcade.Text("Head to the McDonald's door", SCREEN_WIDTH - 74, SCREEN_HEIGHT - 66,
                                    ui.WHITE, font_size=22, font_name=FONT_BOLD, anchor_x="right")
        self.txt_enter = arcade.Text("ENTER", DOOR_CX, 0, ui.WHITE, font_size=17, font_name=FONT_BOLD,
                                     anchor_x="center", anchor_y="center")
        # control hints: (key caps, caption)
        self.hints = [(["W", "A", "S", "D"], "Walk"), (["Click"], "Walk to a spot"),
                      (["Door"], "Walk in to enter"), (["F11"], "Fullscreen")]
        self.hint_txt = [arcade.Text(c, 0, 0, ui.MUTED, font_size=15, font_name=FONT, anchor_y="center")
                         for _, c in self.hints]

    # ----------------------------------------------------------------- input
    def on_show_view(self):
        self.fade = 255.0

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
        self.keys.add(symbol)
        self.target = None

    def on_key_release(self, symbol: int, modifiers: int):
        self.keys.discard(symbol)

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int):
        if self.state != PLAY:
            return
        wx, wy = self.camera.unproject((x, y))[:2]
        on_door = abs(wx - DOOR_CX) < DOOR_W and DOOR_BOTTOM - 20 < wy < DOOR_TOP + 40
        if on_door:
            self.target = (DOOR_CX, GATE_Y + 4)
        else:
            self.target = (wx, wy)

    # ---------------------------------------------------------------- update
    def _held(self, *symbols) -> bool:
        return any(s in self.keys for s in symbols)

    def _clamp(self, x: float, y: float):
        left, right, bottom, top = WALK_BOUNDS
        return max(left, min(right, x)), max(bottom, min(top, y))

    def _walk_to(self, actor: Character, tx: float, ty: float, dt: float, bounds=None, arrive: float = 8.0) -> bool:
        """Steps actor toward a point; True once it has arrived."""
        dx, dy = tx - actor.x, ty - actor.y
        if math.hypot(dx, dy) < arrive:
            actor.step(0, 0, dt)
            return True
        actor.step(dx, dy * 2.0, dt, bounds)
        return False

    def on_update(self, dt: float):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.fade = max(0.0, self.fade - 300 * dt) if self.state != FADING else self.fade

        if self.state == PLAY:
            self._update_play(dt)
        elif self.state == ENTERING:
            self._update_entering(dt)
        elif self.state == CLOSING:
            self.timer -= dt
            self.door_wanted = False
            self.sean.step(0, 0, dt)
            self.jayvee.step(0, 0, dt)
            if self.timer <= 0:
                self.state = FADING
                self.play("jingle", 0.5)
        elif self.state == FADING:
            self.fade = min(255.0, self.fade + 330 * dt)
            if self.fade >= 255.0:
                from part1.inside_scene import InsideScene
                self.window.show_view(InsideScene())

        # sliding doors ease open / closed
        goal = 1.0 if self.door_wanted else 0.0
        self.door_open += max(-1, min(1, goal - self.door_open)) * min(abs(goal - self.door_open), 2.0 * dt)
        if self.sean.step_flag:
            self.play("step", 0.18)

    def _update_play(self, dt: float):
        dx = self._held(arcade.key.D, arcade.key.RIGHT) - self._held(arcade.key.A, arcade.key.LEFT)
        dy = self._held(arcade.key.W, arcade.key.UP) - self._held(arcade.key.S, arcade.key.DOWN)
        if dx or dy:
            self.sean.step(dx, dy * 1.8, dt, WALK_BOUNDS)
        elif self.target:
            tx, ty = self._clamp(*self.target)
            if self._walk_to(self.sean, tx, ty, dt, WALK_BOUNDS):
                self.target = None
        else:
            self.sean.step(0, 0, dt)

        # Jayvee tags along behind Sean: starts walking past FOLLOW_FAR, stops inside FOLLOW_NEAR
        gap_x, gap_y = self.sean.x - self.jayvee.x, self.sean.y - self.jayvee.y
        dist = math.hypot(gap_x, gap_y * 2.0)
        if dist > FOLLOW_FAR:
            self.following = True
        elif dist < FOLLOW_NEAR:
            self.following = False
        if self.following:
            self.jayvee.step(gap_x, gap_y * 2.0, dt, WALK_BOUNDS, min(1.25, 0.6 + dist / 300))
        else:
            self.jayvee.step(0, 0, dt)
            self.jayvee.face(self.sean.x)

        # automatic doors: open while Sean is near
        near = math.hypot(self.sean.x - DOOR_CX, (self.sean.y - GATE_Y) * 1.5) < SENSOR_RANGE
        if near and not self.door_wanted:
            self.play("chime", 0.5)
        self.door_wanted = near

        # walking into the open doorway takes them inside
        if self.door_open > 0.9 and abs(self.sean.x - DOOR_CX) < DOOR_W * 0.55 and self.sean.y >= GATE_Y - 2:
            self.state = ENTERING
            self.target = None
            self.jayvee_go = False

    def _update_entering(self, dt: float):
        self.door_wanted = True
        # Sean lines up with the door and walks through it, fading out as he passes the glass
        self._walk_to(self.sean, DOOR_CX - 14, INSIDE_Y + 12, dt, arrive=3.0)
        self.sean_alpha = self._inside_alpha(self.sean)
        if self.sean.y > world_y(336) and not self.jayvee_go:
            # Jayvee only starts after Sean is through the door
            self.sean.face(DOOR_CX)
        if self.sean_alpha < 120:
            self.jayvee_go = True
        if self.jayvee_go:
            self._walk_to(self.jayvee, DOOR_CX + 14, INSIDE_Y + 12, dt, arrive=3.0)
            self.jayvee_alpha = self._inside_alpha(self.jayvee)
        else:
            gap_x, gap_y = DOOR_CX + 60 - self.jayvee.x, GATE_Y - self.jayvee.y
            if math.hypot(gap_x, gap_y * 2.0) > 60:
                self.jayvee.step(gap_x, gap_y * 2.0, dt)
            else:
                self.jayvee.step(0, 0, dt)
        if self.sean_alpha == 0 and self.jayvee_alpha == 0:
            self.state = CLOSING
            self.timer = 0.9

    @staticmethod
    def _inside_alpha(actor: Character) -> int:
        """Fully visible until the sill, then fades out over the last bit of the walk."""
        sill, inside = world_y(334), INSIDE_Y
        return int(255 * max(0.0, min(1.0, (actor.y - inside) / (sill - inside))))

    def play(self, key: str, volume: float):
        if key in self.sounds:
            try:
                arcade.play_sound(self.sounds[key], volume=volume)
            except Exception:
                pass

    # ------------------------------------------------------------------ draw
    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
        self._draw_door()

        for actor, alpha in sorted(((self.sean, self.sean_alpha), (self.jayvee, self.jayvee_alpha)),
                                   key=lambda a: -a[0].y):
            if alpha > 0:
                actor.draw(alpha)

        self._draw_door_marker()
        self._draw_hud()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))

    def _draw_door(self):
        """Doors are the photo itself when closed; when opening, show the lobby and slide the leaves apart."""
        p = self.door_open
        if p <= 0.001:
            return
        left = DOOR_CX - DOOR_W / 2
        h = DOOR_TOP - DOOR_BOTTOM
        # restaurant lobby seen through the opening
        arcade.draw_texture_rect(self.lobby, arcade.rect.LBWH(left, DOOR_BOTTOM, DOOR_W, h))
        arcade.draw_lbwh_rectangle_filled(left, DOOR_BOTTOM, DOOR_W, h * 0.16, (150, 128, 104))   # floor
        for lx in (0.25, 0.75):
            arcade.draw_circle_filled(left + DOOR_W * lx, DOOR_TOP - 12, 4, (255, 226, 160))      # ceiling lights
        # sliding leaves
        leaf_w = DOOR_W / 2
        slide = p * leaf_w * 0.55
        arcade.draw_texture_rect(self.leaf_l, arcade.rect.LBWH(left - slide, DOOR_BOTTOM, leaf_w, h))
        arcade.draw_texture_rect(self.leaf_r, arcade.rect.LBWH(DOOR_CX + slide, DOOR_BOTTOM, leaf_w, h))

    def _draw_door_marker(self):
        """Bouncing badge over the door while the player has not reached it yet."""
        if self.state != PLAY:
            return
        bob = math.sin(self.t * 5.0) * 7
        y = DOOR_TOP + 62 + bob
        ui.draw_pill(DOOR_CX, y + 30, 150, 50, (240, 62, 46, 255), (190, 26, 20, 255),
                     border=(255, 214, 110, 255), glow=(255, 70, 40, 120), border_w=3)
        self.txt_enter.y = y + 31
        self.txt_enter.draw()
        arcade.draw_triangle_filled(DOOR_CX - 15, y + 2, DOOR_CX + 15, y + 2, DOOR_CX, y - 18, ui.GOLD)

    def _draw_hud(self):
        w, h = SCREEN_WIDTH, SCREEN_HEIGHT
        ui.draw_gradient(0, h - 130, w, 130, (8, 10, 22, 215), (8, 10, 22, 0))      # top fade
        ui.draw_gradient(0, 0, w, 120, (8, 10, 22, 0), (8, 10, 22, 215))            # bottom fade
        # top-left / top-right: red marker bars beside the scene title and the objective
        arcade.draw_lbwh_rectangle_filled(52, h - 72, 6, 48, ui.RED)
        arcade.draw_lbwh_rectangle_filled(w - 58, h - 72, 6, 48, ui.GOLD)
        for t in (self.txt_scene, self.txt_title, self.txt_goal_label, self.txt_goal):
            t.draw()
        # control hints in a floating pill along the bottom
        items = []
        total = 0
        for (caps, _), txt in zip(self.hints, self.hint_txt):
            cap_w = sum(ui.key_cap(c)[1] + 6 for c in caps)
            items.append((caps, txt, cap_w))
            total += cap_w + 10 + txt.content_width + 44
        total -= 44
        x = (w - total) / 2
        ui.draw_panel(x - 36, 12, total + 72, 56, radius=28, top=(18, 22, 38, 215), bottom=(10, 12, 24, 215),
                      border=(255, 255, 255, 40), border_w=1, pad=14)
        for caps, txt, cap_w in items:
            for c in caps:
                tex, cw = ui.key_cap(c)
                arcade.draw_texture_rect(tex, arcade.rect.LBWH(x, 36 - tex.height / 2 + 3, tex.width, tex.height))
                x += cw + 6
            x += 4
            txt.x, txt.y = x, 40
            txt.draw()
            x += txt.content_width + 44
