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
import random
import sys

import pyglet

# Same audio driver as the group's main.py, chosen BEFORE arcade is imported: run on its own, this file would
# otherwise end up on XAudio2, where the talk blips are silent on Josh's laptop.
if sys.platform == "win32":
    pyglet.options["audio"] = ("directsound", "xaudio2", "openal", "silent")

import arcade  # noqa: E402
from PIL import Image, ImageDraw

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
from cutscene import INK #reuse text colour from scene 1
from talk_blips import TalkBlips
import ui
from ui import FONT, FONT_BOLD

ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")
IMAGE_DIR = os.path.join(ASSET_DIR, "images")
BACKGROUND = os.path.join(ASSET_DIR, "gen", "backgrounds", "bg_counter_back.png")
GEN_CHARACTERS = os.path.join(ASSET_DIR, "gen", "characters")

# the counter on the background, in image pixels (top-left origin): back edge of the top, right end,
# bottom of the front panel. Cut out and drawn again over Xue Xian so he stands behind it.
COUNTER = [(0, 650), (1395, 550), (1398, 600), (1368, 708), (700, 950), (347, 1080), (0, 1080)]

#convert img from top left to bottom left coordinates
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
# Playback volume per sound, set from each file's measured loudness (loudest 0.5 s, dBFS) so it lands on a
# chosen level: crowd as a quiet bed about 10 dB under everything; clicks and beeps soft; the alarm under the
# grinding instead of drowning it; the coin and the steam hiss as the loudest moments.
#   sound      measured  ->  played at
VOLUME = {"crowd": 0.25,     # -20.4  ->  -32
          "step": 0.55,      # -24.8  ->  -30
          "click": 0.57,     # -20.1  ->  -25
          "beep": 0.17,      #  -9.7  ->  -25
          "register": 0.57,  # -17.2  ->  -22
          "clink": 0.52,     # -18.3  ->  -24 (first bounce; each later bounce is softer)
          "alarm": 0.11,     #  -8.0  ->  -27, under the grinding
          "grind": 1.0,      # -23.3  ->  -23 (the recording builds up by itself)
          "coin": 1.0,       # -21.9  ->  -22
          "hiss": 0.72}      # -15.1  ->  -18, the breakdown's climax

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
    ("scare",),                 # "Touch to start" -> it glitches like the till -> it was only loading
    ("zoom", "out"),
    ("say", "Sean", "N-not again!? ...Oh. It was just loading.", "worried"),
    ("say", "Jayvee", "Hahaha! You should have seen your face, Sean.", "pockets"),
    ("zoom", "kiosk"),
    ("dinein",),                # Eat In / Take Away, like a real kiosk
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

SECTIONS = {"Burgers": ["Big Mac Meal", "Quarter Pounder Meal", "Chicken Wrap"],
            "Sides": ["Fries", "McNuggets 6pc"],
            "Drinks": ["Coke", "Sprite", "Fanta"],
            "Desserts": ["McFlurry Oreo"]}
PRICE = {"Big Mac Meal": 15.95, "Quarter Pounder Meal": 16.45, "Chicken Wrap": 9.95, "Fries": 5.90,   # RM
         "McNuggets 6pc": 11.45, "Coke": 4.50, "Sprite": 4.50, "Fanta": 4.50, "McFlurry Oreo": 6.50}
FOOD_IMAGE = {"Big Mac Meal": "bigmac", "Quarter Pounder Meal": "qp", "Chicken Wrap": "wrap", "Fries": "fries",
              "McNuggets 6pc": "nuggets", "Coke": "coke", "Sprite": "sprite", "Fanta": "fanta",
              "McFlurry Oreo": "flurry"}
MAX_ITEMS = 9
CART_ROW = 34               # px between cart lines: all 9 fit above the total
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

#for final price
def cart_total(cart):
    return sum(PRICE[item] * n for item, n in cart.items())

#money format
def rm(amount):
    return f"RM {amount:.2f}"

#if the user click on the object
def hit(rect, x, y):
    return rect.left <= x <= rect.right and rect.bottom <= y <= rect.top

#floor position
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

# particle presets: speed range (px/s), launch direction and spread (degrees), gravity (px/s^2, negative
# floats upward), life range (s), size range (px), colours
PARTICLES = {
    "smoke": dict(speed=(40, 110), dir=90, spread=40, g=-30, life=(1.2, 2.2), size=(18, 34),
                  colors=[(120, 120, 128), (90, 90, 98), (150, 150, 156)]),
    "spark": dict(speed=(250, 650), dir=90, spread=180, g=1400, life=(0.3, 0.7), size=(2, 4),
                  colors=[(255, 230, 120), (255, 170, 40), (255, 255, 220)]),
    "sparkle": dict(speed=(80, 260), dir=90, spread=80, g=600, life=(0.4, 0.8), size=(3, 6),
                    colors=[(255, 236, 150), (255, 255, 255)]),
    "confetti": dict(speed=(300, 800), dir=90, spread=70, g=900, life=(1.6, 2.6), size=(8, 14),
                     colors=[ui.RED, ui.GOLD, (60, 170, 255), (70, 200, 110), (255, 255, 255)]),
}
MAX_PARTICLES = 200
GLITCH = [(255, 0, 80, 120), (0, 255, 200, 110), (255, 255, 255, 90), (80, 120, 255, 120)]
MALFUNCTION_SECS = 5.0
PAY_PROCESS = 0.9           # kiosk payment: "processing" spinner, then approved (tick, burst, receipt prints)
PAY_SECS = 2.2              # ...and the screen closes
PAY_ICON = (880, 520)       # centre of the spinner / tick, over the menu tiles
SCARE_POWER = 0.4           # kiosk wake-up: after the tap the screen powers on (a line opening out)...
SCARE_GLITCH = 1.0          # ...then glitches like the till did...
SCARE_LOAD = 0.9            # ...then shows "Loading..." before it turns out fine
PROMO = ["Big Mac Meal", "McFlurry Oreo", "Fries"]      # the sleeping kiosk's looping promo slides
PROMO_SECS = 2.5            # per slide
CARD_HOME = (740, 430)      # where the bank card waits; drag it onto the reader to pay
READER = (1030, 500)        # card reader centre
STAMP_TILT = 8              # degrees; arcade.Text turns the other way round, so the text uses -STAMP_TILT


