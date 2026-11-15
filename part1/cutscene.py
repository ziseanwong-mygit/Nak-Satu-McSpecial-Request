"""
Main menu and opening cutscene.
MenuView shows the title over the McDonald's illustration with a PLAY GAME button; pressing it
starts CutsceneView, a visual-novel style scene where Sean and Jayvee talk and the script appears
in a box underneath. Clicking (or Space / Enter) advances the dialogue. The last line asks whether
to eat at McDonald's: YES continues into OutsideScene, NO shows the GameOverView (Main Menu / Retry,
auto-returning to the menu after 8s of no input).
"""

import math
import os
import random

import arcade
import cv2
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from talk_blips import TalkBlips
from ui import FONT, FONT_BOLD

ASSET_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
PHOTO = os.path.join(ASSET_DIR, "images", "mcdoutside.jpg")
IMAGE_DIR = os.path.join(ASSET_DIR, "images")
THUMBNAIL = os.path.join(IMAGE_DIR, "thumbnail.jpg")
MENU_SEAN = (430, 350)       # centre of Sean on the thumbnail, in game coordinates
SEAN_AXIS = math.atan2(480, 260)   # body runs from the feet (300, 110) up to the head (560, 590)
SEAN_A, SEAN_B = 300, 150          # aura half-length along / across the body axis

INK = (34, 38, 56)
SPEAKER_COLORS = {"Sean": ((78, 124, 235), (40, 74, 176)), "Jayvee": ((255, 142, 52), (214, 92, 20))}

# (speaker, line, reaction); the last line is followed by the Yes / No choice.
# reaction = number of assets/images/reaction8_<n>.png (4-8 are Jayvee's) or, for Sean, 10+n = assets/images/seannew<n>.png (n = 1-6)
SCRIPT = [
    ("Sean", "Phew, that class dragged on forever. I'm starving!", 13),
    ("Jayvee", "Same here. Hey, look - there's a McDonald's right across the plaza.", 7),
    ("Sean", "Ooh, nice. A burger and fries sounds perfect right now.", 16),
    ("Jayvee", "Heh... loser pays for the winner's meal. Race you to the counter?", 5),
    ("Sean", "You're on! But I'm picking the table.", 14),
    ("Jayvee", "So, Sean... are we really going to eat at McDonald's?", 8),
]
IDLE_REACTION = {"Sean": 11, "Jayvee": 5}       # pose shown before a character has spoken
# per-reaction motion while it is the speaker's pose: (kind, strength)
REACTION_FX = {13: ("tremble", 5), 14: ("shake", 9), 16: ("shake", 6), 11: ("bounce", 12), 12: ("tremble", 6), 15: ("shake", 9), 4: ("sway", 4), 6: ("shake", 11), 7: ("sway", 5),
               5: ("bounce", 6), 8: ("bounce", 4)}
SEAN_SCALE = 1.7                               # seannew PNGs are 500x500 (character ~450 tall)
REACTION_SCALE = 2.0                           # reaction PNGs are 252x380; enlarged to portrait size
CHOICES = ["HELL YEAH", "HELL NO"]

# portrait placement: feet hidden behind the dialogue box, like a visual novel
PORTRAITS = {"Sean": (600, True), "Jayvee": (1320, False)}      # speaker -> (centre x, faces right)
PORTRAIT_BOTTOM = 196


def _camera() -> arcade.Camera2D:
    return arcade.Camera2D(
        projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
        position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
    )


def _background() -> arcade.Texture:
    return arcade.Texture(Image.open(PHOTO).convert("RGBA"))


def _load_reactions() -> dict:
    """Reaction poses: number -> (texture, drawn width, drawn height), trimmed to the character."""
    out = {}
    names = {n: (f"reaction8_{n}", REACTION_SCALE) for n in range(4, 9)}
    names.update({10 + n: (f"seannew{n}", SEAN_SCALE) for n in range(1, 7)})
    for n, (name, scale) in names.items():
        img = Image.open(os.path.join(IMAGE_DIR, f"{name}.png")).convert("RGBA")
        img = img.crop(img.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox())
        w, h = round(img.width * scale), round(img.height * scale)
        out[n] = (arcade.Texture(img.resize((w, h), Image.LANCZOS)), w, h)
    return out


