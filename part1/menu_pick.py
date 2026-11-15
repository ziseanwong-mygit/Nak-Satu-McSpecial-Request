"""S0 - The Menu (prologue, before the ordering scene). Set on the counter background (bg_counter_back_v2).

Beats (text lives in dialogue.json, keys s0.*):
  Jayvee and Sean walk in from the right -> Xue Xian (the cashier, standing BEHIND the counter) welcomes them
  -> "where is the menu?" SEARCH: the player clicks around the restaurant. Decoys (screens, ice cream sign,
     kiosk, shake machine, kitchen window, Xue Xian herself) get a joke and a head-turn; the real menu board on
     the wall is the find. Too slow -> Xue Xian points at it.
  -> FOUND: they cheer, walk under the board and read it -> the board zooms open into a menu panel
  -> VIEW: the panel shows every food and drink (view only, nothing to pick); click / Enter closes it
  -> the scene ends and the ordering scene takes over (the actual ordering happens there).

Acting is all poses + springs, so it stays smooth: every pose change cross-fades in the Animator, walks use the
drawn walk frames (stride follows distance), and each actor has three springs (tilt, hop, shift) for the
head-turn toward what they look at, the hop of a cheer and the lean toward the menu.

State machine:  enter -> search -> found -> read -> pick (panel open) -> closing -> done
"""
import math
import random
import arcade
from PIL import Image, ImageDraw
from part3 import config as C
from part3.state import S
from part3.core.assets import get_assets
from part3.core.draw import outlined_rounded_rect
from part3.core.tween import Spring, Value, clamp, out_back, out_cubic
from part3.scenes.counter import CounterScene, CastActor, counter_bg
from part3.scenes.kitchen_stations import tex
from part3.scenes.burger import Seated

INK = (34, 38, 56)
CREAM = (255, 246, 225)
BOARD = (22, 26, 44)


