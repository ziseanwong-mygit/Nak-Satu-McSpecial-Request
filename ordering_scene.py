"""
Scene 2 - Ordering and Paying (Josh, storyboard 2).
Sean orders for himself and Jayvee at the counter; the till breaks down; the player picks the
self-order kiosk or the next counter (cash, and a dropped coin); both paths end with the order paid.
Set on the group's drawn counter (assets/gen/backgrounds/bg_counter_back.png): the till is on the left,
the self-order kiosks on the right, and the camera zooms in on whichever screen is in use.

The scene is a queue of steps, e.g. ("say", who, line, pose) or ("order", "pos"). Each step kind has
optional _start_<kind>, _update_<kind>, _draw_<kind> and _click_<kind> methods, found by name.
Run on its own: python ordering_scene.py
"""

import math
import os

import arcade
from PIL import Image, ImageDraw

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
from cutscene import INK
import ui
from ui import FONT, FONT_BOLD

ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")
IMAGE_DIR = os.path.join(ASSET_DIR, "images")
BACKGROUND = os.path.join(ASSET_DIR, "gen", "backgrounds", "bg_counter_back.png")
GEN_CHARACTERS = os.path.join(ASSET_DIR, "gen", "characters")

# the counter on the background, in image pixels (top-left origin): back edge of the top, right end,
# bottom of the front panel. Cut out and drawn again over Xue Xian so he stands behind it.
COUNTER = [(0, 650), (1395, 550), (1398, 600), (1368, 708), (700, 950), (347, 1080), (0, 1080)]


def counter_top_y(x):
    """Screen y of the counter's back edge at x."""
    return SCREEN_HEIGHT - (650 - 100 * x / 1395)


def counter_bottom_y(x):
    """Screen y of the bottom of the counter's front panel at x."""
    return SCREEN_HEIGHT - (708 + 242 * (x - 1368) / (700 - 1368))

SOUNDS = {"click": "click.wav", "register": "cash_register.wav", "step": "footstep.wav",
          "alarm": "order_alarm.wav", "hiss": "order_hiss.wav", "beep": "order_beep.wav",
          "clink": "order_clink.wav", "grind": "machine_malfunction_sound.mp3",
          "coin": "coin_drop_sound.mp3", "crowd": "crowd_background_noise.mp3"}

ORDER_NO = "067"

INTRO = [
    ("say", "Xue Xian", "Welcome to McDonald's! What can I get for you?", "idle"),
    ("say", "Jayvee", "I'm starving. Sean, could you order for me too? Surprise me.", "pockets"),
    ("say", "Sean", "Sure, I've got you. Let's see what's good today.", "crossed"),
    ("say", "Xue Xian", "Go ahead, pick whatever you like on the screen.", "idle"),
    ("zoom", "till"),
    ("order", "pos"),
    ("malfunction",),
    ("zoom", "out"),
    ("say", "Xue Xian", "WHAT did you press?! That machine was fine all morning!", "point"),
    ("say", "Sean", "I only pressed Confirm! I swear!", "worried"),
    ("say", "Jayvee", "Whoa. That wasn't your fault, Sean. It just blew up.", "pockets"),
    ("say", "Xue Xian", "Use the self-order kiosk, or I'll ring you up on the next till. Your pick.", "idle"),
    ("choice",),
]
KIOSK_PATH = [
    ("walk",),
    ("say", "Sean", "Fine. A machine that can't shout at me.", "crossed"),
    ("zoom", "kiosk"),
    ("order", "kiosk"),
    ("zoom", "out"),
    ("say", "Jayvee", "Nice one, Sean. Thanks for sorting mine out too.", "pockets"),
]
COUNTER_PATH = [            # Xue Xian's quote of the till order goes in front of this (see choose)
    ("say", "Sean", "Cash, please. I have exact change somewhere...", "crossed"),
    ("coin",),
]
CAUGHT = ("say", "Sean", "Got it! Nobody saw that. Right?", "lunge")
MISSED = ("say", "Jayvee", "Uh, Sean... everyone is looking at us. Just leave it.", "pockets")
ENDING = [
    ("stamp",),
    ("say", "Xue Xian", f"Order {ORDER_NO}! Find a seat, I'll call you.", "cheer"),
]