INTRO_VIDEO = os.path.join(IMAGE_DIR, "McSpecial_Intro.mp4")
SKIP_APPEAR = 10.0          # seconds before the skip button shows up
SKIP_BUTTON = arcade.rect.XYWH(SCREEN_WIDTH - 60 - 190, SCREEN_HEIGHT - 40 - 46, 380, 92)   # top right, native 380x92


_music = {"snd": None, "player": None}


def start_menu_music():
    """Start the F1 opening titles loop unless it is already playing (shared by the intro and the menu)."""
    if _music["player"] is not None:
        return
    try:
        if _music["snd"] is None:
            _music["snd"] = arcade.load_sound(os.path.join(ASSET_DIR, "sounds", "New 2026 F1 Opening Titles.mp3"))
        _music["player"] = arcade.play_sound(_music["snd"], volume=0.2, loop=True)
    except Exception:
        pass


def stop_menu_music():
    if _music["player"] is not None:
        arcade.stop_sound(_music["player"])
        _music["player"] = None


class IntroView(arcade.View):
    """Plays McSpecial_Intro.mp4 first. After SKIP_APPEAR seconds skip_button.png appears at the top right;
    clicking it (or the video ending) goes to the main menu."""

    def __init__(self):
        super().__init__()
        self.camera = _camera()
        self.cap = cv2.VideoCapture(INTRO_VIDEO)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.frame_no = 0
        self.t = 0.0
        self.tex = None
        self.skip_tex = arcade.Texture(Image.open(os.path.join(IMAGE_DIR, "skip_button.png")).convert("RGBA"))
        self.hover = False
        self.done = not self.cap.isOpened()     # video ended / unreadable -> go to the menu
        self.left = False

    def on_show_view(self):
        start_menu_music()      # keeps playing into the main menu after the video ends / is skipped

    def on_hide_view(self):
        self.cap.release()

    def _skip_visible(self) -> bool:
        return self.t >= SKIP_APPEAR

    def finish(self):
        if not self.left:
            self.left = True
            self.window.show_view(MenuView())

    def on_mouse_motion(self, x, y, dx, dy):
        wx, wy = self.camera.unproject((x, y))[:2]
        b = SKIP_BUTTON
        self.hover = self._skip_visible() and b.left <= wx <= b.right and b.bottom <= wy <= b.top

    def on_mouse_press(self, x, y, button, modifiers):
        self.on_mouse_motion(x, y, 0, 0)
        if self.hover:
            self.finish()

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.SPACE and self._skip_visible():
            self.finish()

    def on_update(self, dt):
        if self.done:
            self.finish()
            return
        self.t += dt
        target = int(self.t * self.fps)
        frame = None
        while self.frame_no <= target:      # decode up to the frame that matches the clock
            ok, img = self.cap.read()
            if not ok:
                self.done = True
                return
            self.frame_no += 1
            frame = img
        if frame is not None:
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA))
            if self.tex is None:
                self.tex = arcade.Texture(image)
            else:
                self.tex.image = image
                self.window.ctx.default_atlas.update_texture_image(self.tex)

    def on_draw(self):
        self.clear()
        self.camera.use()
        if self.tex is not None:
            arcade.draw_texture_rect(self.tex, arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
        if self._skip_visible():
            k = 1.06 if self.hover else 1.0
            b = SKIP_BUTTON
            arcade.draw_texture_rect(self.skip_tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))


GAME_OVER_SECONDS = 8.0     # idle time on the game-over screen before it returns to the menu
GAME_OVER_FADE = 0.5