class MenuActor(CastActor):
    """CastActor + three springs: tilt_s (degrees, a lean toward something), hop (px, a cheer / a bounce) and
    shift (px, a small step sideways). Poses, mouth flap and walk frames still come from the Animator."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tilt_s = Spring(0.0, 0.0, 70, 10)
        self.hop = Spring(0.0, 0.0, 230, 12)
        self.shift = Spring(0.0, 0.0, 70, 11)

    def update(self, dt):
        super().update(dt)
        for s in (self.tilt_s, self.hop, self.shift):
            s.update(dt)

    def _body_params(self):
        breathe, sq, bob, ang = super()._body_params()
        return breathe, sq, bob + max(0.0, self.hop.value), ang + self.tilt_s.value

    def draw(self):
        x = self.x
        self.x = x + self.shift.value
        super().draw()
        self.x = x

    def look(self, direction):
        """-1 / +1 = lean toward that side (a head-turn stand-in for front-facing art), 0 = straight again."""
        self.tilt_s.target = 3.2 * direction
        self.shift.target = 10.0 * direction

    def jump(self, power=620):
        self.hop.kick(power)
        self.squash.kick(4)


class HypeHost:
    """The secret challenge host: the Mr Beast GIF (assets/images/mrbeastgif.gif) pops up behind the counter.
    Falls back to nothing drawn if the file is missing."""
    GIF = C.ROOT / "assets" / "images" / "mrbeastgif.gif"
    SIZE = (440, 526)                 # drawn size (gif is 165x197, scaled up ~2.7x)
    _frames = None                    # [(texture, seconds)], loaded once

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.pop = Value(0.0)         # 0 hidden .. 1 fully popped up
        self.talking = False          # the dialogue sets this while he speaks
        if HypeHost._frames is None:
            HypeHost._frames = self._load()

    @classmethod
    def _load(cls):
        frames = []
        try:
            im = Image.open(cls.GIF)
            for i in range(im.n_frames):
                im.seek(i)
                frames.append((arcade.Texture(im.convert("RGBA")), max(im.info.get("duration", 100), 20) / 1000.0))
        except Exception:
            return []
        return frames

    @property
    def head(self):
        return self.x, self.y + 420 * max(self.pop.v, 0.05)

    def update(self, dt):
        pass

    def draw(self, t):
        s = clamp(self.pop.v, 0.0, 1.3)
        frames = HypeHost._frames
        if s <= 0.02 or not frames:
            return
        total = sum(d for _, d in frames)
        t %= total
        for tex_, d in frames:
            if t < d:
                break
            t -= d
        w, h = self.SIZE[0] * s, self.SIZE[1] * s
        cy = self.y + h / 2 + math.sin(t * 9) * 4 * s
        outlined_rounded_rect(self.x, cy, w + 24, h + 24, 18, (255, 255, 255), C.GOLD, 6)   # a clip "popup" frame
        arcade.draw_texture_rect(tex_, arcade.XYWH(self.x, cy, w, h))


class MukHost:
    """Mr Beast (assets/images/mrbeast-removebg-preview.png) standing next to the players at the mukbang table.
    Needs only what the dialogue asks of a rig: .talking and .head."""
    PNG = C.ROOT / "assets" / "images" / "mrbeast-removebg-preview.png"
    _tex = None

    def __init__(self, x, bottom, scale):
        self.x, self.bottom, self.scale = x, bottom, scale
        self.talking = False
        self.t = 0.0
        if MukHost._tex is None and self.PNG.exists():
            MukHost._tex = arcade.load_texture(self.PNG)

    @property
    def head(self):
        h = MukHost._tex.height * self.scale if MukHost._tex else 500
        return self.x, self.bottom + h

    def update(self, dt):
        self.t += dt

    def draw(self):
        t = MukHost._tex
        if t is None:
            return
        w, h = t.width * self.scale, t.height * self.scale
        bob = math.sin(self.t * (9 if self.talking else 2.4)) * (6 if self.talking else 3)
        arcade.draw_texture_rect(t, arcade.XYWH(self.x, self.bottom + h / 2 + bob, w, h))


class MenuScene(CounterScene):
    index = 0
    static_camera = True

    def __init__(self, flow, n=0):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.setup_counter()
        sc, fy = C.S0_CAST_SCALE, C.S12_FEET_Y
        self.jayvee = MenuActor("jayvee", C.S0_ENTER_X[0], fy, sc)
        self.sean = MenuActor("sean", C.S0_ENTER_X[1], fy, sc)
        self.xue = MenuActor("xuexian", C.S0_XUE_X, C.S0_XUE_FEET, C.S0_XUE_SCALE)
        self.actors = {"jayvee": self.jayvee, "sean": self.sean}
        self.speaking_rigs = {"Sean": self.sean, "Jayvee": self.jayvee, "Xue Xian": self.xue, "Joshua": self.joshua}
        self.items = self.text_of("s0.items")
        self.words = self.text_of("s0.words")
        self.counter_over = self._counter_overlay()
        self.host = HypeHost(C.S0_HYPE_HOST_X, C.S0_XUE_FEET)   # secret challenge host (hidden until the counter's right end is clicked)
        self.speaking_rigs["Mr Beast"] = self.host
        self.hype_done, self.hype_hits, self.hype_t, self.hype_bonus = False, 0, 0.0, 0
        self.hype_txt = arcade.Text("", C.CX, C.H - 140, C.GOLD, 54, anchor_x="center", bold=True)
        self.muk_on = False                               # True while the mukbang table (bg_dining2 + fg_table) is shown
        self.fade = Value(0.0)                            # black fade used to cut to / from the mukbang table
        self.case = Value(0.0)                            # the $10,000 suitcase: 0 hidden .. 1 open
        self.muk_cast, self.muk_beast, self.muk_burgers, self.muk_fg = {}, None, [], None
        self.muk_eaten = 0
        self.mouse = (C.CX, C.CY)
        self.found_spots: set[str] = set()
        self.misses = 0
        self.search_t = 0.0
        self.hinted = False
        self.glow = Value(0.0)               # gold pulse around the menu board once it is found / hinted
        self.panel = Value(0.0)              # 0 closed .. 1 open (the board zooming into the menu panel)
        self.xue_idle = 2.5                  # seconds until Xue Xian's next little patient move
        self.music(C.S0_MUSIC)
        self.audio.sfx("door_chime", 0.8)
        self.tweens.after(C.S0_START_DELAY, self._walk_in)

    def _counter_overlay(self):
        """The counter cut out of the background, drawn again OVER Xue Xian so she stands behind it."""
        img = tex(counter_bg()).image.convert("RGBA")
        a = Image.new("L", img.size, 0)
        ImageDraw.Draw(a).polygon(C.S0_COUNTER_MASK, fill=255)
        img.putalpha(a)
        return arcade.Texture(img)

    # ================================================================ 1. walk in + welcome
    def _walk_in(self):
        self.state, self.state_t = "enter", 0.0
        self.audio.sfx("whoosh", 0.4)
        for who, x, dur in (("jayvee", C.S0_SEARCH_X[0], C.S0_WALK_IN_S[0]), ("sean", C.S0_SEARCH_X[1], C.S0_WALK_IN_S[1])):
            self.tweens.to(self.actors[who], "x", x, dur, "out_cubic",
                           on_done=self._arrived if who == "sean" else None)

    def _arrived(self):
        self.jayvee.squash.kick(3)
        self.sean.squash.kick(3)
        self.xue.jump(260)                                   # Xue Xian looks up from the till
        self.xue.look(1)
        self.say_key("s0.enter", on_done=self._where)

    def _where(self):
        self.xue.look(0)
        self.sean.look(-1)
        self.jayvee.look(-1)
        self.say_key("s0.where", on_done=self._search)

    # ================================================================ 2. search for the menu
    def _search(self):
        self.state, self.state_t = "search", 0.0
        self.search_t = 0.0
        if self.demo:
            self.tweens.after(0.9, lambda: self._click_spot("sign"))
            self.tweens.after(2.6, lambda: self._click_spot("menu"))

    def _spot_at(self, x, y):
        cx, cy, w, h = C.S0_BOARD
        if abs(x - cx) <= w / 2 and abs(y - cy) <= h / 2:
            return "menu"
        cx, cy, w, h = C.S0_HYPE_ZONE
        if not self.hype_done and abs(x - cx) <= w / 2 and abs(y - cy) <= h / 2:
            return "hype"
        for sid, (cx, cy, w, h) in C.S0_DECOYS.items():
            if abs(x - cx) <= w / 2 and abs(y - cy) <= h / 2:
                return sid
        return None

    def on_press(self, x, y):
        if self.state == "search" and not self.dialogue.busy:
            spot = self._spot_at(x, y)
            if spot:
                self._click_spot(spot, (x, y))
            else:
                self.audio.sfx("tick_timer", 0.35)
        elif self.state == "pick":
            self._close_panel()

    def _click_spot(self, spot, at=None):
        if self.state != "search" or self.dialogue.busy:
            return
        if spot == "menu":
            return self._found()
        if spot == "hype":
            return self._hype()
        cx, cy, w, h = C.S0_DECOYS[spot]
        px, py = at or (cx, cy)
        for a in (self.sean, self.jayvee):                   # both turn to look at what was clicked
            a.look(1 if px > a.x else -1)
        self.floater(random.choice(self.words["miss"]), px, py + 60, (255, 110, 90), 46)
        self.audio.sfx("pop", 0.5)
        if spot in self.found_spots:
            self.sean.squash.kick(2)
            return
        self.found_spots.add(spot)
        self.misses += 1
        self.sean.squash.kick(3)
        self.jayvee.squash.kick(3)
        if spot == "xue":
            self.xue.jump(420)
            self.xue.pose = "thumbs"
            self.tweens.after(1.6, lambda: setattr(self.xue, "pose", "idle"))
        key = f"s0.hot.{spot}"
        if self.misses == 3:                                  # a growl after a few misses, then the joke
            self.say_key(key, on_done=self._growl)
        else:
            self.say_key(key, on_done=self._look_back)

    def _look_back(self):
        for a in (self.sean, self.jayvee):
            a.look(-1)

    def _growl(self):
        j = self.jayvee
        j.pose = "hungry"
        j.jump(380)
        self.audio.sfx("stomach_growl", 0.9)
        self.rig.shake(0.3)
        hx, hy = j.head
        self.floater(self.words["growl"], hx, hy - 240, (255, 140, 60), 52)
        self.tweens.after(0.9, lambda: self.say_key("s0.growl", on_done=self._growl_done))

    def _growl_done(self):
        self.jayvee.pose = "idle"
        self._look_back()

    def _hint(self):
        self.hinted = True
        self.xue.pose = "point"
        self.xue.look(-1)
        self.xue.jump(300)
        self.audio.sfx("pop", 0.7)
        self.tweens.to(self.glow, "v", 1.0, 0.4, "out_cubic")
        self.say_key("s0.hint", on_done=self._hint_done)

    def _hint_done(self):
        self.xue.pose = "idle"
        self.xue.look(0)

    # ================================================================ secret: Mr Beast's mukbang challenge
    # click the counter's right end -> Mr Beast pops up -> cut to the dining table (bg_dining2 + fg_table) ->
    # 10 Big Macs, press E once per burger before the clock runs out -> $10,000 suitcase (win) or Mr Beast
    # walks off and the players are sad (lose) -> back to the counter, searching for the menu again.
    def _hype(self):
        self.hype_done = True
        self.state = "hype_intro"
        self.audio.sfx("jingle_win", 0.8)
        self.rig.shake(0.4)
        self.tweens.to(self.host.pop, "v", 1.0, 0.4, "out_back")
        self.say_key("s0.hype.intro", on_done=lambda: self._cut(self._muk_setup, self._muk_rules))

    def _cut(self, mid, after):
        """Fade to black, run `mid` while the screen is covered, fade back in, then `after`."""
        self.state = "cut"

        def covered():
            mid()
            self.tweens.to(self.fade, "v", 0.0, 0.4, "out_cubic", on_done=after)
        self.tweens.to(self.fade, "v", 1.0, 0.4, "in_cubic", on_done=covered)

    def _muk_setup(self):
        self.muk_on = True
        self.host.pop.v = 0.0
        full = tex("fg_table")
        self.muk_fg = full.crop(0, 0, full.width, C.S0_MUK_FG_CROP)
        self.muk_cast = {n: Seated(n, x, y, s) for n, x, y, s in C.S0_MUK_CAST}
        self.muk_beast = MukHost(*C.S0_MUK_BEAST)
        self._saved_rigs = dict(self.speaking_rigs)
        self.speaking_rigs = {"Jayvee": self.muk_cast["jayvee"], "Sean": self.muk_cast["sean"], "Mr Beast": self.muk_beast}
        x0, step, sc = C.S0_MUK_BURGER
        self.muk_burgers = [dict(x=x0 + i * step, y=C.S0_MUK_ROWS[i % 2], sc=sc, bite=None, gone=False)
                            for i in range(C.S0_HYPE_NEED)]
        self.muk_eaten, self.hype_hits, self.muk_presses = 0, 0, 0
        self.muk_warned = False
        self.case.v = 0.0

    def _muk_rules(self):
        self.state = "muk_rules"
        self.say_key("s0.hype.rules", on_done=self._muk_go)

    def _muk_go(self):
        self.state, self.hype_hits, self.hype_t = "muk", 0, C.S0_HYPE_TIME
        self.audio.sfx("whoosh", 0.5)
        self.floater("GO!", C.CX, 760, C.GOLD, 90)

    def _muk_eat(self):
        """One E press = one burger: it flashes as 'bitten', then it is gone."""
        b = self.muk_burgers[self.muk_eaten]
        b["bite"] = 0.0
        who = self.muk_cast["jayvee" if self.muk_eaten % 2 == 0 else "sean"]
        who.hop.kick(14)
        who.pose = "eat" if who.name == "jayvee" else "cheer"
        self.tweens.after(0.3, lambda: setattr(who, "pose", "idle"))
        self.muk_eaten += 1
        self.hype_hits = self.muk_eaten
        self.audio.sfx("chomp_crunch", 0.7)
        shout = self.text_of("s0.hype.floats").get(str(self.muk_eaten))      # "FASTER!", "HALFWAY THERE!"...
        if shout and self.muk_eaten < C.S0_HYPE_NEED:
            self.floater(shout, C.CX, 720, C.GOLD, 64)
        self.particles.burst("star", b["x"], b["y"] + 60, 6)
        if self.muk_eaten >= C.S0_HYPE_NEED:
            self.state = "muk_done"
            self.tweens.after(C.S0_MUK_BITE_S + 0.3, lambda: self._hype_end(True))

    def _hype_end(self, won):
        self.state = "hype_end"
        jay, sean = self.muk_cast["jayvee"], self.muk_cast["sean"]
        if won:
            self.hype_bonus = C.S0_HYPE_REWARD
            self.audio.sfx("jingle_win", 0.8)
            self.audio.sfx("cash_register", 0.9)
            self.audio.sfx("crowd_cheer", 0.6)
            jay.pose, sean.pose = "excited", "cheer"
            cx, cy = C.S0_MUK_CASE
            self.tweens.to(self.case, "v", 1.0, 0.7, "out_back")
            self.particles.burst("star", cx, cy, 50)
            self.say_key("s0.hype.win", on_done=lambda: self._muk_leave(self._muk_return))
        else:
            self.audio.sfx("fail_soft", 0.8)
            jay.pose, sean.pose = "hungry", "think"
            self.say_key("s0.hype.lose", on_done=lambda: self._muk_leave(self._muk_sad))

    def _muk_leave(self, after):
        """Mr Beast walks off to the right, then `after` (the sad lines on a loss, the cut back on a win)."""
        self.audio.sfx("footstep", 0.5)
        self.tweens.to(self.muk_beast, "x", C.W + 400, 1.6, "in_cubic", on_done=after)

    def _muk_sad(self):
        hx, hy = self.muk_cast["jayvee"].head
        self.floater("T_T", hx, hy + 20, (120, 170, 255), 70)
        self.say_key("s0.hype.sad", on_done=self._muk_return)

    def _muk_return(self):
        self._cut(self._muk_teardown, lambda: setattr(self, "state", "search"))

    def _muk_teardown(self):
        self.muk_on = False
        self.speaking_rigs = self._saved_rigs
        self.case.v = 0.0
        self.floaters.clear()

    # ================================================================ 3. found it
    def _found(self):
        self.state, self.state_t = "found", 0.0
        bx, by, bw, bh = C.S0_BOARD
        self.audio.sfx("chime", 0.9)
        self.audio.sfx("sting_reveal", 0.6)
        self.floater(self.words["found"], bx + 40, by - 70, C.GOLD, 70)
        self.particles.burst("star", bx, by, 40)
        self.tweens.to(self.glow, "v", 1.0, 0.3, "out_cubic")
        self.jayvee.pose = "excited"
        self.sean.pose = "cheer"
        for a in (self.jayvee, self.sean):
            a.look(-1)
            a.jump(700)
        self.hud.hype_from(bx, by)
        S.add_hype(2)
        self.tweens.after(0.5, lambda: self.say_key("s0.found", on_done=self._walk_to_menu))

    def _walk_to_menu(self):
        self.state, self.state_t = "read", 0.0
        self.jayvee.pose = self.sean.pose = "idle"
        for a in (self.jayvee, self.sean):
            a.look(0)
        self.tweens.to(self.jayvee, "x", C.S0_READ_X[0], C.S0_WALK_S, "in_out_quad")
        self.tweens.to(self.sean, "x", C.S0_READ_X[1], C.S0_WALK_S + 0.35, "in_out_quad", on_done=self._read)

    def _read(self):
        for a in (self.jayvee, self.sean):
            a.look(-1)                                       # they lean toward the board while they read
        self.sean.pose = "think"
        self.jayvee.pose = "hungry"
        self.say_key("s0.read", on_done=self._open_panel)

    # ================================================================ 4. look over the whole menu (view only)
    def _open_panel(self):
        self.state, self.state_t = "pick", 0.0
        for a in (self.jayvee, self.sean):
            a.pose = "idle"
            a.look(-1)
        self.audio.sfx("whoosh", 0.5)
        self.audio.sfx("pop", 0.8)
        self.tweens.to(self.panel, "v", 1.0, C.S0_OPEN_S, "linear")
        if self.demo:
            self.tweens.after(C.S0_OPEN_S + 1.5, self._close_panel)

    def on_key_scene(self, sym):
        if self.state in ("hype_intro", "cut", "muk_rules", "muk", "muk_done", "hype_end"):
            if sym == arcade.key.E and self.state == "muk" and self.muk_eaten < C.S0_HYPE_NEED:
                self.muk_presses += 1
                self.audio.sfx("nom-nom-nom_gPJiWn4", 0.8, speed=random.uniform(0.92, 1.12))      # nom nom nom!
                b = self.muk_burgers[self.muk_eaten]
                b["sc"] *= 0.985                                          # burger shrinks a little with every press
                b["shake"] = 0.18                                         # Minecraft-style eating jitter
                self.particles.burst("mc_crumb", b["x"], b["y"] + 90, 8)  # little square crumbs pop off it
                if self.muk_presses >= C.S0_HYPE_PRESSES:
                    self.muk_presses = 0
                    self._muk_eat()
            return
        if sym in (arcade.key.ENTER, arcade.key.SPACE):
            self._close_panel()

    def _close_panel(self):
        if self.state != "pick" or self.panel.v < 0.9:
            return
        self.state = "closing"
        self.audio.sfx("pop", 0.6)
        self.tweens.to(self.panel, "v", 0.0, 0.4, "in_cubic", on_done=self._finish)

    def _finish(self):
        if self.state == "done":
            return
        if self.dialogue.busy or self.flow.transitions.active:
            self.tweens.after(0.3, self._finish)
            return
        self.state = "done"
        self.flow.complete(0, stars=0, hype=self.hype_bonus)       # -> the ordering scene

    # ================================================================ per frame
    def update_scene(self, dt):
        self.update_counter(dt)
        if self.muk_on:
            self._update_muk(dt)
        if self.state == "search" and not self.dialogue.busy:
            self.search_t += dt
            if self.search_t > C.S0_HINT_S and not self.hinted and not self.demo:
                self._hint()
        # Xue Xian waits patiently: now and then a small shift, a glance and a bounce (never a still frame)
        self.xue_idle -= dt
        if self.xue_idle <= 0 and self.xue.pose == "idle":
            self.xue_idle = random.uniform(2.2, 4.2)
            side = random.choice((-1, 1))
            self.xue.tilt_s.kick(30 * side)
            if random.random() < 0.5:
                self.xue.look(side)
                self.tweens.after(1.0, lambda: self.xue.look(0))

    def _update_muk(self, dt):
        for c in self.muk_cast.values():
            if not (C.ANIM_ON and c in self.speaking_rigs.values()):   # Scene.on_update already did
                c.update(dt)
        self.muk_beast.update(dt)
        for b in self.muk_burgers:
            b["shake"] = max(0.0, b.get("shake", 0.0) - dt)
            if b["bite"] is not None and not b["gone"]:
                b["bite"] += dt
                b["gone"] = b["bite"] >= C.S0_MUK_BITE_S
        if self.state == "muk":
            self.hype_t -= dt
            if self.hype_t <= C.S0_MUK_WARN_S and not self.muk_warned:
                self.muk_warned = True
                self.audio.vo(C.S0_MUK_WARN_VO)
                self.floater(self.text_of("s0.hype.floats")["t5"], C.CX, 720, (255, 90, 70), 64)
            if self.hype_t <= 0:
                self._hype_end(False)

    # ================================================================ draw
    def draw_muk_world(self):
        arcade.draw_texture_rect(tex("bg_dining2"), arcade.LBWH(-40, -20, C.W + 80, C.H + 40))
        self.muk_beast.draw()
        for c in self.muk_cast.values():
            c.draw()
        arcade.draw_texture_rect(self.muk_fg, arcade.LBWH(-20, C.S0_MUK_TABLE_TOP - C.S0_MUK_FG_CROP, C.W + 40, C.S0_MUK_FG_CROP))
        for b in self.muk_burgers:
            if b["gone"]:
                continue
            bitten = b["bite"] is not None
            t = tex("big_mac_bitten" if bitten else "big_mac")
            k = b["sc"] * (1 + 0.15 * math.sin(min(b["bite"] / C.S0_MUK_BITE_S, 1.0) * math.pi) if bitten else 1.0)
            w, h = t.width * k, t.height * k
            sh = b.get("shake", 0.0)
            jx, jy = (math.sin(self.time * 90) * 9 * sh / 0.18, abs(math.sin(self.time * 70)) * 8 * sh / 0.18) if sh > 0 else (0, 0)
            arcade.draw_texture_rect(t, arcade.XYWH(b["x"] + jx, b["y"] + h / 2 + jy, w, h))
        self.draw_floaters()
        self._draw_case()

    def _draw_case(self):
        """The $10,000 suitcase (all shapes, no art): brown body, gold clasps, handle and a tray of green bills."""
        k = self.case.v
        if k <= 0.02:
            return
        cx, cy = C.S0_MUK_CASE
        s = clamp(k, 0.0, 1.2)
        w, h = 520 * s, 300 * s
        cy += math.sin(self.time * 3) * 6
        arcade.draw_lbwh_rectangle_filled(cx - 55 * s, cy + h / 2 - 4, 110 * s, 30 * s, (40, 24, 14))   # handle
        outlined_rounded_rect(cx, cy, w, h, 22, (110, 64, 34), (40, 24, 14), 8)
        outlined_rounded_rect(cx, cy + h * 0.12, w - 40 * s, h * 0.55, 14, (70, 150, 80), (30, 80, 40), 5)
        for sx in (-1, 1):
            arcade.draw_lbwh_rectangle_filled(cx + sx * w * 0.3 - 22 * s, cy - h * 0.38, 44 * s, 38 * s, C.GOLD)
        self.text.draw("s0_cash", "$10,000", cx, cy + h * 0.12, max(8, int(64 * s)), (255, 255, 255),
                       anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)
        self._draw_case_dollars(cx, cy, w, h, k)

    def _draw_case_dollars(self, cx, cy, w, h, k):
        """'$' signs fountain up out of the open suitcase, with gold sparkles around it."""
        if not hasattr(self, "_case_dollar_txt"):
            self._case_dollar_txt = [arcade.Text("$", 0, 0, (80, 220, 100), 40, anchor_x="center",
                                                 anchor_y="center", bold=True) for _ in range(14)]
        t, n = self.time, len(self._case_dollar_txt)
        for i, txt in enumerate(self._case_dollar_txt):
            life = (t * 0.6 + i / n) % 1.0
            txt.x = cx + math.sin(i * 2.3) * w * 0.4 + math.sin(t * 3 + i) * 20
            txt.y = cy + h * 0.2 + life * 330
            fade = min(1.0, k) * min(1.0, life * 6) * (1.0 - life)
            txt.font_size = int(30 + 26 * math.sin(life * math.pi))
            txt.color = ((80, 220, 100, int(255 * fade)) if i % 3 else (255, 215, 90, int(255 * fade)))
            txt.draw()
        for j in range(5):
            a = (t * 2.0 + j * 0.31) % 1.0
            sx = cx + math.cos(j * 1.9 + t * 0.8) * w * 0.55
            sy = cy + math.sin(j * 2.7 + t) * h * 0.6
            r = 14 * math.sin(a * math.pi)
            col = (255, 255, 200, int(230 * math.sin(a * math.pi)))
            arcade.draw_line(sx - r, sy, sx + r, sy, col, 3)
            arcade.draw_line(sx, sy - r, sx, sy + r, col, 3)

    def draw_world(self):
        if self.muk_on:
            self.draw_muk_world()
            return
        self.draw_set()
        self.draw_joshua()
        self.xue.draw()
        self.host.draw(self.time)
        arcade.draw_texture_rect(self.counter_over, arcade.XYWH(C.CX, C.CY, C.W * 1.05, C.H * 1.05))
        self._draw_board_glow()
        self._draw_hype_dollars()
        for a in sorted((self.jayvee, self.sean), key=lambda k: -k.feet_y):
            a.draw()
        self.draw_floaters()

    def _draw_board_glow(self):
        g = self.glow.v
        if g <= 0.01:
            return
        bx, by, bw, bh = C.S0_BOARD
        pulse = 0.5 + 0.5 * math.sin(self.time * 5)
        a = int(255 * g * (0.55 + 0.45 * pulse))
        for k, (grow, width) in enumerate(((6, 8), (18, 5), (32, 3))):
            arcade.draw_lbwh_rectangle_outline(bx - bw / 2 - grow, by - bh / 2 - grow, bw + 2 * grow, bh + 2 * grow,
                                               (255, 215, 90, int(a / (k + 1))), width)

    def _draw_hype_dollars(self):
        """Secret hint: green '$' signs float up and sparkle at the counter's right end where Mr Beast hides."""
        if self.hype_done or self.state not in ("enter", "search"):
            return
        if not hasattr(self, "_dollar_txt"):
            self._dollar_txt = [arcade.Text("$", 0, 0, (80, 220, 100), 40, anchor_x="center", anchor_y="center",
                                            bold=True) for _ in range(7)]
        cx, cy, w, h = C.S0_HYPE_ZONE
        t = self.time
        # soft pulsing gold glow on the spot
        pulse = 0.5 + 0.5 * math.sin(t * 4)
        arcade.draw_circle_filled(cx, cy, 70 + 12 * pulse, (255, 215, 90, int(26 + 24 * pulse)))
        for i, txt in enumerate(self._dollar_txt):
            life = (t * 0.55 + i / len(self._dollar_txt)) % 1.0          # 0..1 along its rise
            sway = math.sin(t * 3 + i * 1.9) * 26
            txt.x = cx - w * 0.35 + (i * 37) % int(w * 0.7) + sway
            txt.y = cy - h * 0.3 + life * h * 0.9
            fade = min(1.0, life * 5) * (1.0 - life)                     # fade in fast, fade out slowly
            txt.font_size = int(26 + 22 * math.sin(life * math.pi))
            txt.color = ((80, 220, 100, int(255 * fade)) if i % 3 else (255, 215, 90, int(255 * fade)))
            txt.draw()
        for k in range(3):                                               # twinkling sparkles
            a = (t * 2.2 + k * 0.37) % 1.0
            sx = cx + math.cos(k * 2.4 + t) * w * 0.4
            sy = cy + math.sin(k * 1.7 + t * 1.3) * h * 0.35
            r = 10 * math.sin(a * math.pi)
            col = (255, 255, 200, int(220 * math.sin(a * math.pi)))
            arcade.draw_line(sx - r, sy, sx + r, sy, col, 3)
            arcade.draw_line(sx, sy - r, sx, sy + r, col, 3)

    def controls(self):
        if self.dialogue.busy:
            return None
        if self.state == "muk":
            return self.text_of("s0.controls")["muk"]
        if self.state == "search":
            return self.text_of("s0.controls")["search"]
        if self.state == "pick" and self.panel.v > 0.9:
            return self.text_of("s0.controls")["pick"]
        return None

    def draw_ui(self):
        self._draw_panel()
        if self.state == "muk":
            self._draw_hype_bar()
        if self.state == "search":
            self._draw_lens()
        if self.fade.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (0, 0, 0, int(255 * min(1.0, self.fade.v))))

    def _draw_hype_bar(self):
        """SPACE-mash meter + countdown at the top of the screen."""
        w, h, y = 700, 34, C.H - 200
        x0 = C.CX - w / 2
        frac = min(1.0, self.hype_hits / C.S0_HYPE_NEED)
        arcade.draw_lbwh_rectangle_filled(x0 - 6, y - 6, w + 12, h + 12, (20, 16, 24, 220))
        arcade.draw_lbwh_rectangle_filled(x0, y, w * frac, h, (255, 200, 60))
        self.hype_txt.text = f"MUKBANG!  PRESS E TO EAT!  {self.hype_hits}/{C.S0_HYPE_NEED}   {max(self.hype_t, 0):.1f}s"
        self.hype_txt.draw()

    def _draw_lens(self):
        """A little magnifying glass follows the mouse while they are searching."""
        x, y = self.mouse
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        arcade.draw_circle_filled(x, y, 44, (255, 255, 255, 28))
        arcade.draw_circle_outline(x, y, 44, (20, 16, 24, 200), 8)
        arcade.draw_circle_outline(x, y, 44, (255, 255, 255, int(190 + 60 * pulse)), 4)
        arcade.draw_line(x + 31, y - 31, x + 70, y - 70, (20, 16, 24, 220), 12)
        arcade.draw_line(x + 31, y - 31, x + 70, y - 70, (255, 200, 60), 6)

    # ---- the menu panel: the board zooms open into it (every food and drink, view only) ----
    def _draw_panel(self):
        k = out_cubic(self.panel.v)
        if k <= 0.01:
            return
        bx, by, bw, bh = C.S0_BOARD
        fx, fy, fw, fh = C.S0_PANEL
        cx, cy = bx + (fx - bx) * k, by + (fy - by) * k
        w, h = bw + (fw - bw) * k, bh + (fh - bh) * k
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (0, 0, 0, int(95 * k)))
        outlined_rounded_rect(cx, cy, w, h, 24, BOARD, C.GOLD, 6)
        c = clamp((k - 0.55) / 0.45)                          # content fades in as the panel finishes opening
        if c <= 0.02:
            return
        ca = int(255 * c)
        top = fy + fh / 2
        arcade.draw_lbwh_rectangle_filled(fx - fw / 2 + 12, top - 70, fw - 24, 58, (*C.RED, ca))
        self.text.draw("s0_prompt", self.text_of("s0.prompt"), fx, top - 41, 38, (255, 255, 255), anchor_x="center",
                       anchor_y="center", font_name=C.FONT_BOLD)
        secs = self.text_of("s0.sections")
        colw = (fw - 60) / len(secs)
        rows = [0] * len(secs)
        for s, name in enumerate(secs):
            sx = fx - fw / 2 + 30 + colw * (s + 0.5)
            self.text.draw(f"s0_sec{s}", name, sx, top - 110, 32, C.GOLD, anchor_x="center", anchor_y="center",
                           font_name=C.FONT_BOLD)
            arcade.draw_line(sx - colw / 2 + 20, top - 136, sx + colw / 2 - 20, top - 136, (*C.GOLD, int(ca * 0.6)), 3)
        for i, item in enumerate(self.items):
            s = item["sec"]
            sx = fx - fw / 2 + 30 + colw * (s + 0.5)
            sy = top - 260 - rows[s] * 200
            rows[s] += 1
            self._draw_card(i, item, sx, sy, colw - 40, 176, c)
        self.text.draw("s0_note", self.text_of("s0.panel_note"), fx, fy - fh / 2 + 32, 24, (200, 208, 222),
                       anchor_x="center", anchor_y="center", font_name=C.FONT)

    def _draw_card(self, i, item, cx, cy, w, h, c):
        appear = out_back(clamp(c * 1.5 - i * 0.08))
        if appear <= 0.02:
            return
        w0 = w
        w, h = w * appear, h * appear
        outlined_rounded_rect(cx, cy, w, h, 18, CREAM, (60, 50, 60), 4)
        t = get_assets_image(item["img"])
        if t is not None:
            k = min(h * 0.78 / t.height, w * 0.38 / t.width)
            arcade.draw_texture_rect(t, arcade.XYWH(cx - w * 0.27, cy, t.width * k, t.height * k))
        tx = cx + w * 0.2
        self.text.draw(f"s0_name{i}", item["name"], tx, cy + h * 0.13, 25, INK,
                       anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD, width=int(w0 * 0.62),
                       multiline=True, align="center")
        self.text.draw(f"s0_price{i}", f"RM {item['price']:.2f}", tx, cy - h * 0.30, 26,
                       C.RED, anchor_x="center", anchor_y="center", font_name=C.FONT_BOLD)


_IMG_TEX: dict = {}


def get_assets_image(name):
    """The group's menu food pictures (assets/images/<name>.png, the same ones the ordering scene shows)."""
    if name not in _IMG_TEX:
        p = C.ROOT / "assets" / "images" / f"{name}.png"
        _IMG_TEX[name] = arcade.load_texture(p) if p.exists() else (tex(name) if get_assets().has(name) else None)
    return _IMG_TEX[name]