MENU = ["Big Mac Meal", "McNuggets 6pc", "Fries", "Coke"]
PRICE = {"Big Mac Meal": 15.95, "McNuggets 6pc": 11.45, "Fries": 5.90, "Coke": 4.50}     # RM
FOOD_IMAGE = {"Big Mac Meal": "bigmac", "McNuggets 6pc": "nuggets", "Fries": "fries", "Coke": "coke"}
MAX_ITEMS = 9
CHOICES = ["SELF-ORDER KIOSK", "NEXT COUNTER"]

# camera targets on the background: centre x, centre y, zoom
ZOOM = {"till": (1150, 560, 2.4), "kiosk": (1850, 555, 2.6), "out": (960, 540, 1.0)}
ZOOM_SECS = 0.7


def add_item(cart, item):
    """Adds one `item` to the cart ({item: quantity}). False (and no change) when the cart is full."""
    if sum(cart.values()) >= MAX_ITEMS:
        return False
    cart[item] = cart.get(item, 0) + 1
    return True


def cart_total(cart):
    return sum(PRICE[item] * n for item, n in cart.items())


def rm(amount):
    return f"RM {amount:.2f}"


def hit(rect, x, y):
    return rect.left <= x <= rect.right and rect.bottom <= y <= rect.top


FLOOR_Y = 115               # coin centre height when it lies on the floor
COIN_SIZE = 110
GRAVITY = 2600.0            # px / s^2


def new_coin():
    """The coin as it slips out of Sean's hand."""
    return {"x": 690.0, "y": 430.0, "vx": 260.0, "vy": 0.0, "angle": 0.0, "t": 0.0}


def coin_step(c, dt):
    """Moves the coin one tick: falls, bounces (keeping 55% of its speed), then rolls to a stop.
    Returns True on the tick it hits the floor."""
    c["t"] += dt
    c["x"] += c["vx"] * dt
    if c["y"] <= FLOOR_Y and c["vy"] == 0:                     # rolling
        c["vx"] *= 0.88 ** dt                                  # loses 12% of its speed per second
        c["angle"] += math.degrees(c["vx"] * dt / (COIN_SIZE / 2))
        return False
    c["vy"] -= GRAVITY * dt
    c["y"] += c["vy"] * dt
    if c["y"] > FLOOR_Y:
        return False
    c["y"] = FLOOR_Y
    c["vy"] = -c["vy"] * 0.55
    if c["vy"] < 120:                                          # too weak to bounce again: start rolling
        c["vy"] = 0.0
    return True


# the cast: centre x, image prefix, first pose, scale, top of the head (y). Every pose of a character is
# drawn at the same scale with the head at the same height, so heads keep their size between poses.
# Xue Xian stands behind the counter; Sean and Jayvee stand on the floor in front of it.
CAST = {"Xue Xian": (1030, "xuexian", "idle", 0.743, 730),
        "Jayvee": (300, "jayvee", "pockets", 1.1, 717),
        "Sean": (640, "sean", "crossed", 0.864, 740)}
SEAN_FEET_Y = 740 - 810 * 0.864        # where sean_crossed's feet land; the walk frames share this floor line
WALK_SCALE = 0.854                     # Sean's drawn walk frames at the same size as his poses
WALK_SPEED = 420                       # px / s
KIOSK_X = 1580                         # where Sean stops, right next to the kiosks
CHARS_PER_SEC = 55