class MenuView(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = _camera()
        self.bg = arcade.Texture(Image.open(THUMBNAIL).convert("RGBA"))
        self.t = 0.0
        self.hover = False
        self.intro = 0.0
        self.btn = arcade.rect.XYWH(SCREEN_WIDTH / 2, 250, 520, 110)
        self.exit_btn = arcade.rect.XYWH(SCREEN_WIDTH / 2, 125, 300, 100)      # under the play button
        self.exit_hover = False
        self.exit_tex = arcade.Texture(Image.open(os.path.join(IMAGE_DIR, "exit_button.png")).convert("RGBA"))
        self.exit_hover_tex = arcade.Texture(Image.open(os.path.join(IMAGE_DIR, "exit_button_hover.png")).convert("RGBA"))
        cx = SCREEN_WIDTH / 2
        self.label = arcade.Text("PLAY GAME", self.btn.x, self.btn.y + 2, ui.WHITE, font_size=34,
                                 font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.hint = arcade.Text("Enter  or  Click  to start        F11  fullscreen", cx, 36, ui.WHITE,
                                font_size=16, font_name=FONT, anchor_x="center", anchor_y="center")
        self.flames = []                  # rising ki sparks around Sean
        self.bolts = []                   # short lightning arcs
        self.bolt_timer = 0.5
        self.spawn_acc = 0.0

    def on_show_view(self):
        start_menu_music()

    def on_hide_view(self):
        stop_menu_music()

    def _body_point(self, spread=1.0):
        """Random point on / near Sean's silhouette (an ellipse along his body axis)."""
        th = random.uniform(0, math.tau)
        k = random.uniform(0.55, 1.0) * spread
        lx, ly = SEAN_A * k * math.cos(th), SEAN_B * k * math.sin(th)
        c, s_ = math.cos(SEAN_AXIS), math.sin(SEAN_AXIS)
        return MENU_SEAN[0] + lx * c - ly * s_, MENU_SEAN[1] + lx * s_ + ly * c

    def _spawn_flame(self):
        """Rising golden ki sparks."""
        x, y = self._body_point(1.05)
        self.flames.append({"x": x, "y": y, "vy": random.uniform(70, 190), "vx": random.uniform(-14, 14),
                            "size": random.uniform(2.0, 5.0), "life": 0.0, "max": random.uniform(1.0, 2.0),
                            "ph": random.uniform(0, 6.28)})

    def _spawn_bolt(self):
        """A short jagged ki-lightning arc that crackles off the aura."""
        x, y = self._body_point(1.1)
        dx, dy = x - MENU_SEAN[0], y - MENU_SEAN[1]
        d = math.hypot(dx, dy) or 1
        dx, dy = dx / d, dy / d
        pts = [(x, y)]
        for i in range(1, 8):
            step = i * random.uniform(14, 22)
            pts.append((x + dx * step + random.uniform(-14, 14), y + dy * step + random.uniform(-14, 14) + i * 4))
        self.bolts.append({"pts": pts, "life": 0.0, "max": random.uniform(0.10, 0.20)})

    def on_mouse_motion(self, x, y, dx, dy):
        wx, wy = self.camera.unproject((x, y))[:2]
        self.hover = self.btn.left <= wx <= self.btn.right and self.btn.bottom <= wy <= self.btn.top
        e = self.exit_btn
        self.exit_hover = e.left <= wx <= e.right and e.bottom <= wy <= e.top

    def on_mouse_press(self, x, y, button, modifiers):
        self.on_mouse_motion(x, y, 0, 0)
        if self.hover:
            self.play()
        elif self.exit_hover:
            self.window.close()
            arcade.exit()

    def on_key_press(self, symbol, modifiers):
        if symbol in (arcade.key.ENTER, arcade.key.RETURN, arcade.key.SPACE):
            self.play()
        elif symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)

    def play(self):
        self.window.show_view(CutsceneView())

    def on_update(self, dt):
        self.t += min(dt, 1 / 20)
        self.intro = min(1.0, self.intro + dt / 1.1)
        dt = min(dt, 1 / 20)
        self.spawn_acc += dt * 40
        while self.spawn_acc >= 1 and len(self.flames) < 90:
            self.spawn_acc -= 1
            self._spawn_flame()
        for f in self.flames:
            f["life"] += dt
            f["y"] += f["vy"] * dt
            f["x"] += (f["vx"] + math.sin(self.t * 3 + f["ph"]) * 14) * dt
        self.flames = [f for f in self.flames if f["life"] < f["max"]]
        self.bolt_timer -= dt
        if self.bolt_timer <= 0:
            self.bolt_timer = random.uniform(0.35, 1.0)
            for _ in range(random.randint(1, 2)):
                self._spawn_bolt()
        for b in self.bolts:
            b["life"] += dt
        self.bolts = [b for b in self.bolts if b["life"] < b["max"]]

    def _flame_outline(self, scale, lift, phase, n=56):
        """Star-shaped outline hugging Sean's body, with pointed tongues that sweep upward."""
        c, s_ = math.cos(SEAN_AXIS), math.sin(SEAN_AXIS)
        pts = []
        for i in range(n):
            th = math.tau * i / n
            up = max(0.0, math.sin(th + SEAN_AXIS)) ** 1.5          # how much this point faces upward
            tongue = (1 - abs(math.cos(th * 5.5 + self.t * 5.5 + phase))) * (0.55 + 0.45 * math.sin(th * 3 - self.t * 3 + phase))
            m = scale * (1 + 0.04 * math.sin(th * 7 + self.t * 4 + phase))
            lx, ly = SEAN_A * m * math.cos(th), SEAN_B * m * math.sin(th)
            x = MENU_SEAN[0] + lx * c - ly * s_
            y = MENU_SEAN[1] + lx * s_ + ly * c + lift * up * max(tongue, 0.0)
            pts.append((x, y))
        return pts

    def _draw_aura(self):
        """Super Saiyan style aura: layered golden flame, hot core, rising ki sparks and crackling arcs."""
        ctx = self.window.ctx
        ctx.blend_func = ctx.SRC_ALPHA, ctx.ONE
        cx, cy = MENU_SEAN
        pulse = 1 + 0.035 * math.sin(self.t * 3.2) + 0.015 * math.sin(self.t * 8.1)
        intro = min(1.0, self.t / 1.2)

        # soft ground glow under his feet
        for r, a in ((300, 6), (220, 8), (150, 10)):
            arcade.draw_ellipse_filled(300, 95, r * 1.6 * pulse, r * 0.38 * pulse, (255, 190, 60, int(a * intro)))

        # broad halo, then flame layers from outer (deep gold) to inner (white-hot)
        for r, a in ((1.5, 3), (1.34, 4), (1.2, 5)):
            arcade.draw_polygon_filled(self._flame_outline(r * pulse, 40, 0.0), (255, 170, 30, int(a * intro)))
        layers = (
            (1.10, 150, 0.0, (255, 170, 20), 9),
            (0.98, 120, 1.7, (255, 200, 50), 10),
            (0.84, 90, 3.1, (255, 224, 100), 10),
            (0.68, 60, 4.6, (255, 240, 160), 8),
        )
        for scale, lift, ph, col, a in layers:
            pts = self._flame_outline(scale * pulse, lift * pulse, ph)
            arcade.draw_polygon_filled(pts, (*col, int(a * intro)))
            arcade.draw_line_strip(pts + pts[:1], (*col, int(a * 9 * intro)), 3 if scale > 0.9 else 2)

        # glow around the hair
        hx, hy = 560, 585
        for r, a in ((170, 5), (110, 8), (60, 12)):
            arcade.draw_circle_filled(hx, hy, r * pulse, (255, 214, 70, int(a * intro)))

        # rising ki sparks with short streaks
        for f in self.flames:
            u = f["life"] / f["max"]
            fade = math.sin(math.pi * min(1.0, u)) ** 0.8 * intro
            r = f["size"] * (1 - 0.5 * u)
            arcade.draw_line(f["x"], f["y"], f["x"], f["y"] - f["vy"] * 0.12, (255, 214, 90, int(70 * fade)), max(1, r * 0.6))
            arcade.draw_circle_filled(f["x"], f["y"], r * 2.2, (255, 190, 50, int(36 * fade)))
            arcade.draw_circle_filled(f["x"], f["y"], r, (255, 246, 190, int(210 * fade)))

        # lightning arcs
        for b in self.bolts:
            fade = 1 - b["life"] / b["max"]
            arcade.draw_line_strip(b["pts"], (255, 210, 70, int(90 * fade)), 7)
            arcade.draw_line_strip(b["pts"], (255, 252, 220, int(255 * fade)), 2)
        ctx.blend_func = ctx.BLEND_DEFAULT

    def on_draw(self):
        self.clear()
        self.camera.use()
        w = SCREEN_HEIGHT * self.bg.width / self.bg.height      # cover the 16:9 area, centred
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH((SCREEN_WIDTH - w) / 2, 0, w, SCREEN_HEIGHT))
        self._draw_aura()
        ui.draw_gradient(0, 0, SCREEN_WIDTH, 360, (0, 0, 0, 0), (0, 0, 0, 170))

        b = self.btn
        pulse = 1.0 + (0.04 * math.sin(self.t * 5) if self.hover else 0.012 * math.sin(self.t * 2.5))
        top, bot = ((255, 96, 72, 255), (214, 36, 28, 255)) if self.hover else ((240, 62, 46, 255), (190, 26, 20, 255))
        ui.draw_pill(b.x, b.y, b.width, b.height, top, bot, border=(255, 214, 110, 255),
                     glow=(255, 70, 40, 200 if self.hover else 110), scale=pulse, border_w=4)
        self.label.draw()
        e = self.exit_btn
        k = 1.06 if self.exit_hover else 1.0
        arcade.draw_texture_rect(self.exit_hover_tex if self.exit_hover else self.exit_tex,
                                 arcade.rect.XYWH(e.x, e.y, e.width * k, e.height * k))
        self.hint.draw()
        a =int(255 * max(0.0, 1.0 - self.t * 1.6))
        if a > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, a))