def seans_scene():
    """The next scene: Sean's part (finding a seat, then the kitchen), which later hands on to Jayvee's."""
    from part3.entry import Part3Start      # imported here so this file still loads without part3
    return Part3Start()


class OrderingScene(arcade.View):
    def __init__(self, next_view=seans_scene):
        """next_view: makes the view shown when the order is done; None stays on an end card (self-check)."""
        super().__init__()
        self.next_view = next_view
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
        self.talk = TalkBlips()     # talk blips, shared with the other scenes' dialogue boxes
        for who in CAST:
            self.talk.bank(who)     # load now, not on the first line
        self.pause = 0.0            # punctuation pause left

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

        # order screen: 1200x800 panel; section tabs on the left, 2x2 menu tiles, then the cart, total and
        # the Pay Now / Restart buttons on the right
        self.panel = arcade.rect.LBWH(360, 140, 1200, 800)
        self.tabs = {name: arcade.rect.LBWH(372, 700 - i * 70, 196, 60) for i, name in enumerate(SECTIONS)}
        self.section = next(iter(SECTIONS))
        self.tiles = self._layout_tiles()
        self.confirm = arcade.rect.XYWH(1360, 300, 320, 84)          # Pay Now picture is 451x118
        self.start_over = arcade.rect.XYWH(1360, 192, 200, 78)       # Restart picture is 450x175
        self.btn = {b: arcade.load_texture(os.path.join(IMAGE_DIR, f"order_btn_{b}.png")) for b in ("pay", "restart")}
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
        self.bounces = 0
        self.alert_t = None         # when the coin first clanged: everyone looks ("!") and CLANG! pops up
        self.clang_x = 0.0
        self.clang_txt = arcade.Text("CLANG!", 0, 0, ui.GOLD, font_size=60, font_name=FONT_BOLD, bold=True,
                                     anchor_x="center", anchor_y="center", rotation=-10)

        # effects
        self.parts = []             # particles, in screen space
        self.shake = 0.0            # camera shake, px; decays on its own
        self.flash = 0.0            # white flash alpha; decays on its own
        self.fired = set()          # one-off events already triggered in the current step
        self.spawn = 0.0            # smoke owed this frame (fractional)
        self.panel_t0 = 0.0         # when the order panel started zooming in
        self.ripples = []           # (x, y, time) tap rings on the order screen
        self.flyers = []            # (item, x0, y0, x1, y1, time): food pictures flying from a tile into the cart
        self.shown_total = 0.0      # the total as displayed: rolls towards the real total like a till display
        self.total_flash = 0.0      # seconds of gold flash left after the total changed
        self.paying = None          # time the card was tapped on the kiosk; processing, approval, receipt follow
        self.card_wait = False      # kiosk Pay pressed: waiting for the card to be dragged onto the reader
        self.dragging = False
        self.card = arcade.rect.XYWH(*CARD_HOME, 210, 132)
        self.reader = arcade.rect.XYWH(*READER, 170, 250)
        self.card_back = None       # (x, y, time) the card springs home from after a miss
        self.scare_t = None         # time of the tap on the kiosk's "Touch to start"
        self.dine, self.dine_t = None, None     # "in" / "out", and when it was picked
        self.dine_btns = [arcade.rect.XYWH(SCREEN_WIDTH / 2 - 250, 500, 400, 380),
                          arcade.rect.XYWH(SCREEN_WIDTH / 2 + 250, 500, 400, 380)]
        self.stamp_txt = arcade.Text(f"ORDER {ORDER_NO}", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, ui.WHITE,
                                     font_size=80, font_name=FONT_BOLD, bold=True, anchor_x="center",
                                     anchor_y="center", rotation=-STAMP_TILT)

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
        self.fired = set()
        start = getattr(self, "_start_" + self.kind, None)
        if start:
            start()

    def once(self, event):
        """True the first time `event` is asked for in the current step, so timed effects fire once."""
        if event in self.fired:
            return False
        self.fired.add(event)
        return True

    def emit(self, kind, x, y, n):
        """Launches up to n particles of a preset from (x, y), never more than MAX_PARTICLES alive."""
        p = PARTICLES[kind]
        for _ in range(max(0, min(n, MAX_PARTICLES - len(self.parts)))):
            a = math.radians(p["dir"] + random.uniform(-p["spread"], p["spread"]))
            v = random.uniform(*p["speed"])
            self.parts.append({"kind": kind, "x": x, "y": y, "vx": v * math.cos(a), "vy": v * math.sin(a),
                               "age": 0.0, "life": random.uniform(*p["life"]), "size": random.uniform(*p["size"]),
                               "color": random.choice(p["colors"]), "spin": random.uniform(0, 360)})

    def _update_particles(self, dt):
        for q in self.parts:
            q["age"] += dt
            q["vy"] -= PARTICLES[q["kind"]]["g"] * dt
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
        self.parts = [q for q in self.parts if q["age"] < q["life"]]

    def _start_say(self):
        _, who, line, pose = self.step
        self.speaker = who
        self.pose[who] = pose
        self.shown = 0.0
        self.pause = 0.0
        self.talk.start()
        self.name_txt.text = who
        self.body_txt.text = ""

    def _update_say(self, dt):
        """Typewriter with talk blips and short pauses after punctuation."""
        line = self.step[2]
        if self.shown >= len(line):
            return
        if self.pause > 0:
            self.pause -= dt
            return
        self.shown = min(len(line), self.shown + CHARS_PER_SEC * dt)
        self.pause = self.talk.typed(self.step[1], line, self.shown, on_blip=self.play_blip)
        self.body_txt.text = line[:int(self.shown)]

    def play_blip(self, who):
        self.talk.play(who)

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

    def _layout_tiles(self):
        """The current section's items in the 2x2 grid."""
        return {item: arcade.rect.XYWH(735 + (i % 2) * 290, 640 - (i // 2) * 285, 270, 260)
                for i, item in enumerate(SECTIONS[self.section])}

    def _start_order(self):
        self.order_style = self.step[1]
        self.section = next(iter(SECTIONS))
        self.tiles = self._layout_tiles()
        self.cart = {}
        self.tile_fx = None
        self.panel_t0 = self.t
        self.paying = None
        self.card_wait = self.dragging = False
        self.card = arcade.rect.XYWH(*CARD_HOME, 210, 132)
        self.card_back = None
        self.ripples, self.flyers = [], []
        self.shown_total, self.total_flash = 0.0, 0.0

    def _click_order(self, wx, wy):
        if self.card_wait:                              # only the card can be picked up now
            if hit(self.card, wx, wy):
                self.dragging = True
            return
        if self.paying is not None:                     # receipt printing: the screen is done
            return
        kiosk = self.order_style == "kiosk"
        if hit(self.confirm, wx, wy):
            if not self.cart:
                return
            if kiosk:
                self.card_wait = True                   # now drag the card onto the reader
                self.play("click")
            else:
                self.play("click")
                self.till_total = cart_total(self.cart)
                self.next_step()
        elif hit(self.start_over, wx, wy):
            self.play("click", speed=0.8)
            self.cart = {}
        elif any(hit(r, wx, wy) for r in self.tabs.values()):
            self.section = next(name for name, r in self.tabs.items() if hit(r, wx, wy))
            self.tiles = self._layout_tiles()
            self.tile_fx = None
            self.play("click", 0.8, speed=1.2)
        else:
            for item, rect in self.tiles.items():
                if hit(rect, wx, wy):
                    added = add_item(self.cart, item)
                    self.play("beep" if kiosk else "click", speed=1.0 if added else 0.6)
                    self.tile_fx = (item, self.t, added)
                    self.ripples.append((wx, wy, self.t))
                    if added:                           # a dot flies from the food into its cart line
                        row = list(self.cart).index(item)
                        self.flyers.append((item, rect.x, rect.y + 35, self.panel.right - 275,
                                            self.panel.top - 125 - row * CART_ROW, self.t))

    def pay_stage(self):
        """Kiosk payment progress: None before Pay, "card" while waiting for the tap, "processing", "approved"."""
        if self.card_wait:
            return "card"
        if self.paying is None:
            return None
        return "processing" if self.t - self.paying < PAY_PROCESS else "approved"

    def _update_order(self, dt):
        if self.paying is None:
            return
        if self.pay_stage() == "approved" and self.once("approved"):
            self.play("register")
            self.play("beep")
            self.emit("sparkle", *PAY_ICON, 40)
            self.shake = max(self.shake, 5.0)
        if self.t - self.paying >= PAY_SECS:
            self.next_step()

    def _start_scare(self):
        self.scare_t = None
        self.panel_t0 = self.t

    def scare_stage(self):
        """Kiosk wake-up and scare: None while asleep, then "power", "glitch", "loading"."""
        if self.scare_t is None:
            return None
        e = self.t - self.scare_t
        return "power" if e < SCARE_POWER else "glitch" if e < SCARE_POWER + SCARE_GLITCH else "loading"

    def _click_scare(self, wx, wy):
        if self.scare_t is None and hit(self.panel, wx, wy):
            self.scare_t = self.t
            self.play("click")
            self.play("beep", 0.6, speed=1.5)       # a bright power-on chirp

    def _update_scare(self, dt):
        if self.scare_t is None:
            return
        stage, e = self.scare_stage(), self.t - self.scare_t
        if stage == "glitch":
            if self.once("buzz"):
                self.play("beep", 1.0, speed=0.45)  # a low, wrong-sounding buzz
            self.shake = max(self.shake, 8 - (e - SCARE_POWER) * 6)
        elif stage == "loading" and self.once("loading"):
            self.play("beep")
        if e >= SCARE_POWER + SCARE_GLITCH + SCARE_LOAD:
            self.next_step()

    def _start_dinein(self):
        self.dine, self.dine_t = None, None
        self.panel_t0 = self.t

    def _click_dinein(self, wx, wy):
        if self.dine is None:
            for choice, rect in zip(("in", "out"), self.dine_btns):
                if hit(rect, wx, wy):
                    self.dine, self.dine_t = choice, self.t
                    self.play("beep")
                    self.emit("sparkle", rect.x, rect.y, 20)

    def _update_dinein(self, dt):
        if self.dine_t is not None and self.t - self.dine_t >= 0.35:   # let the chosen card pop first
            self.next_step()

    def receipt_lines(self):
        dine = {"in": ["EAT IN"], "out": ["TAKE AWAY"]}.get(self.dine, [])
        return ["McDonald's", *dine, *[f"{n} x {item}" for item, n in self.cart.items()],
                f"TOTAL {rm(cart_total(self.cart))}"]

    def _start_malfunction(self):
        self.play("grind", loop=True)          # the recording builds from quiet to loud by itself
        self.spawn = 0.0

    def _update_malfunction(self, dt):
        """5 s breakdown: grinding and shaking, then alarm and smoke, then sparks and failing lights,
        then a white flash, a burst of steam and silence."""
        t, p = self.t_step, self.panel
        if t < 4.0:
            self.shake = max(self.shake, 3 + t * 4.5)          # builds to about 21 px
        if t >= 1.5 and self.once("alarm"):
            self.play("alarm", loop=True)
        if 1.5 <= t < 4.0:
            self.spawn += 20 * dt
            while self.spawn >= 1:
                self.spawn -= 1
                self.emit("smoke", random.uniform(p.left + 150, p.right - 150), p.top - 10, 1)
        if 3.0 <= t < 4.0 and self.once(f"sparks{int(t / 0.3)}"):
            self.emit("spark", random.choice((p.left, p.right)), random.uniform(p.bottom, p.top), 15)
        if t >= 4.0 and self.once("blow"):
            self.stop("grind")
            self.stop("alarm")
            self.play("hiss")
            self.flash = 255.0
            self.shake = 26.0
            self.emit("smoke", p.x, p.y, 60)
        if t >= MALFUNCTION_SECS:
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
            self.play("step")             # a foot lands each time the frame changes
        if self.cast_x["Sean"] >= KIOSK_X:
            self.walking = False
            self.next_step()

    def _walk_frame(self):
        return int(self.t_step * 6.5) % 2

    def _start_coin(self):
        self.coin = new_coin()
        self.caught = False
        self.first_bounce = None
        self.bounces = 0
        self.alert_t = None

    def _update_coin(self, dt):
        slow = 0.3 if self.t_step < 0.6 else 1.0            # slow motion as it slips out of his hand
        c = self.coin
        if coin_step(c, dt * slow):
            self.bounces += 1
            self.emit("sparkle", c["x"], c["y"] - COIN_SIZE / 2, 12)
            self.play("clink", 0.6 ** (self.bounces - 1))
            self.shake = max(self.shake, 6.0)
            if self.first_bounce is None:                   # CLANG: the restaurant goes quiet and looks
                self.first_bounce = self.t_step
                self.alert_t, self.clang_x = self.t, c["x"]
                self.play("coin")
                self.stop("crowd")
        settled = self.first_bounce is not None and self.t_step - self.first_bounce >= 6.0
        if settled or c["x"] > SCREEN_WIDTH + 50:
            self._end_coin()

    def _click_coin(self, wx, wy):
        if math.hypot(wx - self.coin["x"], wy - self.coin["y"]) <= 80:
            self.caught = True
            self.emit("sparkle", self.coin["x"], self.coin["y"], 40)
            self.play("beep")
            self._end_coin()

    def _end_coin(self):
        if "crowd" not in self.loops:
            self.play("crowd", loop=True)
        self.queue.insert(0, CAUGHT if self.caught else MISSED)
        self.next_step()

    def _update_stamp(self, dt):
        if self.t_step >= 0.25 and self.once("land"):
            self.shake = 14.0
            self.emit("confetti", SCREEN_WIDTH / 2, 700, 120)
            self.play("register")
        if self.t_step >= 1.5:
            self.next_step()

    def _update_end(self, dt):
        self.fade = min(255.0, self.fade + 400 * dt)
        if self.fade >= 255.0 and not self.done:
            self.done = True
            if self.next_view:
                self.window.show_view(self.next_view())

    # ------------------------------------------------------------------ sound
    def play(self, key, gain=1.0, loop=False, speed=1.0):
        """Plays a sound at its VOLUME level times gain; a missing file is silently skipped."""
        if key not in self.sounds:
            return
        try:
            player = arcade.play_sound(self.sounds[key], volume=VOLUME[key] * gain, loop=loop, speed=speed)
        except Exception:
            return
        if loop and player is not None:
            self.loops[key] = player

    def stop(self, key):
        player = self.loops.pop(key, None)
        if player is not None:
            arcade.stop_sound(player)

    def on_show_view(self):
        self.play("crowd", loop=True)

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

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        if self.dragging:
            wx, wy = self.camera.unproject((x, y))[:2]
            self.card = arcade.rect.XYWH(wx, wy, self.card.width, self.card.height)

    def on_mouse_release(self, x, y, button, modifiers):
        if not self.dragging:
            return
        self.dragging = False
        if hit(self.reader, self.card.x, self.card.y):  # tapped: contactless payment starts
            self.card_wait = False
            self.paying = self.t
            self.play("beep")
        else:                                           # missed: spring back home
            self.card_back = (self.card.x, self.card.y, self.t)
            self.card = arcade.rect.XYWH(*CARD_HOME, self.card.width, self.card.height)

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
        self.shake = max(0.0, self.shake - 60 * dt)
        self.flash = max(0.0, self.flash - 600 * dt)
        target = cart_total(self.cart)
        if abs(target - self.shown_total) > 0.004:
            if self.total_flash <= 0 and abs(target - self.shown_total) > 0.5 * min(PRICE.values()):
                self.total_flash = 0.35                     # a new item (or Restart): flash as it rolls
            self.shown_total += (target - self.shown_total) * (1 - math.exp(-14 * dt))
        else:
            self.shown_total = target
        self.total_flash = max(0.0, self.total_flash - dt)
        self._update_particles(dt)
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
        if self.at_kiosk and self.pose["Sean"] != "worried":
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
        if who == "Xue Xian" and self.pose[who] == "point":
            self._draw_anger(self._screen(r))

    def _draw_anger(self, r):
        """Pulsing red anger mark (four bent strokes) by Xue Xian's head."""
        cx, cy, s = r.right - 40, r.top - 30, 22 * (1 + 0.15 * math.sin(self.t * 12))
        for sx, sy in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
            arcade.draw_line_strip([(cx + sx * s * 0.35, cy + sy * s), (cx + sx * s * 0.35, cy + sy * s * 0.35),
                                    (cx + sx * s, cy + sy * s * 0.35)], (230, 30, 30), 6)

    def _draw_particles(self):
        ctx = self.window.ctx
        for q in self.parts:
            f = q["age"] / q["life"]
            if q["kind"] == "smoke":
                arcade.draw_circle_filled(q["x"], q["y"], q["size"] * (1 + 1.5 * f), (*q["color"], int(110 * (1 - f))))
            elif q["kind"] == "confetti":
                arcade.draw_rect_filled(arcade.rect.XYWH(q["x"], q["y"], q["size"], q["size"] * 0.5),
                                        (*q["color"], int(255 * (1 - f * f))), tilt_angle=q["spin"] + q["age"] * 360)
        ctx.blend_func = ctx.SRC_ALPHA, ctx.ONE                          # sparks and sparkles glow (additive)
        for q in self.parts:
            if q["kind"] in ("spark", "sparkle"):
                a = int(255 * (1 - q["age"] / q["life"]))
                if q["kind"] == "spark":
                    arcade.draw_line(q["x"], q["y"], q["x"] - q["vx"] * 0.03, q["y"] - q["vy"] * 0.03,
                                     (*q["color"], a), 3)
                arcade.draw_circle_filled(q["x"], q["y"], q["size"] * 2.2, (*q["color"], a // 4))
                arcade.draw_circle_filled(q["x"], q["y"], q["size"], (*q["color"], a))
        ctx.blend_func = ctx.BLEND_DEFAULT

    def on_draw(self):
        self.clear()
        k = self.shake
        self.camera.position = (SCREEN_WIDTH / 2 + random.uniform(-k, k), SCREEN_HEIGHT / 2 + random.uniform(-k, k))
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
        self._draw_particles()
        if self.flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 255, 255, int(self.flash)))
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
        # the screen pops up out of the zoom: the camera zooms the panel from 20% to full size in 0.35 s
        self.camera.zoom = 0.2 + 0.8 * ui.ease_out((self.t - self.panel_t0) / 0.35)
        self.camera.use()
        p = self.panel
        if kiosk:
            ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(255, 255, 255, 250), bottom=(244, 238, 228, 250))
        else:
            ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(30, 36, 60, 250), bottom=(14, 18, 32, 250),
                          border=(255, 255, 255, 50), border_w=2)

        # sidebar: logo and the section tabs; the open section is highlighted
        side = (238, 236, 232) if kiosk else (22, 26, 44)
        arcade.draw_lbwh_rectangle_filled(p.left + 12, p.bottom + 12, 196, p.height - 24, side)
        self._text("logo", "M", p.left + 110, p.top - 90, ui.GOLD, 84, bold=True)
        for name, r in self.tabs.items():
            open_ = name == self.section
            if open_:
                arcade.draw_lbwh_rectangle_filled(r.left, r.bottom, r.width, r.height,
                                                  (255, 255, 255) if kiosk else (44, 52, 84))
                arcade.draw_lbwh_rectangle_filled(r.left, r.bottom, 8, r.height, ui.GOLD)
            self._text(f"tab{name}{open_}", name, r.left + 30, r.y, ink if kiosk or open_ else ui.MUTED, 20,
                       bold=open_, anchor_x="left")             # key includes open_: bold is fixed per Text
        if not kiosk:
            self._text("till", "Till 1  -  Xue Xian", p.left + 110, p.bottom + 40, ui.MUTED, 14)

        self._text("title", self.section if kiosk else f"Customer Screen  -  {self.section}",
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
        for i, (item, n) in enumerate(self.cart.items()):           # up to 9 lines fit above the total
            y = p.top - 125 - i * CART_ROW
            self._text(f"row{i}", f"{n} x {item}", x, y, ink, 16, anchor_x="left")
            self._text(f"rowp{i}", rm(PRICE[item] * n), right, y, ink, 16, anchor_x="right")
        arcade.draw_line(x, 440, right, 440, (200, 200, 210) if kiosk else (255, 255, 255, 60), 2)
        self._text("total_l", "Total", x, 400, ink, 24, bold=True, anchor_x="left")
        flash = self.total_flash > 0                                   # rolls up like a till display, gold as it lands
        self._text("total", rm(self.shown_total), right, 400, ui.GOLD if flash else ink, 28 if flash else 24,
                   bold=True, anchor_x="right")

        # Pay Now greys out until something is in the cart
        grey = arcade.types.Color(110, 110, 110, 170)
        arcade.draw_texture_rect(self.btn["pay"], self.confirm, color=arcade.color.WHITE if self.cart else grey)
        arcade.draw_texture_rect(self.btn["restart"], self.start_over)

        for x, y, t0 in self.ripples:                                  # tap rings
            f = (self.t - t0) / 0.3
            if f < 1:
                arcade.draw_circle_outline(x, y, 20 + 110 * f, (*accent, int(220 * (1 - f))), 4)
        for item, x0, y0, x1, y1, t0 in self.flyers:                   # the food itself arcs into the cart
            f = (self.t - t0) / 0.4
            if f < 1:
                e = ui.ease_out(f)
                tex = self.food[item]
                s = min(190 / tex.width, 130 / tex.height) * (1 - 0.75 * e)     # shrinks as it flies
                arcade.draw_texture_rect(tex, arcade.rect.XYWH(x0 + (x1 - x0) * e,
                                                               y0 + (y1 - y0) * e + math.sin(f * math.pi) * 90,
                                                               tex.width * s, tex.height * s),
                                         angle=-20 * e, alpha=int(255 * (1 - 0.4 * f)))
        if self.pay_stage():
            self._draw_payment(kiosk)
            if self.pay_stage() == "approved":
                self._draw_receipt()
        self.camera.zoom = 1.0
        self.camera.use()

    def _draw_payment(self, kiosk):
        """Over the menu: the card and reader (drag to pay), contactless waves while processing, then a green
        tick that pops in with a ring burst."""
        cx, cy = PAY_ICON
        arcade.draw_lbwh_rectangle_filled(580, 220, 600, 560, (255, 255, 255, 235) if kiosk else (20, 24, 40, 240))
        ink = INK if kiosk else ui.WHITE
        stage = self.pay_stage()
        if stage in ("card", "processing"):
            self._draw_reader()
        if stage == "card":
            self._text("pay_msg", "Drag your card onto the reader", cx, 740, ink, 24, bold=True)
            self._draw_card()
            return
        e = self.t - self.paying
        if e < PAY_PROCESS:
            r = self.reader
            for i in range(3):                                       # contactless waves off the reader
                f = (e * 1.6 + i / 3) % 1
                arcade.draw_circle_outline(r.x, r.y + 40, 40 + 140 * f, (60, 170, 255, int(230 * (1 - f))), 5)
            self._text("pay_msg", "Processing payment...", cx, 740, ink, 24, bold=True)
            return
        f = (e - PAY_PROCESS) / 0.25
        k = ui.ease_out(f) * (1 + 0.15 * math.sin(min(1.0, f) * math.pi))     # pops in, overshoots a little
        arcade.draw_circle_filled(cx, cy, 75 * k, (46, 180, 90))
        arcade.draw_line_strip([(cx - 35 * k, cy), (cx - 8 * k, cy - 28 * k), (cx + 38 * k, cy + 26 * k)], ui.WHITE, 12)
        ring = (e - PAY_PROCESS) / 0.5
        if ring < 1:
            arcade.draw_circle_outline(cx, cy, 75 + 120 * ring, (46, 180, 90, int(255 * (1 - ring))), 6)
        self._text("pay_ok", "Payment approved", cx, cy - 130, ink, 26, bold=True)

    def _draw_reader(self):
        """A card terminal: dark body, a small screen with the total, a contactless mark."""
        r = self.reader
        arcade.draw_lbwh_rectangle_filled(r.left, r.bottom, r.width, r.height, (36, 40, 52))
        arcade.draw_lbwh_rectangle_outline(r.left, r.bottom, r.width, r.height, (110, 116, 132), 3)
        arcade.draw_lbwh_rectangle_filled(r.left + 18, r.top - 82, r.width - 36, 64, (90, 200, 120))
        self._text("reader_total", rm(cart_total(self.cart)), r.x, r.top - 50, INK, 18, bold=True)
        for i, radius in enumerate((22, 38, 54)):                       # contactless mark
            arcade.draw_arc_outline(r.x - 30, r.y - 40, radius * 2, radius * 2, ui.WHITE, -40, 40, 5)
        for i in range(9):                                              # keypad
            arcade.draw_circle_filled(r.left + 45 + (i % 3) * 40, r.bottom + 85 - (i // 3) * 28, 8, (80, 86, 102))

    def _draw_card(self):
        """The bank card, springing home after a miss and following the mouse while dragged."""
        c = self.card
        x, y = c.x, c.y
        if self.card_back and not self.dragging:
            bx, by, t0 = self.card_back
            f = ui.ease_out((self.t - t0) / 0.25)
            x, y = bx + (c.x - bx) * f, by + (c.y - by) * f
        lift = 1.06 if self.dragging else 1.0
        w, h = c.width * lift, c.height * lift
        arcade.draw_lbwh_rectangle_filled(x - w / 2 + 6, y - h / 2 - 8, w, h, (0, 0, 0, 60))   # shadow
        arcade.draw_lbwh_rectangle_filled(x - w / 2, y - h / 2, w, h, (40, 90, 200))
        arcade.draw_lbwh_rectangle_filled(x - w / 2, y + h / 2 - 34, w, 14, (20, 50, 140))
        arcade.draw_lbwh_rectangle_filled(x - w / 2 + 22, y - 12, 36, 28, ui.GOLD)              # chip
        self._text("card_name", "SEAN", x + w / 2 - 20, y - h / 2 + 22, ui.WHITE, 15, bold=True, anchor_x="right")

    def _draw_receipt(self):
        """Receipt strip sliding down out of the kiosk under the Pay button."""
        f = ui.ease_out((self.t - self.paying - PAY_PROCESS) / 0.6)
        b = self.confirm
        top, h = b.bottom - 6, 250 * f
        arcade.draw_lbwh_rectangle_filled(b.left + 20, top - h, b.width - 40, h, (255, 255, 252))
        arcade.draw_lbwh_rectangle_outline(b.left + 20, top - h, b.width - 40, h, (200, 196, 186), 2)
        lines = self.receipt_lines()
        for i, line in enumerate(lines):
            y = top - 28 - i * 30
            if y > top - h + 12:                                       # only what has come out so far
                self._text(f"rcpt{i}", line, b.x, y, INK, 15, bold=i in (0, len(lines) - 1))

    def _draw_scare(self):
        """Asleep: a looping promo. Tapped: the screen powers on, glitches like the till did, then just loads."""
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (6, 8, 18, 170))
        self.camera.zoom = 0.2 + 0.8 * ui.ease_out((self.t - self.panel_t0) / 0.35)
        self.camera.use()
        p, stage = self.panel, self.scare_stage()
        if stage in (None, "power"):
            ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(24, 22, 30, 255), bottom=(10, 10, 14, 255))
            if stage is None:
                self._draw_promo()
            else:
                self._draw_power_on()
            self.camera.zoom = 1.0
            self.camera.use()
            return
        ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(255, 255, 255, 250), bottom=(255, 236, 170, 250))
        if stage == "loading":
            a = (self.t - self.scare_t) * 420
            arcade.draw_arc_outline(p.x, p.y + 40, 150, 150, (220, 220, 228), 0, 360, 10)
            arcade.draw_arc_outline(p.x, p.y + 40, 150, 150, ui.GOLD, a, a + 100, 12)
            self._text("scare_load", "Loading...", p.x, p.y - 90, INK, 26, bold=True)
        else:
            self._text("scare_logo", "M", p.x, p.y + 150, ui.GOLD, 200, bold=True)
            self._text("scare_hungry", "Welcome!", p.x, p.y - 30, INK, 44, bold=True)
        if stage == "glitch":
            for _ in range(10):
                arcade.draw_lbwh_rectangle_filled(p.left, random.uniform(p.bottom, p.top), p.width,
                                                  random.uniform(6, 40), random.choice(GLITCH))
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (220, 30, 20, random.randint(0, 60)))
        self.camera.zoom = 1.0
        self.camera.use()

    def _draw_promo(self):
        """Sleeping kiosk: food photos crossfading in a loop, "Touch to start" pulsing, a shine sweeping across."""
        p = self.panel
        cycle = self.t / PROMO_SECS
        for k in (0, 1):                                            # current slide, and the next one fading in
            item = PROMO[(int(cycle) + k) % len(PROMO)]
            f = cycle % 1
            a = 1.0 if k == 0 else max(0.0, (f - 0.8) / 0.2)        # last 20% of each slide crossfades
            if k == 0 and f > 0.8:
                a = 1 - (f - 0.8) / 0.2
            if a <= 0:
                continue
            tex = self.food[item]
            s = 300 / tex.height * (1 + 0.06 * f)                   # slow push-in
            arcade.draw_texture_rect(tex, arcade.rect.XYWH(p.x, p.y + 90, tex.width * s, tex.height * s),
                                     alpha=int(255 * a))
            self._text(f"promo{k}", f"{item}  {rm(PRICE[item])}", p.x, p.y - 120, (*ui.GOLD, int(255 * a)), 30,
                       bold=True)
        pulse = int(140 + 115 * math.sin(self.t * 4))
        self._text("scare_touch", "Touch to start", p.x, p.bottom + 80, (*ui.WHITE, pulse), 30, bold=True)
        sweep = p.left - 300 + ((self.t * 700) % (p.width + 600))           # light shine moving across
        arcade.draw_polygon_filled([(sweep, p.bottom), (sweep + 90, p.bottom), (sweep + 290, p.top),
                                    (sweep + 200, p.top)], (255, 255, 255, 35))

    def _draw_power_on(self):
        """Old-TV power on: a thin bright line opens out to the full screen, with a glow around it."""
        p = self.panel
        f = ui.ease_out((self.t - self.scare_t) / SCARE_POWER)
        h = max(4.0, p.height * f)
        ctx = self.window.ctx
        ctx.blend_func = ctx.SRC_ALPHA, ctx.ONE
        for grow, a in ((60, 30), (30, 60), (12, 110)):            # glow, brightest nearest the line
            arcade.draw_lbwh_rectangle_filled(p.left, p.y - h / 2 - grow, p.width, h + 2 * grow, (255, 240, 200, a))
        ctx.blend_func = ctx.BLEND_DEFAULT
        arcade.draw_lbwh_rectangle_filled(p.left, p.y - h / 2, p.width, h, (255, 255, 250))

    def _draw_dinein(self):
        """Eat In or Take Away: two cards; the picked one pops and gets a gold border."""
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (6, 8, 18, 170))
        self.camera.zoom = 0.2 + 0.8 * ui.ease_out((self.t - self.panel_t0) / 0.35)
        self.camera.use()
        p = self.panel
        ui.draw_panel(p.left, p.bottom, p.width, p.height, top=(255, 255, 255, 250), bottom=(244, 238, 228, 250))
        self._text("dine_q", "Where will you eat today?", p.x, p.top - 80, INK, 40, bold=True)
        for choice, r, label in zip(("in", "out"), self.dine_btns, ("Eat In", "Take Away")):
            picked = self.dine == choice
            k = 1.0 + (0.08 * math.sin(min(1.0, (self.t - self.dine_t) / 0.2) * math.pi) if picked else 0.0)
            w, h = r.width * k, r.height * k
            ui.draw_panel(r.x - w / 2, r.y - h / 2, w, h, radius=24, top=(255, 255, 255, 255),
                          bottom=(250, 246, 238, 255), border=ui.GOLD + (255,) if picked else (225, 215, 190, 255),
                          border_w=6 if picked else 2, pad=16)
            if choice == "in":                                     # a tray with a burger on it
                arcade.draw_lbwh_rectangle_filled(r.x - 120, r.y - 10, 240, 26, (196, 40, 30))
                tex = self.food["Big Mac Meal"]
                s = 150 / tex.height
                arcade.draw_texture_rect(tex, arcade.rect.XYWH(r.x, r.y + 80, tex.width * s, tex.height * s))
            else:                                                  # a paper bag with the M
                arcade.draw_polygon_filled([(r.x - 85, r.y - 10), (r.x + 85, r.y - 10), (r.x + 75, r.y + 150),
                                            (r.x - 75, r.y + 150)], (200, 160, 110))
                arcade.draw_lbwh_rectangle_filled(r.x - 75, r.y + 130, 150, 20, (176, 136, 90))
                self._text("bag_m", "M", r.x, r.y + 60, ui.GOLD, 60, bold=True)
            self._text("dine" + choice, label, r.x, r.y - 110, INK, 32, bold=True)
        self.camera.zoom = 1.0
        self.camera.use()

    def _draw_malfunction(self):
        """The till's screen glitching, then red alarm light, failing lights and finally ERROR."""
        self._draw_order()
        t, p = self.t_step, self.panel
        if t < 4.0:
            for _ in range(int(2 + t * 4)):
                arcade.draw_lbwh_rectangle_filled(p.left, random.uniform(p.bottom, p.top), p.width,
                                                  random.uniform(4, 26), random.choice(GLITCH))
        else:
            arcade.draw_lbwh_rectangle_filled(p.left, p.bottom, p.width, p.height, (8, 8, 12, 235))
            self._text("error", "ERROR", p.x, p.y, (255, 50, 40), 120, bold=True)
        if t >= 1.5:
            a = int(35 + 35 * math.sin(t * 10))
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (220, 30, 20, a))
        if t >= 3.0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, random.randint(0, 140)))

    def _draw_coin(self):
        c = self.coin
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, 150))   # spotlight on it
        ctx = self.window.ctx
        ctx.blend_func = ctx.SRC_ALPHA, ctx.ONE
        for radius, a in ((150, 10), (100, 16), (60, 24)):
            arcade.draw_circle_filled(c["x"], c["y"], radius, (255, 200, 60, a))
        ctx.blend_func = ctx.BLEND_DEFAULT
        rolling = c["y"] <= FLOOR_Y and c["vy"] == 0
        w = COIN_SIZE if rolling else COIN_SIZE * max(0.15, abs(math.cos(c["t"] * 14)))   # spins in the air
        arcade.draw_texture_rect(self.coin_tex, self._screen(arcade.rect.XYWH(c["x"], c["y"], w, COIN_SIZE)),
                                 angle=c["angle"])
        if self.alert_t is not None:
            self._draw_attention(self.t - self.alert_t)
        self._text("coin_hint", "Click the coin to catch it!", SCREEN_WIDTH / 2, 960, ui.GOLD, 26, bold=True)

    def _draw_attention(self, age):
        """After the coin clangs: a comic CLANG! where it hit, and "!" bouncing over Jayvee and Xue Xian."""
        if age < 0.9:
            k = min(1.0, age / 0.12) * 1.2 - 0.2 * min(1.0, max(0.0, age - 0.12) / 0.1)   # pops to 1.2, settles at 1
            self.clang_txt.font_size = 60 * max(0.1, k)
            self.clang_txt.x, self.clang_txt.y = self.clang_x, FLOOR_Y + 140
            self.clang_txt.color = (*ui.GOLD, int(255 * min(1.0, (0.9 - age) / 0.3)))
            self.clang_txt.draw()
        hop = abs(math.sin(age * 9)) * 18 * math.exp(-age * 1.5)
        for who in ("Jayvee", "Xue Xian"):
            r = self._screen(self.cast_rect(who))
            arcade.draw_circle_filled(r.x, r.top + 45 + hop, 34, ui.RED)
            self._text("alert" + who, "!", r.x, r.top + 47 + hop, ui.WHITE, 40, bold=True)

    def _draw_stamp(self):
        """ORDER 067 slams down from three times its size and stays, tilted like a rubber stamp."""
        k = 3.0 - 2.0 * min(1.0, self.t_step / 0.25)
        box = arcade.rect.XYWH(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, 600 * k, 160 * k)
        arcade.draw_rect_filled(box, (214, 36, 28), tilt_angle=STAMP_TILT)
        arcade.draw_rect_outline(box, ui.GOLD, 8 * k, tilt_angle=STAMP_TILT)
        self.stamp_txt.font_size = 80 * k
        self.stamp_txt.draw()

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