class OrderingScene(arcade.View):
    def __init__(self):
        super().__init__()
        self.camera = arcade.Camera2D(
            projection=arcade.types.LRBT(-SCREEN_WIDTH / 2, SCREEN_WIDTH / 2, -SCREEN_HEIGHT / 2, SCREEN_HEIGHT / 2),
            position=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
        )
        self.bg = arcade.load_texture(BACKGROUND)
        art = Image.open(BACKGROUND).convert("RGBA")
        mask = Image.new("L", art.size, 0)
        ImageDraw.Draw(mask).polygon(COUNTER, fill=255)
        art.putalpha(mask)
        self.counter_front = arcade.Texture(art)            # only the counter, drawn again over Xue Xian
        self.view = list(ZOOM["out"])       # where the background camera looks: centre x, centre y, zoom
        self.zoom_from = self.zoom_to = self.view
        self.at_kiosk = False
        self.poses = {}                                     # (prefix, pose) -> texture, loaded on first use
        self.pose = {who: c[2] for who, c in CAST.items()}  # current pose of each character
        self.cast_x = {who: c[0] for who, c in CAST.items()}
        self.speaker = None
        self.walk_frames = [arcade.load_texture(os.path.join(GEN_CHARACTERS, f"sean_walk_{f}.png")) for f in "ab"]
        self.walking = False

        self.sounds, self.loops = {}, {}
        for key, file in SOUNDS.items():
            try:
                self.sounds[key] = arcade.load_sound(os.path.join(ASSET_DIR, "sounds", file))
            except Exception:
                pass

        # dialogue box: same art and layout as scene 1 (cutscene.py)
        self.bar = arcade.load_texture(os.path.join(IMAGE_DIR, "text_bar.png"))
        bar_w = 1500
        s = bar_w / self.bar.width
        self.bar_rect = arcade.rect.LBWH((SCREEN_WIDTH - bar_w) / 2, 10, bar_w, self.bar.height * s)
        bl, bb = self.bar_rect.left, self.bar_rect.bottom
        self.name_txt = arcade.Text("", bl + 210 * s, bb + (self.bar.height - 50) * s, (120, 16, 10), font_size=26,
                                    font_name=FONT_BOLD, anchor_x="center", anchor_y="center")
        self.body_txt = arcade.Text("", bl + 70 * s, bb + (self.bar.height - 100) * s, INK, font_size=31,
                                    font_name=FONT, width=int(1060 * s), multiline=True, anchor_y="top")
        self.end_txt = arcade.Text("Order placed!  (next: finding a seat)", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2,
                                   ui.WHITE, font_size=30, font_name=FONT_BOLD, anchor_x="center", anchor_y="center")

        # order screen: 1200x800 panel; sidebar, 2x2 menu tiles, then the cart, total and buttons on the right
        self.panel = arcade.rect.LBWH(360, 140, 1200, 800)
        self.tiles = {item: arcade.rect.XYWH(735 + (i % 2) * 290, 640 - (i // 2) * 285, 270, 260)
                      for i, item in enumerate(MENU)}
        self.confirm = arcade.rect.XYWH(1360, 300, 320, 90)
        self.start_over = arcade.rect.XYWH(1360, 195, 320, 64)
        self.food = {item: arcade.load_texture(os.path.join(IMAGE_DIR, f"order_food_{f}.png"))
                     for item, f in FOOD_IMAGE.items()}
        self.cart = {}
        self.till_total = 0.0       # what was keyed in on the till before it broke
        self.order_style = "pos"
        self.tile_fx = None         # (item, time tapped, added?) drives the pop / shake
        self.txt = {}               # reusable arcade.Text objects, keyed by name

        self.choices = [arcade.rect.XYWH(SCREEN_WIDTH / 2 - 330, 560, 580, 112),
                        arcade.rect.XYWH(SCREEN_WIDTH / 2 + 330, 560, 580, 112)]
        self.pick = 0

        self.coin_tex = arcade.load_texture(os.path.join(IMAGE_DIR, "order_coin.png"))
        self.coin = new_coin()
        self.caught = False
        self.first_bounce = None    # step time of the coin's first bounce

        self.t = 0.0
        self.t_step = 0.0           # time since the current step started
        self.fade = 255.0           # black overlay; fades in on start, out at the end
        self.done = False
        self.shown = 0.0
        self.queue = list(INTRO)
        self.next_step()

    # ------------------------------------------------------------------ steps
    def next_step(self):
        self.step = self.queue.pop(0) if self.queue else ("end",)
        self.kind = self.step[0]
        self.t_step = 0.0
        start = getattr(self, "_start_" + self.kind, None)
        if start:
            start()

    def _start_say(self):
        _, who, line, pose = self.step
        self.speaker = who
        self.pose[who] = pose
        self.shown = 0.0
        self.name_txt.text = who
        self.body_txt.text = ""

    def _update_say(self, dt):
        line = self.step[2]
        self.shown = min(len(line), self.shown + CHARS_PER_SEC * dt)
        self.body_txt.text = line[:int(self.shown)]

    def advance(self):
        """Space / Enter / click on a line: finish typing it, or move to the next step."""
        if self.kind != "say":
            return
        if self.shown < len(self.step[2]):
            self.shown = len(self.step[2])
            self.body_txt.text = self.step[2]
        else:
            self.next_step()

    def _start_zoom(self):
        self.zoom_from, self.zoom_to = list(self.view), ZOOM[self.step[1]]

    def _update_zoom(self, dt):
        f = ui.ease_out(self.t_step / ZOOM_SECS)
        self.view = [a + (b - a) * f for a, b in zip(self.zoom_from, self.zoom_to)]
        if self.t_step >= ZOOM_SECS:
            self.view = list(self.zoom_to)
            self.next_step()

    def _start_order(self):
        self.order_style = self.step[1]
        self.cart = {}
        self.tile_fx = None

    def _click_order(self, wx, wy):
        if hit(self.confirm, wx, wy):
            if self.cart:
                self.play("click", 0.6)
                if self.order_style == "pos":
                    self.till_total = cart_total(self.cart)
                self.next_step()
        elif hit(self.start_over, wx, wy):
            self.play("click", 0.6, speed=0.8)
            self.cart = {}
        else:
            for item, rect in self.tiles.items():
                if hit(rect, wx, wy):
                    added = add_item(self.cart, item)
                    self.play("click", 0.6, speed=1.0 if added else 0.6)
                    self.tile_fx = (item, self.t, added)

    def _update_malfunction(self, dt):
        if self.t_step >= 1.0:          # shortcut: Phase 1 stand-in, Phase 2 adds the 5 s breakdown
            self.next_step()

    def _click_choice(self, wx, wy):
        for i, rect in enumerate(self.choices):
            if hit(rect, wx, wy):
                self.choose(i)

    def choose(self, i):
        self.pick = i
        if i == 0:
            path = KIOSK_PATH
        else:
            quote = ("say", "Xue Xian", f"Next till. Same order? That comes to {rm(self.till_total)}.", "idle")
            path = [quote] + COUNTER_PATH
        self.queue += path + ENDING
        self.next_step()

    def _start_walk(self):
        self.at_kiosk = True
        self.walking = True

    def _update_walk(self, dt):
        """Sean walks across the restaurant floor to the self-order kiosks, two drawn frames in turn."""
        before = self._walk_frame()
        self.cast_x["Sean"] = min(KIOSK_X, self.cast_x["Sean"] + WALK_SPEED * dt)
        if self._walk_frame() != before:
            self.play("step", 0.18)             # a foot lands each time the frame changes
        if self.cast_x["Sean"] >= KIOSK_X:
            self.walking = False
            self.next_step()

    def _walk_frame(self):
        return int(self.t_step * 6.5) % 2

    def _start_coin(self):
        self.coin = new_coin()
        self.caught = False
        self.first_bounce = None

    def _update_coin(self, dt):
        if coin_step(self.coin, dt) and self.first_bounce is None:
            self.first_bounce = self.t_step
        settled = self.first_bounce is not None and self.t_step - self.first_bounce >= 6.0
        if settled or self.coin["x"] > SCREEN_WIDTH + 50:
            self._end_coin()

    def _click_coin(self, wx, wy):
        if math.hypot(wx - self.coin["x"], wy - self.coin["y"]) <= 80:
            self.caught = True
            self._end_coin()

    def _end_coin(self):
        self.queue.insert(0, CAUGHT if self.caught else MISSED)
        self.next_step()

    def _update_stamp(self, dt):
        if self.t_step >= 1.5:
            self.next_step()

    def _update_end(self, dt):
        self.fade = min(255.0, self.fade + 400 * dt)
        if self.fade >= 255.0:
            # handoff: replace with self.window.show_view(<next scene>()) when the scenes are joined
            self.done = True

    # ------------------------------------------------------------------ sound
    def play(self, key, volume, loop=False, speed=1.0):
        if key not in self.sounds:
            return
        try:
            player = arcade.play_sound(self.sounds[key], volume=volume, loop=loop, speed=speed)
        except Exception:
            return
        if loop and player is not None:
            self.loops[key] = player

    def stop(self, key):
        player = self.loops.pop(key, None)
        if player is not None:
            arcade.stop_sound(player)

    def on_hide_view(self):
        for key in list(self.loops):
            self.stop(key)

    # ------------------------------------------------------------------ input
    def click(self, wx, wy):
        if self.kind == "say":
            self.advance()
        else:
            handler = getattr(self, "_click_" + self.kind, None)
            if handler:
                handler(wx, wy)

    def on_mouse_press(self, x, y, button, modifiers):
        self.click(*self.camera.unproject((x, y))[:2])

    def on_mouse_motion(self, x, y, dx, dy):
        if self.kind == "choice":
            wx, wy = self.camera.unproject((x, y))[:2]
            for i, rect in enumerate(self.choices):
                if hit(rect, wx, wy):
                    self.pick = i

    def on_key_press(self, symbol, modifiers):
        confirm_keys = (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN)
        if symbol == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
        elif symbol == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
        elif self.kind == "choice":
            if symbol in (arcade.key.LEFT, arcade.key.A):
                self.pick = 0
            elif symbol in (arcade.key.RIGHT, arcade.key.D):
                self.pick = 1
            elif symbol in confirm_keys:
                self.choose(self.pick)
        elif symbol in confirm_keys:
            self.advance()

    # ----------------------------------------------------------------- update
    def on_update(self, dt):
        dt = min(dt, 1 / 20)
        self.t += dt
        self.t_step += dt
        if self.kind != "end":
            self.fade = max(0.0, self.fade - 300 * dt)
        update = getattr(self, "_update_" + self.kind, None)
        if update:
            update(dt)

    # ------------------------------------------------------------------- draw
    def _portrait(self, who):
        prefix = CAST[who][1]
        key = (prefix, self.pose[who])
        if key not in self.poses:
            self.poses[key] = arcade.load_texture(os.path.join(IMAGE_DIR, f"{prefix}_{key[1]}.png"))
        return self.poses[key]

    def cast_rect(self, who):
        """Where a character's current pose sits in the restaurant (before the camera zoom)."""
        scale, top = CAST[who][3], CAST[who][4]
        tex = self._portrait(who)
        w, h = tex.width * scale, tex.height * scale
        return arcade.rect.LBWH(self.cast_x[who] - w / 2, top - h, w, h)

    def cast_on_screen(self):
        """Who is drawn, back to front: Xue Xian behind the counter, then the speaker in front of the other."""
        front = sorted(("Jayvee", "Sean"), key=lambda w: w == self.speaker)
        return ["Xue Xian"] + front

    def _screen(self, r):
        """Maps a rect in the restaurant to the screen through the zoomable camera, kept inside the picture."""
        cx, cy, z = self.view
        hw, hh = SCREEN_WIDTH / 2 / z, SCREEN_HEIGHT / 2 / z
        cx = min(max(cx, hw), SCREEN_WIDTH - hw)
        cy = min(max(cy, hh), SCREEN_HEIGHT - hh)
        return arcade.rect.LBWH(SCREEN_WIDTH / 2 + (r.left - cx) * z, SCREEN_HEIGHT / 2 + (r.bottom - cy) * z,
                                r.width * z, r.height * z)

    def sean_frame(self):
        """Sean's drawn walk frame while he walks or stands at the kiosk (turned towards it), else None."""
        if self.walking:
            return self.walk_frames[self._walk_frame()]
        if self.at_kiosk:
            return self.walk_frames[1]          # feet together, turned to his right: facing the kiosk
        return None

    def _draw_character(self, who):
        dim = self.kind == "say" and who != self.speaker               # the speaker stands out in dialogue
        shade = arcade.types.Color(125, 125, 125, 255) if dim else arcade.color.WHITE
        frame = self.sean_frame() if who == "Sean" else None
        if frame:
            s, x = WALK_SCALE, self.cast_x["Sean"]
            r = arcade.rect.LBWH(x - 296 * s, SEAN_FEET_Y - (946 - 922) * s, 592 * s, 946 * s)  # feet at (296, 922)
            arcade.draw_texture_rect(frame, self._screen(r), color=shade)
            return
        r = self.cast_rect(who)
        if self.pose[who] == "worried" and who == self.speaker:        # tremble, as scene 1 does
            r = r.move(math.sin(self.t * 62) * 2.5, math.sin(self.t * 47) * 1.25)
        arcade.draw_texture_rect(self._portrait(who), self._screen(r), color=shade)

    def on_draw(self):
        self.clear()
        self.camera.use()
        whole = arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
        arcade.draw_texture_rect(self.bg, self._screen(whole))
        cast = self.cast_on_screen()
        self._draw_character(cast[0])                                   # Xue Xian behind the counter...
        arcade.draw_texture_rect(self.counter_front, self._screen(whole))  # ...hidden from the waist down
        ui.draw_gradient(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (10, 12, 30, 110), (10, 12, 30, 20))
        ui.draw_vignette()
        for who in cast[1:]:
            self._draw_character(who)
        draw = getattr(self, "_draw_" + self.kind, None)
        if draw:
            draw()
        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))
        if self.done:
            self.end_txt.draw()

    def _draw_say(self):
        arcade.draw_texture_rect(self.bar, self.bar_rect)
        self.name_txt.draw()
        self.body_txt.draw()

    def _text(self, key, text, x, y, color, size, bold=False, anchor_x="center"):
        """Draws text through one cached arcade.Text per key (making a new Text every frame is slow)."""
        t = self.txt.get(key)
        if t is None:
            t = self.txt[key] = arcade.Text(text, x, y, color, font_size=size, font_name=FONT_BOLD if bold else FONT,
                                            bold=bold, anchor_x=anchor_x, anchor_y="center")
        t.text, t.x, t.y, t.color = text, x, y, color
        t.draw()

    def _draw_order(self):
        """The till's customer screen (dark) or the self-order kiosk (white and gold, like the real ones)."""
        kiosk = self.order_style == "kiosk"
        ink = INK if kiosk else ui.WHITE
        accent = (200, 135, 0) if kiosk else ui.RED          # darker gold stays readable on white
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (6, 8, 18, 170))
        p = self.panel
        if kiosk:
            ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(255, 255, 255, 250), bottom=(244, 238, 228, 250))
        else:
            ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(30, 36, 60, 250), bottom=(14, 18, 32, 250),
                          border=(255, 255, 255, 50), border_w=2)

        # sidebar: logo and categories on the kiosk, till details on the counter screen
        side = (238, 236, 232) if kiosk else (22, 26, 44)
        arcade.draw_lbwh_rectangle_filled(p.left + 12, p.bottom + 12, 196, p.height - 24, side)
        self._text("logo", "M", p.left + 110, p.top - 90, ui.GOLD, 84, bold=True)
        labels = ["Home", "Meals", "Sides", "Drinks", "Desserts"] if kiosk else ["Till 1", "Eat-in", "Staff: Xue Xian"]
        for i, label in enumerate(labels):
            y = p.top - 210 - i * 64
            if kiosk and label == "Meals":
                arcade.draw_lbwh_rectangle_filled(p.left + 12, y - 26, 8, 52, ui.GOLD)
            self._text("side" + label, label, p.left + 40, y, ink if kiosk else ui.MUTED, 19, bold=label == "Meals",
                       anchor_x="left")

        self._text("title", "What would you like today?" if kiosk else "Customer Screen",
                   p.left + 240, p.top - 55, ink, 30, bold=True, anchor_x="left")
        arcade.draw_lbwh_rectangle_filled(p.left + 240, p.top - 92, 120, 6, accent)

        for item, r in self.tiles.items():
            k, dx = 1.0, 0.0
            if self.tile_fx and self.tile_fx[0] == item:
                age = self.t - self.tile_fx[1]
                if self.tile_fx[2] and age < 0.15:
                    k = 1.0 + 0.08 * math.sin(age / 0.15 * math.pi)          # pop when added
                elif not self.tile_fx[2] and age < 0.25:
                    dx = math.sin(age * 60) * 10 * (1 - age / 0.25)        # shake when the cart is full
            w, h = r.width * k, r.height * k
            if kiosk:
                ui.draw_panel(r.x - w / 2 + dx, r.y - h / 2, w, h, radius=18, top=(255, 255, 255, 255),
                              bottom=(250, 246, 238, 255), border=(230, 210, 160, 255), border_w=2, pad=14)
            else:
                ui.draw_panel(r.x - w / 2 + dx, r.y - h / 2, w, h, radius=18, top=(52, 60, 96, 255),
                              bottom=(36, 42, 70, 255), border=(255, 255, 255, 40), border_w=2, pad=14)
            tex = self.food[item]
            s = min(190 / tex.width, 130 / tex.height) * k                # fit a 190x130 box above the name
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(r.x + dx, r.y + 35, tex.width * s, tex.height * s))
            self._text("tile" + item, item, r.x + dx, r.y - 68, ink, 20, bold=True)
            self._text("price" + item, rm(PRICE[item]), r.x + dx, r.y - 100, accent, 18, bold=True)
            n = self.cart.get(item, 0)
            if n:                                                          # quantity badge
                arcade.draw_circle_filled(r.right - 22 + dx, r.top - 22, 20, ui.RED)
                self._text("qty" + item, str(n), r.right - 22 + dx, r.top - 21, ui.WHITE, 18, bold=True)

        # cart and total
        x, right = p.right - 375, p.right - 30
        self._text("list", "YOUR ORDER", x, p.top - 70, accent, 18, bold=True, anchor_x="left")
        if not self.cart:
            self._text("empty", "Tap food to add it", x, p.top - 125, ui.MUTED if not kiosk else (150, 150, 160), 19,
                       anchor_x="left")
        for i, (item, n) in enumerate(self.cart.items()):
            y = p.top - 125 - i * 50
            self._text(f"row{i}", f"{n} x {item}", x, y, ink, 18, anchor_x="left")
            self._text(f"rowp{i}", rm(PRICE[item] * n), right, y, ink, 18, anchor_x="right")
        arcade.draw_line(x, 440, right, 440, (200, 200, 210) if kiosk else (255, 255, 255, 60), 2)
        self._text("total_l", "Total", x, 400, ink, 24, bold=True, anchor_x="left")
        self._text("total", rm(cart_total(self.cart)), right, 400, ink, 24, bold=True, anchor_x="right")

        ready = bool(self.cart)
        b = self.confirm
        top, bot = ((255, 214, 90, 255), (240, 180, 20, 255)) if kiosk else ((255, 96, 72, 255), (214, 36, 28, 255))
        if not ready:
            top, bot = (150, 154, 168, 255), (110, 114, 130, 255)
        ui.draw_pill(b.x, b.y, b.width, b.height, top, bot, border=(255, 255, 255, 120), border_w=2)
        self._text("btn", "PAY" if kiosk else "CONFIRM", b.x, b.y + 2, INK if kiosk and ready else ui.WHITE, 26, bold=True)
        b = self.start_over
        ui.draw_pill(b.x, b.y, b.width, b.height, (255, 255, 255, 30) if not kiosk else (255, 255, 255, 255),
                     (255, 255, 255, 10) if not kiosk else (240, 240, 240, 255), border=(160, 164, 180, 255), border_w=2)
        self._text("start_over", "Start Over", b.x, b.y + 1, ink, 19)

    _draw_malfunction = _draw_order

    def _draw_coin(self):
        c = self.coin
        r = self._screen(arcade.rect.XYWH(c["x"], c["y"], COIN_SIZE, COIN_SIZE))
        arcade.draw_texture_rect(self.coin_tex, r, angle=c["angle"])
        self._text("coin_hint", "Click the coin to catch it!", SCREEN_WIDTH / 2, 960, ui.GOLD, 26, bold=True)

    def _draw_stamp(self):
        self._text("stamp", f"ORDER {ORDER_NO}", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, ui.GOLD, 96, bold=True)

    def _draw_choice(self):
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (6, 8, 18, 170))
        self._text("ask", "Where to now?", SCREEN_WIDTH / 2, 775, ui.WHITE, 64, bold=True)
        self._text("ask_sub", "The till is broken. Pick another way to order.", SCREEN_WIDTH / 2, 688, ui.GOLD, 20)
        for i, (b, label) in enumerate(zip(self.choices, CHOICES)):
            picked = i == self.pick
            top, bot = ((255, 96, 72, 255), (214, 36, 28, 255)) if picked else ((86, 94, 118, 255), (56, 62, 84, 255))
            grow = 1.05 + 0.012 * math.sin(self.t * 6) if picked else 1.0
            ui.draw_pill(b.x, b.y, b.width, b.height, top, bot,
                         border=ui.GOLD + (255,) if picked else (255, 255, 255, 120),
                         glow=(255, 70, 40, 190) if picked else None, scale=grow, border_w=4 if picked else 2)
            self._text("choice" + label, label, b.x, b.y + 2, ui.WHITE, 30, bold=True)
        self._text("hint", "A / D  or  Arrows  to pick      Enter  or  Click  to confirm",
                   SCREEN_WIDTH / 2, 410, ui.MUTED, 16)


if __name__ == "__main__":
    from constants import SCREEN_TITLE
    from main import GameWindow
    GameWindow(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, fullscreen=True).show_view(OrderingScene())
    arcade.run()