class CutsceneView(arcade.View):
    CHARS_PER_SEC = 55

    def __init__(self, at_question=False):
        super().__init__()
        self.camera = _camera()
        self.bg = _background()
        self.reactions = _load_reactions()
        self.mood = dict(IDLE_REACTION)         # character -> reaction currently shown
        self.pop = 0.0                          # 1 -> 0 burst when the speaker changes pose
        self.t = 0.0
        self.index = 0
        self.shown = 0.0
        self.fade = 255.0
        self.leaving = False        # YES chosen: fade out into the game
        self.talk = TalkBlips()     # character talk blips while a line types out
        self.pause = 0.0
        self.choice = 0
        self.bar = arcade.load_texture(os.path.join(IMAGE_DIR, "text_bar.png"))
        bar_w = 1500
        self.bar_s = bar_w / self.bar.width                 # image px -> screen px
        self.bar_rect = arcade.rect.LBWH((SCREEN_WIDTH - bar_w) / 2, 10, bar_w, self.bar.height * self.bar_s)
        s, bl, bb = self.bar_s, self.bar_rect.left, self.bar_rect.bottom
        self.name_txt = arcade.Text("", bl + 210 * s, bb + (self.bar.height - 50) * s, (120, 16, 10), font_size=26,
                                    font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.body_txt = arcade.Text("", bl + 70 * s, bb + (self.bar.height - 100) * s, INK, font_size=31,
                                    font_name=FONT, width=1060 * s, multiline=True, anchor_y="top")
        self.skip_txt = arcade.Text("Esc  skip", SCREEN_WIDTH - 60, SCREEN_HEIGHT - 58, ui.MUTED,
                                    font_size=16, font_name=FONT, anchor_x="right", anchor_y="center")
        self.ask_txt = arcade.Text("Eat at McDonald's?", SCREEN_WIDTH / 2, 775, ui.WHITE,
                                   font_size=64, font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.ask_sub = arcade.Text("Choose wisely - your stomach is watching", SCREEN_WIDTH / 2, 688,
                                   ui.GOLD, font_size=20, font_name=FONT, anchor_x="center", anchor_y="center")
        self.hint_txt = arcade.Text("A / D  or  Arrows  to pick      Enter  or  Click  to confirm      Y  yes    N  no",
                                    SCREEN_WIDTH / 2, 410, ui.MUTED, font_size=16, font_name=FONT,
                                    anchor_x="center", anchor_y="center")
        self.btns = [arcade.rect.XYWH(SCREEN_WIDTH / 2 - 330, 560, 580, 112),
                     arcade.rect.XYWH(SCREEN_WIDTH / 2 + 330, 560, 580, 112)]
        self.btn_txt = [arcade.Text(c, r.x, r.y + 2, ui.WHITE, font_size=30, font_name=FONT_BOLD,
                                    anchor_x="center", anchor_y="center") for c, r in zip(CHOICES, self.btns)]
        if at_question:             # Retry from the game-over screen lands straight on the Yes / No question
            self.index = len(SCRIPT) - 1
        self._set_line()
        if at_question:
            self.shown = len(self.line)
            self.body_txt.text = self.line

    def _set_line(self):
        speaker, line, reaction = SCRIPT[self.index]
        self.mood[speaker] = reaction
        self.pop = 1.0
        self.name_txt.text = speaker
        self.line = line
        self.shown = 0.0
        self.pause = 0.0
        self.talk.start()
        self.body_txt.text = ""

    @property
    def typing(self) -> bool:
        return self.shown < len(self.line)

    @property
    def choosing(self) -> bool:
        """After the last line has been typed out the player must answer Yes / No."""
        return self.index == len(SCRIPT) - 1 and not self.typing and not self.leaving

    def advance(self):
        if self.leaving:
            return
        if self.typing:
            self.shown = len(self.line)
            self.body_txt.text = self.line
        elif self.index + 1 < len(SCRIPT):
            self.index += 1
            self._set_line()

    def confirm(self):
        if self.choice == 0:
            self.leaving = True
        else:
            self.window.show_view(GameOverView())

    def _button_at(self, x, y):
        wx, wy = self.camera.unproject((x, y))[:2]
        for i, b in enumerate(self.btns):
            if b.left <= wx <= b.right and b.bottom <= wy <= b.top:
                return i
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        if self.choosing:
            hit = self._button_at(x, y)
            if hit is not None:
                self.choice = hit

    def on_mouse_press(self, x, y, button, modifiers):
        if self.choosing:
            hit = self._button_at(x, y)
            if hit is not None:
                self.choice = hit
                self.confirm()
        else:
            self.advance()

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE:
            if not self.leaving:          # jump straight to the question
                self.index = len(SCRIPT) - 1
                self._set_line()
                self.shown = len(self.line)
                self.body_txt.text = self.line
        elif self.choosing:
            if symbol in (arcade.key.LEFT, arcade.key.A, arcade.key.UP, arcade.key.W):
                self.choice = 0
            elif symbol in (arcade.key.RIGHT, arcade.key.D, arcade.key.DOWN, arcade.key.S):
                self.choice = 1
            elif symbol == arcade.key.Y:
                self.choice = 0
                self.confirm()
            elif symbol == arcade.key.N:
                self.choice = 1
                self.confirm()
            elif symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN):
                self.confirm()
        elif symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN):
            self.advance()

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.pop = max(0.0, self.pop - dt * 3.5)
        if self.typing:
            if self.pause > 0:                  # short beat after . , ! ?
                self.pause -= dt
            else:
                self.shown = min(len(self.line), self.shown + self.CHARS_PER_SEC * dt)
                self.body_txt.text = self.line[:int(self.shown)]
                self.pause = self.talk.typed(SCRIPT[self.index][0], self.line, self.shown)
        if self.leaving:
            self.fade = min(255.0, self.fade + 400 * dt)
            if self.fade >= 255.0:
                from part1.outside_scene import OutsideScene
                self.window.show_view(OutsideScene())
        else:
            self.fade = max(0.0, self.fade - 300 * dt)

    def _draw_portrait(self, name: str, active: bool):
        cx = PORTRAITS[name][0]
        reaction = self.mood[name]
        tex, w, h = self.reactions[reaction]
        scale = 1.0
        dx = dy = angle = 0.0
        if active:
            kind, k = REACTION_FX[reaction]
            scale = 1.04 + 0.10 * self.pop * math.sin(self.pop * math.pi * 0.5 + 0.4)   # pop on pose change
            if kind == "shake":
                dx = math.sin(self.t * 48) * k * (0.35 + self.pop)
            elif kind == "tremble":
                dx = math.sin(self.t * 62) * k * 0.5
                dy = math.sin(self.t * 47) * k * 0.25
            elif kind == "sway":
                angle = math.sin(self.t * 3.2) * k
            elif kind == "bounce" and self.typing:
                dy = abs(math.sin(self.t * 9)) * k
        w, h = w * scale, h * scale
        shade = 255 if active else 125
        arcade.draw_ellipse_filled(cx, PORTRAIT_BOTTOM + 8, w * 0.62, 40, (0, 0, 0, 120 if active else 70))
        arcade.draw_texture_rect(tex, arcade.rect.LBWH(cx - w / 2 + dx, PORTRAIT_BOTTOM + dy, w, h),
                                 color=arcade.types.Color(shade, shade, shade, 255), angle=angle)

    def _draw_dialogue(self, speaker):
        arcade.draw_texture_rect(self.bar, self.bar_rect)
        self.name_txt.draw()
        self.body_txt.draw()
        # progress dots
        n = len(SCRIPT)
        y = self.bar_rect.bottom + 76 * self.bar_s
        for i in range(n):
            x = self.bar_rect.left + 80 * self.bar_s + i * 26
            if i == self.index:
                arcade.draw_circle_filled(x, y, 8, ui.RED)
            else:
                arcade.draw_circle_filled(x, y, 5, (190, 190, 204) if i > self.index else (120, 124, 150))

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
        ui.draw_gradient(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (10, 12, 30, 150), (10, 12, 30, 40))
        ui.draw_vignette()
        speaker = SCRIPT[self.index][0]
        for name in sorted(PORTRAITS, key=lambda n: n == speaker):     # speaker drawn last, in front
            self._draw_portrait(name, name == speaker)

        self._draw_dialogue(speaker)
        ui.draw_gradient(0, SCREEN_HEIGHT - 110, SCREEN_WIDTH, 110, (0, 0, 0, 150), (0, 0, 0, 0))
        self.skip_txt.draw()

        if self.choosing:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (6, 8, 18, 170))
            self.ask_txt.draw()
            self.ask_sub.draw()
            for i, (b, txt) in enumerate(zip(self.btns, self.btn_txt)):
                picked = i == self.choice
                if i == 0:
                    top, bot = ((255, 96, 72, 255), (214, 36, 28, 255)) if picked else ((200, 52, 40, 255), (150, 28, 24, 255))
                    glow = (255, 70, 40, 190)
                else:
                    top, bot = ((126, 138, 168, 255), (80, 90, 120, 255)) if picked else ((86, 94, 118, 255), (56, 62, 84, 255))
                    glow = (150, 170, 220, 150)
                grow = 1.05 + 0.012 * math.sin(self.t * 6) if picked else 1.0
                ui.draw_pill(b.x, b.y, b.width, b.height, top, bot,
                             border=ui.GOLD + (255,) if picked else (255, 255, 255, 120),
                             glow=glow if picked else None, scale=grow, border_w=4 if picked else 2)
                txt.draw()
            self.hint_txt.draw()

        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))


class GameOverView(arcade.View):
    """Shown when the player answers NO: fades in over 0.5s, offers Main Menu / Retry, and fades back to
    the main menu if neither button is pressed within GAME_OVER_SECONDS."""

    def __init__(self):
        super().__init__()
        self.camera = _camera()
        self.bg = arcade.Texture(Image.open(os.path.join(IMAGE_DIR, "gameover.jpg")).convert("RGBA"))
        self.tex = {name: arcade.Texture(Image.open(os.path.join(IMAGE_DIR, f"{name}.png")).convert("RGBA"))
                    for name in ("main_menubutton", "retrybutton")}
        self.btns = {"menu": arcade.rect.XYWH(SCREEN_WIDTH / 2 - 220, 90, 320, 104),
                     "retry": arcade.rect.XYWH(SCREEN_WIDTH / 2 + 220, 90, 320, 104)}
        self.hover = None
        self.t = 0.0                # time since shown; drives the idle timeout
        self.fade = 255.0
        self.target = None          # "menu" / "retry" once chosen (or timed out): fade out, then switch
        self.player = None
        try:
            snd = arcade.load_sound(os.path.join(ASSET_DIR, "sounds", "Genshin Impact Game over Sound effect.mp3"))
        except Exception:
            snd = None
        self.snd = snd

    def on_show_view(self):
        if self.snd is not None and self.player is None:
            self.player = arcade.play_sound(self.snd, volume=0.8)

    def on_hide_view(self):
        if self.player is not None:
            arcade.stop_sound(self.player)
            self.player = None

    def _button_at(self, x, y):
        wx, wy = self.camera.unproject((x, y))[:2]
        for name, b in self.btns.items():
            if b.left <= wx <= b.right and b.bottom <= wy <= b.top:
                return name
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        self.hover = self._button_at(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        hit = self._button_at(x, y)
        if hit and self.target is None:
            self.target = hit

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)

    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        if self.target is None:
            self.t += dt
            self.fade = max(0.0, self.fade - 255 * dt / GAME_OVER_FADE)
            if self.t >= GAME_OVER_SECONDS:
                self.target = "menu"
        else:
            self.fade = min(255.0, self.fade + 255 * dt / GAME_OVER_FADE)
            if self.fade >= 255.0:
                self.window.show_view(CutsceneView(at_question=True) if self.target == "retry" else MenuView())

    def on_draw(self):
        self.clear()
        self.camera.use()
        arcade.draw_texture_rect(self.bg, arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))
        for name, tex in (("menu", self.tex["main_menubutton"]), ("retry", self.tex["retrybutton"])):
            b = self.btns[name]
            k = 1.06 if self.hover == name else 1.0
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))
