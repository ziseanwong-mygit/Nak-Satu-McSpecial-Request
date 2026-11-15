"""S6 - Burger Architect (alpha). Sean builds the Big Mac at Jayvee's table.

State machine:  intro (food lands on the table + dialogue) -> card (how to play) -> play -> win | topple | lost
                win -> drink (pour the Coke, burger_drink.py) -> served | spill
Inside "play" the hand has a small cycle of its own:
    hold   the hand swings like a pendulum carrying the next ingredient; SPACE lets go
    fall   the ingredient falls (Pymunk) until it has settled, then it is judged (perfect / good / miss)
    fetch  the hand swings back in with the next ingredient
    sauce  the hand holds the sauce bottle; hold the mouse button and trace the zigzag

What is simulated where:
  Stack      Pymunk boxes (burger_stack.py): real weight, friction, wobble, and it can topple
  Hand       a pendulum computed from a sine (predictable, so timing is a skill): angle = A * sin(2 pi t / T)
  Wobble     a spring on top of the physics: off-centre landings shear the drawing of the tower

Keyboard (SPACE) for dropping, mouse for the sauce. The demo bot (`_bot`) uses the same calls a player does.
"""
import math
import random
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect, draw_star
from ..core.scene import Scene
from ..core.tween import Spring, Value, clamp, out_cubic, smoothstep
from .kitchen_stations import tex, draw_tex, rot
from .kitchen import script
from .burger_stack import Stack, Layer, item_tex
from .burger_drink import DrinkPour
from ..core.animator import Animator

K = arcade.key
KEYS_DROP = (K.SPACE, K.DOWN, K.S)


_fit_cache = {}


def fit_to_idle(asset_id, name):
    """How much to scale `asset_id` so the body inside it is as tall as `<name>_idle` (measured once from
    the images' transparency). New poses that came back smaller on their canvas then match the cast
    instead of shrinking mid-animation. The art itself is not changed."""
    key = (asset_id, name)
    if key not in _fit_cache:
        from PIL import Image
        from ..core.assets import get_assets
        idx = get_assets()._index
        try:
            def body_h(aid):
                box = Image.open(idx[aid]).convert("RGBA").getchannel("A").getbbox()
                return box[3] - box[1]
            f = body_h(f"{name}_idle") / max(1, body_h(asset_id))
        except Exception:                               # missing file / no alpha: draw as is
            f = 1.0
        _fit_cache[key] = f if abs(f - 1.0) > C.S6_FIT_MIN_DIFF else 1.0
    return _fit_cache[key]


class Seated:
    """A character sitting behind the table (the table hides the legs; the art is only moved/scaled).
    Breathes, flaps the mouth while talking (pose swap), hops when excited."""

    def __init__(self, name, x, bottom, scale):
        self.name, self.x, self.bottom, self.scale = name, x, bottom, scale
        self.pose = "idle"
        self.talking = False
        self.t = random.random() * 6
        self.hop = Spring(0.0, 0.0, 220, 9)
        self.anim = Animator(name, scale) if C.ANIM_ON else None   # revamp: mouth pairs, talk-hold, blinks
        self.frame = None       # asset id that overrides the pose (fast drum beats: no cross-fade)

    def update(self, dt):
        self.t += dt
        self.hop.update(dt)
        if self.anim:
            self.anim.update(dt, 0.0, self.talking)      # seated: never walks

    def _tex(self):
        pose = self.pose
        if self.talking and pose == "idle" and math.sin(self.t * 8.5) > 0.1:
            pose = "talk"
        from ..core.assets import get_assets
        return tex(f"{self.name}_{pose}") if get_assets().has(f"{self.name}_{pose}") else tex(f"{self.name}_idle")

    def draw(self):
        if self.frame:
            self._draw_plain(tex(self.frame), fit_to_idle(self.frame, self.name))
            return
        if self.anim:
            self._draw_anim()
            return
        self._draw_plain(self._tex())

    def _draw_plain(self, t, fit=1.0):
        """fit: extra scale so a pose drawn smaller on its canvas matches the idle's body height."""
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        w, h = t.width * self.scale * fit, t.height * self.scale * breathe * fit
        bob = self.hop.value * 4 + (math.sin(self.t * 8.5) * 4 if self.talking else 0)
        ang = math.sin(self.t * 1.3) * 0.8
        arcade.draw_texture_rect(t, arcade.XYWH(self.x, self.bottom + h / 2 + bob, w, h), angle=ang)

    def _draw_anim(self):
        """Revamp draw (same as Actor._draw_anim, seated): the Animator picks the image(s); a real mouth
        replaces the old fast talking bounce with a gentle nod; frames are normalised by ANIM_FRAME_DX/SCALE."""
        a = self.anim
        layers = a.layers(self.pose)
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        if a.flapping:
            talk = math.sin(self.t * C.SEATED_NOD_HZ * math.tau) * C.SEATED_NOD_PX
        else:
            talk = math.sin(self.t * 8.5) * 4 if self.talking else 0.0
        bob = self.hop.value * 4 + talk
        ang = math.sin(self.t * 1.3) * 0.8
        for aid, _mirror, k in layers:                    # seated characters are never mirrored
            t = tex(aid)
            fs = self.scale * C.ANIM_FRAME_SCALE.get(aid, 1.0)
            w, h = t.width * fs, t.height * fs * breathe
            x = self.x + C.ANIM_FRAME_DX.get(aid, 0) * self.scale
            alpha = int(255 * max(0.0, min(1.0, k)))
            if alpha > 0:
                arcade.draw_texture_rect(t, arcade.XYWH(x, self.bottom + h / 2 + bob, w, h), angle=ang, alpha=alpha)

    @property
    def head(self):
        return self.x, self.bottom + tex(f"{self.name}_idle").height * self.scale


class BurgerScene(Scene):
    index = 6
    bg_color = (40, 34, 30)
    music_intensity = 0.4

    def __init__(self, flow, n=6):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.phase = "hold"                 # sub-state while playing: hold | fall | fetch | sauce
        self.phase_t = 0.0
        self.real_t = 0.0
        self.stack = Stack()
        self.order = list(C.S6_ORDER)
        self.step_i = 0                     # index into the order
        self.falling: Layer | None = None
        self.held: Layer | None = None      # the ingredient in the hand (a Layer that is not in the space yet)
        self.swing_t = 0.0
        self.period = C.S6_SWING_PERIOD
        self.hand_xy = (C.S6_PIVOT[0], C.S6_PIVOT[1] - C.S6_ROPE)
        self.hand_v = 0.0
        self.hand_ang = 0.0
        self.hand_in = Value(1.0)           # 1 = hand pulled up off-screen (fetching), 0 = swinging in place
        self.wobble = Spring(0.0, 0.0, *C.S6_WOBBLE_K)
        self.danger = 0.0                   # smoothed 0..1: how close the tower is to toppling
        self.creak_t = 0.0                  # countdown to the next creak
        self.misses, self.perfects, self.goods = 0, 0, 0
        self.miss_pips = [Spring(0, 0, 300, 9) for _ in range(C.S6_MAX_MISSES)]
        self.sauce_pts, self.sauce_hit, self.sauce_cov = [], [], 0.0
        self.squirt = None                  # looping squirt sound while squeezing
        self.mouse = [C.CX, C.CY, False]    # x, y, button down (world coordinates)
        self.drum_next = 0.0
        self.drum_warn = -1.0
        self.drum_beat = -1                 # which beat of the drum fill we are on
        self.taps = []                      # fist impacts on the table (drawn as burst lines)
        self.rattle = 0.0                   # 0..1 plates / sauce bottle rattling after a hit
        self.floaters = []
        self.banner = dict(text="", t=99.0)
        self.card_pop = Value(0.0)
        self.burger_pop = Value(1.0)
        self.flash = Value(0.0)
        self.hint_t = 0.0
        self.stars, self.quality, self.win = 0, 0.0, False
        self.bot_miss = self.demo and C.S6_BOT_MISS_FIRST and S.retries.get(6, 0) == 0
        self.intro_drop = {k: Value(0.0) for k in ("plate", "sauce")}   # 0..1: things land on the table
        self.drink: DrinkPour | None = None   # part 2: pouring the Coke (after the burger is built)
        self.low_t = 0.0                      # how long the bottle has been upright with the cup not full yet

        full = tex("fg_table")
        self.fg = full.crop(0, 0, full.width, C.S6_FG_CROP)      # the table edge only (docs/16)
        self.cast = {n: Seated(n, x, y, s) for n, x, y, s in C.S6_CAST}
        self.speaking_rigs = {"Xue Xian": self.cast["xuexian"], "Jayvee": self.cast["jayvee"], "Joshua": self.cast["joshua"]}
        self.particles.emitter("dust", C.CX, 700, 3, spread=(900, 300))       # dust motes in the window light
        self.audio.loop("crowd_background_noise", "amb", 0.35)                # docs/03 S6 audio bed
        self._music("intro")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self._start_intro()

    # ================================================================ intro
    def _start_intro(self):
        """'He puts all the ingredients on the table': bottom bun, the plate of toppings, the sauce drop in."""
        for i, k in enumerate(("plate", "sauce")):
            self.tweens.to(self.intro_drop[k], "v", 1.0, 0.55, "out_bounce", delay=0.4 + i * 0.4,
                           on_done=lambda *_: self._thunk())
        anchors = {"Xue Xian": C.S6_XUEXIAN_BUBBLE, "Jayvee": C.S6_JAYVEE_BUBBLE}
        self.tweens.after(0.5, lambda: self.dialogue.play_key("s6.intro", anchors, on_done=self._show_card))

    def _thunk(self):
        self.audio.sfx("thunk_grab", 0.7, speed=random.uniform(0.9, 1.15))
        self.rig.shake(0.08)

    def _show_card(self):
        self.state, self.state_t = "card", 0.0
        self.audio.sfx("pop", 0.6)
        self.tweens.to(self.card_pop, "v", 1.0, 0.5, "out_back")

    def _go(self):
        if self.state != "card":
            return
        self.state, self.state_t = "play", 0.0
        self._music("play")
        self.banner = dict(text=script()["s6.go"], t=0.0)
        self.audio.sfx("chime", 0.8)
        self.drum_next = random.uniform(*C.S6_DRUM_EVERY)
        self._fetch()

    def _music(self, phase):
        self.audio.play_track(C.S6_MUSIC[phase], C.S6_MUSIC_VOL[phase])

    def _jingle(self, kind):
        self.audio.stop_track()
        name, vol = C.S6_JINGLE[kind]
        self.audio.sfx(name, vol)

    # ================================================================ per frame
    def update_scene(self, dt):
        self.state_t += dt
        self.phase_t += dt
        self.real_t += dt / max(self.time_scale, 1e-3)
        self.banner["t"] += dt
        self.wobble.update(dt)
        for p in self.miss_pips:
            p.update(dt)
        for c in self.cast.values():
            if not (C.ANIM_ON and c in self.speaking_rigs.values()):   # Scene.on_update already did
                c.update(dt)
        self.cast["joshua"].hop.value = math.sin(self.time * 0.9) * 0.6       # Joshua sips... and watches
        self.stack.step(dt)
        if self.state == "card" and self.demo and self.state_t > 0.9:
            self._go()
        if self.state == "play":
            self._update_hand(dt)
            self._update_phase(dt)
            self._update_drums(dt)
            self._check_topple()
            self._update_danger(dt)
            self.hint_t += dt
            if self.demo:
                self._bot(dt)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.3]
        for tp in self.taps:
            tp["t"] += dt
        self.taps = [tp for tp in self.taps if tp["t"] < C.S6_DRUM_TAP_LIFE]
        self.rattle = max(0.0, self.rattle - dt * C.S6_DRUM_RATTLE_DECAY)
        self.audio.set_intensity(0.45 + 0.08 * self.step_i if self.state == "play" else 0.3)
        if self.state == "topple" and self.state_t > 2.4 and not self.flow.transitions.active:
            self.flow.fail(6, script()["s6.fail_topple"])
        if self.state == "lost" and self.state_t > 1.6 and not self.flow.transitions.active:
            self.flow.fail(6, script()["s6.fail_miss"])
        if self.state == "drink":
            self._update_drink(dt)
        elif self.state in ("spill", "served"):
            self.drink.update(dt, self.mouse[0])       # the bottle rights itself, the stream stops
        if self.state == "spill" and self.state_t > 2.4 and not self.flow.transitions.active:
            self.flow.fail(6, script()["s6.fail_spill"])

    # ---------------------------------------------------------------- the pendulum hand
    def _update_hand(self, dt):
        """Pendulum: angle = A sin(2 pi t / T). The fist hangs `rope` px below a pivot above the screen.
        hand_in lifts the whole arm off the top of the screen while it fetches the next ingredient."""
        self.swing_t += dt
        a = math.radians(C.S6_SWING_DEG) * math.sin(2 * math.pi * self.swing_t / self.period)
        px, py = C.S6_PIVOT
        lift = out_cubic(self.hand_in.v) * 700
        x, y = px + C.S6_ROPE * math.sin(a), py - C.S6_ROPE * math.cos(a) + lift
        if dt > 0:
            self.hand_v = (x - self.hand_xy[0]) / dt
        self.hand_xy, self.hand_ang = (x, y), math.degrees(a)

    def _held_pos(self):
        """Centre of the held ingredient: it hangs straight DOWN from the fingertips (gravity), not along
        the arm, and its top edge tucks S6_GRIP_OVERLAP px into the fingers so the hand visibly grips it."""
        _, h = self.held.size()
        x, y = self.hand_xy
        return x, y - h / 2 + C.S6_GRIP_OVERLAP

    # ---------------------------------------------------------------- play phases
    def _update_phase(self, dt):
        if self.phase == "fall" and self.falling and self.stack.settled(self.falling):
            self._judge(self.falling)
        elif self.phase == "sauce":
            self._update_sauce(dt)

    def _fetch(self):
        """The hand goes up, grabs the next thing from the plate and swings back in."""
        kind = self.order[self.step_i]
        if kind == "sauce":
            self._start_sauce()
            return
        self.phase, self.phase_t = "fetch", 0.0
        self.held = None
        self.hand_in.v = 1.0

        def arrive():
            self.held = Layer.__new__(Layer)            # a picture only: it joins the physics on drop
            self.held.kind, self.held.spec = kind, C.S6_ITEMS[kind]
            self.held.sauce = []
            self.tweens.to(self.hand_in, "v", 0.0, C.S6_RESPAWN_S, "out_back",
                           on_done=lambda *_: self._set_phase("hold"))
            self.audio.sfx("whoosh", 0.5, speed=1.2)
            self.floater(script()["s6.next"].format(item=C.S6_ITEMS[kind]["label"]), C.CX + 520, 760, C.GOLD, 34)
        self.tweens.after(0.15, arrive)

    def _set_phase(self, p):
        self.phase, self.phase_t = p, 0.0

    def drop(self):
        """SPACE: let go. The ingredient keeps a little of the hand's sideways speed (S6_INHERIT)."""
        if self.state != "play" or self.phase != "hold" or not self.held:
            return
        x, y = self._held_pos()
        self.falling = self.stack.drop(self.held.kind, x, y, self.hand_v * C.S6_INHERIT, self.hand_ang * C.S6_HELD_TILT)
        self.held = None
        self._set_phase("fall")
        self.audio.sfx("whoosh_flick", 0.5, speed=1.0 + C.S6_DROP_PITCH_STEP * self.step_i)

    def _update_danger(self, dt):
        """Warn before the fall: a leaning tower creaks, and the screen edges glow red (draw_ui)."""
        raw = min(1.0, self.stack.danger() + abs(self.wobble.value) * C.S6_DANGER_WOBBLE)
        self.danger += (raw - self.danger) * min(1.0, dt * 6)
        self.creak_t -= dt
        if self.danger > C.S6_DANGER_WARN and self.creak_t <= 0:
            self.audio.sfx("creak", 0.4 + 0.5 * self.danger, speed=random.uniform(0.85, 1.2))
            self.creak_t = C.S6_CREAK_EVERY * (1.3 - self.danger)

    def _draw_danger(self):
        k = clamp((self.danger - C.S6_DANGER_WARN) / (1 - C.S6_DANGER_WARN)) if self.state == "play" else 0.0
        if k <= 0:
            return
        a = int(C.S6_DANGER_GLOW * k * (0.7 + 0.3 * math.sin(self.real_t * 12)))
        for i in range(6):                              # soft red frame: stacked strips fading inwards
            w, col = 26 * (i + 1), (255, 40, 40, a // (i + 2))
            arcade.draw_lbwh_rectangle_filled(0, 0, w, C.H, col)
            arcade.draw_lbwh_rectangle_filled(C.W - w, 0, w, C.H, col)
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, w, col)
            arcade.draw_lbwh_rectangle_filled(0, C.H - w, C.W, w, col)

    def _judge(self, layer):
        verdict, dx = self.stack.judge(layer)
        self.falling = None
        x, y = layer.body.position
        if verdict == "miss":
            self._miss(x, y)
            return
        # accepted: squash, crumbs, wobble proportional to how far off-centre it landed
        layer.squash.kick(10)
        self.wobble.kick(dx * C.S6_WOBBLE_KICK)
        self.audio.sfx("food_squish_sound", 0.9, speed=random.uniform(0.9, 1.1))
        self.particles.burst("crumb", x, layer.top, 14)
        self.rig.shake(0.12)
        if verdict == "perfect":
            self.perfects += 1
            self.particles.burst("ring", x, layer.top, 26)
            self.floater(random.choice(script()["s6.perfect"]), x, layer.top + 120, C.GOLD, 54)
            self.audio.sfx("chime", 0.6, speed=1.25)
            S.add_hype(1)
        else:
            self.goods += 1
            self.floater(random.choice(script()["s6.good"]), x, layer.top + 120, (255, 255, 255), 42)
        self.period *= 1 - C.S6_SWING_SPEEDUP           # the hand gets faster (docs/03: +6% per drop)
        self.step_i += 1
        if self.step_i >= len(self.order):
            self._win()
        else:
            self._fetch()

    def _miss(self, x, y):
        self.misses += 1
        self.miss_pips[self.misses - 1].kick(14)
        self.flash.v = 0.6
        self.tweens.to(self.flash, "v", 0.0, 0.4)
        self.rig.shake(0.35)
        self.audio.sfx("fail_soft", 0.9)
        self.particles.burst("crumb", x, y, 10)
        self.floater(script()["s6.miss"].format(n=self.misses, max=C.S6_MAX_MISSES), x, y + 160, C.RED, 48)
        S.add_hype(-2)
        if self.misses >= C.S6_MAX_MISSES:
            self.state, self.state_t = "lost", 0.0
            self._jingle("fail")
        else:
            self._fetch()                               # same ingredient again

    def _check_topple(self):
        if not self.stack.toppled():
            return
        self.state, self.state_t = "topple", 0.0
        self.stack.collapse(self.wobble.value * 20 + random.choice((-1, 1)) * 180)
        self.held = None
        self.slow_mo(0.35, 1.2)
        self.rig.shake(0.8)
        self.audio.sfx("tray_clatter", 0.9)
        self.audio.sfx("topple_crash", 1.0)
        self.audio.meme("topple")
        self.particles.burst("dust", C.S6_STACK_X, C.S6_TABLE_TOP + 20, 30)
        self.tweens.after(0.4, lambda: self._jingle("fail"))
        self.floater(script()["s6.topple"], C.S6_STACK_X, 760, C.RED, 70)
        self.postfx.pulse((255, 60, 50), 0.7, 0.9)       # red flash round the screen edge
        self.cast["xuexian"].pose = "panic"
        S.add_hype(-3)

    # ---------------------------------------------------------------- sauce: trace the zigzag
    def _start_sauce(self):
        """Zigzag checkpoints just above the top layer (stored relative to that layer so they ride the wobble)."""
        self._set_phase("sauce")
        self.hand_in.v = 0.0
        top = self.stack.top_layer
        n, w, h = C.S6_SAUCE_POINTS, C.S6_SAUCE_W, C.S6_SAUCE_H
        lift = top.half_h + C.S6_SAUCE_LIFT
        self.sauce_pts = [(-w / 2 + w * i / (n - 1), lift + (h / 2 if i % 2 else -h / 2)) for i in range(n)]
        self.sauce_hit = [False] * n
        self.sauce_cov = 0.0
        self.mouse[2] = False
        self.audio.sfx("pop", 0.7)

    def _sauce_world(self):
        top = self.stack.top_layer
        bx, by = top.body.position
        return [(bx + px, by + py) for px, py in self.sauce_pts]

    def _nozzle(self):
        return self.mouse[0], self.mouse[1]

    def _update_sauce(self, dt):
        squeezing = self.mouse[2]
        nx, ny = self._nozzle()
        top = self.stack.top_layer
        bx, by = top.body.position
        if squeezing:
            # the stream lands on the burger: record where it hits (clamped to the top of the layer)
            lx = clamp(nx - bx, -C.S6_SAUCE_W / 2 - 30, C.S6_SAUCE_W / 2 + 30)
            # the line lies ON the top layer: keep a flattened copy of the zigzag's up/down motion
            wave = clamp(ny - 60 - by - top.half_h - C.S6_SAUCE_LIFT, -C.S6_SAUCE_H / 2, C.S6_SAUCE_H / 2)
            ly = top.half_h + 4 + wave * 0.25
            if not top.sauce or math.hypot(lx - top.sauce[-1][0], ly - top.sauce[-1][1]) > 6:
                top.sauce.append((lx, ly))
            self.particles.burst("sauce", nx, ny - 40, 2)
            for i, (px, py) in enumerate(self._sauce_world()):
                if not self.sauce_hit[i] and math.hypot(px - nx, py - (ny - 60)) < C.S6_SAUCE_RADIUS:
                    self.sauce_hit[i] = True
                    self.particles.burst("ring", px, py, 8)
                    self.audio.sfx("tick_timer", 0.5, speed=1 + 0.08 * i)
            if self.squirt is None:
                self.squirt = self.audio.loop("sauce_squirt", "sfx", 0.6) or True   # True = playing silently (no audio device)
        elif self.squirt is not None:
            self._stop_squirt()
        self.sauce_cov = sum(self.sauce_hit) / len(self.sauce_hit)
        if all(self.sauce_hit) or self.phase_t > C.S6_SAUCE_TIME:
            self._end_sauce()

    def _stop_squirt(self):
        if self.squirt not in (None, True):
            self.audio.stop(self.squirt, 0.1)
        self.squirt = None

    def _end_sauce(self):
        self._stop_squirt()
        self.mouse[2] = False
        pct = int(round(self.sauce_cov * 100))
        top = self.stack.top_layer
        self.floater(script()["s6.sauce_done"].format(pct=pct), top.body.position.x, top.top + 160,
                     C.GOLD if self.sauce_cov >= C.S6_SAUCE_GOOD else (255, 255, 255), 50)
        self.audio.sfx("food_squish_sound", 0.7, speed=1.3)
        S.add_hype(2 if self.sauce_cov >= C.S6_SAUCE_GOOD else 0)
        self.step_i += 1
        self._fetch()

    # ---------------------------------------------------------------- distraction: Jayvee drums the table
    def _update_drums(self, dt):
        if len(self.stack.layers) < C.S6_DRUM_AFTER or self.phase == "sauce":
            return
        jay = self.cast["jayvee"]
        if self.drum_warn >= 0:
            self.drum_warn += dt
            # a drum fill: fists up / fists DOWN on the table, S6_DRUM_BEAT_HZ times a second
            beat = int(self.drum_warn * C.S6_DRUM_BEAT_HZ)
            down = beat % 2 == 1
            jay.frame = self._drum_frame(down)
            if beat != self.drum_beat:
                self.drum_beat = beat
                if down:
                    self._drum_tap()
            if self.drum_warn >= C.S6_DRUM_WARN:     # the last, biggest BANG shoves the tower
                self.drum_warn, self.drum_beat = -1.0, -1
                jay.frame, jay.pose = self._drum_frame(True), "idle"
                self.tweens.after(C.S6_DRUM_HOLD_LAST, lambda: setattr(jay, "frame", None))
                self._drum_tap(big=True)
                self.stack.shove(random.choice((-1, 1)) * C.S6_DRUM_IMPULSE)
                self.wobble.kick(random.choice((-1, 1)) * 25)
                self.rig.shake(0.3)
            return
        self.drum_next -= dt
        if self.drum_next <= 0:
            self.drum_next = random.uniform(*C.S6_DRUM_EVERY)
            self.drum_warn, self.drum_beat = 0.0, -1
            self.audio.sfx("drumroll", 0.5)
            jx, jy = self.cast["jayvee"].head
            self.floater(script()["s6.drum"], jx + 80, jy + 30, (120, 190, 255), 30)

    @staticmethod
    def _drum_frame(down):
        """Jayvee's drumming pose: the requested drum art once delivered, else fists up (excited) /
        hands down on the table edge (hungry) from the existing approved poses."""
        from ..core.assets import get_assets
        ids = C.S6_DRUM_FRAMES["down" if down else "up"]
        return next((a for a in ids if get_assets().has(a)), ids[-1])

    def _drum_tap(self, big=False):
        """One fist hit on the table: thump, tiny camera bump, plates rattle, the burger shivers, crumbs."""
        jx = self.cast["jayvee"].x
        for dx in C.S6_DRUM_FIST_DX:
            x, y = jx + dx, C.S6_TABLE_TOP + C.S6_DRUM_TAP_DY
            self.taps.append(dict(x=x, y=y, t=0.0, big=big))
            self.particles.burst("crumb", x, y, 8 if big else 3)
        self.audio.sfx("thunk", 0.9 if big else 0.55, speed=random.uniform(0.85, 1.15) * (0.8 if big else 1.0))
        self.rig.shake(C.S6_DRUM_TAP_SHAKE * (3 if big else 1))
        self.rattle = 1.0
        self.cast["jayvee"].hop.kick(-6)
        if not big and self.stack.layers:
            self.wobble.kick(random.choice((-1, 1)) * C.S6_DRUM_TAP_WOBBLE)

    def _draw_taps(self):
        """Impact bursts where Jayvee's fists hit the table: short lines flying out + a squashed ring."""
        for tp in self.taps:
            u = tp["t"] / C.S6_DRUM_TAP_LIFE
            a = int(255 * (1 - u))
            size = (70 if tp["big"] else 44) * (0.5 + out_cubic(u))
            arcade.draw_ellipse_outline(tp["x"], tp["y"], size * 1.6, size * 0.4, (255, 250, 230, a), 4)
            for i in range(7):                          # fan of lines, upwards
                ang = math.radians(20 + i * 23.3)
                r0, r1 = size * 0.55, size * 0.55 + (26 if tp["big"] else 16)
                c, sn = math.cos(ang), math.sin(ang)
                arcade.draw_line(tp["x"] + c * r0, tp["y"] + sn * r0 * 0.7, tp["x"] + c * r1, tp["y"] + sn * r1 * 0.7,
                                 (255, 250, 230, a), 5 if tp["big"] else 3)

    # ---------------------------------------------------------------- win
    def _win(self):
        self.state, self.state_t = "win", 0.0
        self.win = True
        self.held = None
        self.hand_in.v = 0.0
        self.tweens.to(self.hand_in, "v", 1.0, 0.6, "in_back")
        drops = sum(1 for k in C.S6_ORDER if k != "sauce")
        nonperfect = (drops - self.perfects) / drops
        q = 1 - C.S6_Q_MISS * self.misses - C.S6_Q_NONPERFECT * nonperfect - C.S6_Q_SAUCE * (1 - self.sauce_cov)
        self.quality = clamp(q)
        S.burger_quality = self.quality                 # hand-off state for DiningView (docs/03 D4)
        self.stars = next(s for lim, s in C.S6_STARS_BY_QUALITY if self.quality >= lim)
        self.banner = dict(text=script()["s6.win_banner"], t=0.0)
        self.burger_pop.v = 0.0
        self.tweens.to(self.burger_pop, "v", 1.0, 0.6, "out_elastic")
        self._jingle("win")
        top = self.stack.top_layer
        self.particles.burst("confetti", C.S6_STACK_X, top.top + 100, 120)
        self.particles.burst("ring", C.S6_STACK_X, top.top - 100, 40)
        self.rig.push_in(1.1, 0.8, focus=(C.S6_STACK_X, 420))
        self.cast["jayvee"].pose = "excited"
        self.cast["jayvee"].hop.kick(25)
        self.cast["xuexian"].hop.kick(15)
        self.tweens.after(1.4, lambda: self.dialogue.play_key("s6.win", {"Jayvee": C.S6_JAYVEE_BUBBLE}, on_done=self._start_drink))

    # ---------------------------------------------------------------- part 2: pour the Coke
    def _start_drink(self):
        """The cup and the Coke bottle come in next to the burger; Jayvee asks for his drink."""
        self.state, self.state_t = "drink", 0.0
        self.drink = DrinkPour(self)
        self.rig.pull_out(0.7)                          # back to the full table after the burger close-up
        if self.hud.header:                             # the HUD objective changes to the drink
            self.hud.header = (*self.hud.header[:2], script()["s6.drink_objective"])
        self.banner = dict(text=script()["s6.drink_banner"], t=0.0)
        self.audio.sfx("whoosh", 0.6)
        self._music("play")
        self.cast["jayvee"].pose = "idle"
        self.dialogue.play_key("s6.drink_intro", {"Jayvee": C.S6_JAYVEE_BUBBLE})

    def _update_drink(self, dt):
        d = self.drink
        if self.demo and not self.dialogue.busy:
            d.bot(dt, self.mouse)
        d.update(dt, self.mouse[0])
        if d.state == "spilled":
            self._drink_spilled()
        elif d.state == "done":
            self._drink_done()
        elif d.state == "pour" and d.flow == 0 and not d.holding and 0.05 < d.total < C.S6_DRINK_OK[0]:
            self.low_t += dt                            # stopped too early: nudge the player
            if self.low_t > 1.5:
                self.low_t = -2.0
                self.floater(script()["s6.drink_low"], d.cup_x, d.cup_bottom + 330, (140, 190, 255), 40)
        else:
            self.low_t = 0.0

    def _drink_done(self):
        d = self.drink
        self.state, self.state_t = "served", 0.0
        d.stop()
        perfect = d.perfect
        self.floater(script()["s6.drink_perfect" if perfect else "s6.drink_ok"], d.cup_x, d.cup_bottom + 340,
                     C.GOLD if perfect else (255, 255, 255), 54)
        self.particles.burst("ring", d.cup_x, d.cup_bottom + 260, 30)
        self.particles.burst("confetti", d.cup_x, d.cup_bottom + 300, 60)
        self.audio.sfx("chime", 0.8, speed=1.2)
        S.add_hype(C.S6_DRINK_HYPE["perfect" if perfect else "ok"])
        self.cast["jayvee"].pose = "excited"
        self.cast["jayvee"].hop.kick(25)
        self.tweens.after(1.0, lambda: self.dialogue.play_key("s6.drink_win", {"Jayvee": C.S6_JAYVEE_BUBBLE}, on_done=self._leave))

    def _drink_spilled(self):
        """Coke all over the table: game over (Sean asked for it to be strict)."""
        self.state, self.state_t = "spill", 0.0
        self.drink.stop()
        self.audio.stop_track()
        self.audio.sfx("splash", 1.0)
        self.audio.sfx("fail_soft", 0.9)
        self.audio.meme("spill")
        self.rig.shake(0.5)
        self.slow_mo(0.4, 1.0)
        self.flash.v = 0.6
        self.tweens.to(self.flash, "v", 0.0, 0.5)
        self.floater(script()["s6.drink_spill"], self.drink.cup_x, 760, C.RED, 70)
        self.postfx.pulse((255, 60, 50), 0.7, 0.9)
        self.cast["xuexian"].pose = "panic"
        S.add_hype(-3)
        self.tweens.after(0.5, lambda: self._jingle("fail"))

    def _leave(self):
        self.flow.complete(6, stars=self.stars, hype=C.S6_HYPE_PER_STAR * self.stars)

    # ---------------------------------------------------------------- demo bot
    def _bot(self, dt):
        """Drops when the ingredient would land on the column (it predicts the drift), traces the sauce."""
        if self.phase == "hold" and self.held and self.phase_t > 0.4:
            x, y = self._held_pos()
            _, h = self.held.size()
            fall = max(1.0, y - (self.stack.top_layer.top + self.held.spec["box"][1] / 2))
            t_fall = math.sqrt(2 * fall / C.S6_GRAVITY)
            land = x + self.hand_v * C.S6_INHERIT * t_fall
            off = land - self.stack.top_layer.body.position.x
            if self.bot_miss and self.step_i == C.S6_BOT_MISS_AT:
                if 150 < abs(off) < 190:                    # throw this one wide on purpose (shows the miss path)
                    self.bot_miss = False
                    self.drop()
            elif abs(off) < C.S6_BOT_TOLERANCE:
                self.drop()
        elif self.phase == "sauce":
            pts = self._sauce_world()
            i = min(len(pts) - 1, sum(self.sauce_hit))
            tx, ty = pts[i][0], pts[i][1] + 60
            mx, my = self.mouse[0], self.mouse[1]
            d = math.hypot(tx - mx, ty - my)
            step = min(d, 700 * dt)
            if d > 0:
                self.mouse[0], self.mouse[1] = mx + (tx - mx) / d * step, my + (ty - my) / d * step
            self.mouse[2] = self.phase_t > 0.6

    def floater(self, text, x, y, color, size=36):
        self.floaters.append(dict(text=text, x=x, y=y, t=0.0, color=color, size=size, k=len(self.floaters) % 6))

    # ================================================================ drawing (world space)
    def draw_world(self):
        arcade.draw_texture_rect(tex("bg_dining2"), arcade.LBWH(-40, -20, C.W + 80, C.H + 40))
        self._draw_easel()
        for c in self.cast.values():
            c.draw()
        arcade.draw_texture_rect(self.fg, arcade.LBWH(-20, C.S6_TABLE_TOP - C.S6_FG_CROP, C.W + 40, C.S6_FG_CROP))
        self._draw_mat_and_ghost()
        self._draw_taps()
        self._draw_plate()
        if self.drink:
            self.drink.draw_back()                      # puddles go under everything on the table
        self._draw_stack()
        self._draw_hand()
        if self.drink:
            self.drink.draw()
        self._draw_floaters()

    def _draw_easel(self):
        x, y, s = C.S6_EASEL
        y += math.sin(self.time * 0.8) * 2                  # board and picture bob together
        draw_tex("easel_board", x, y, s)
        ox, oy, bs = C.S6_EASEL_BURGER
        glow = 0.5 + 0.5 * math.sin(self.time * 3)
        if self.win:
            arcade.draw_circle_filled(x + ox, y + oy, C.S6_EASEL_GLOW_R + glow * 15, (255, 230, 120, 70))
        draw_tex("big_mac", x + ox, y + oy, bs)

    def _draw_mat_and_ghost(self):
        mx, my, ms = C.S6_MAT
        draw_tex("burger_mat", mx, my, ms)
        # target: a faint Big Mac standing where the burger should be built (docs/16: ghost outline)
        if self.state not in ("win",):
            t = tex("big_mac")
            sx, sy = C.S6_GHOST_SCALE                    # sized to the real ingredients, not the poster
            pulse = 1 + 0.4 * math.sin(self.time * 3)
            arcade.draw_texture_rect(t, arcade.XYWH(C.S6_STACK_X, C.S6_SURFACE_Y + t.height * sy / 2 - 8, t.width * sx, t.height * sy),
                                     alpha=int(C.S6_GHOST_ALPHA * pulse))

    def _draw_plate(self):
        """One small plate per ingredient kind on the table; each holds what is still to come of that kind
        (side-view art, the same picture the hand drops) and empties as the hand takes them."""
        k = self.intro_drop["plate"].v
        drop = (1 - k) * 700                            # the plates land on the table in the intro
        left = self._waiting_counts()
        sw, sh, sa = C.S6_PLATE_SHADOW
        for i, (kind, x, y0) in enumerate(C.S6_PLATES):
            y = y0 + math.sin(self.time * 70 + i * 1.7) * C.S6_DRUM_RATTLE * self.rattle   # rattles when Jayvee drums
            arcade.draw_ellipse_filled(x, y - 14, sw * k, sh * k, (0, 0, 0, int(sa * k)))
            draw_tex("plate", x, y + drop, C.S6_PLATE_SCALE)
            t = item_tex(C.S6_ITEMS[kind])
            s = C.S6_PLATE_ITEM_W / t.width
            h = t.height * s
            for j in range(left.get(kind, 0)):         # sits ON the plate; a second one sits on the first
                cy = y + C.S6_PLATE_SEAT + h / 2 + j * h * C.S6_PLATE_STACK + drop
                arcade.draw_texture_rect(t, arcade.XYWH(x, cy, t.width * s, h))
        if self.phase != "sauce" and "sauce" in self.order[self.step_i:]:
            sx, sy, ss = C.S6_SAUCE_STAND
            sy += math.sin(self.time * 63) * C.S6_DRUM_RATTLE * self.rattle
            draw_tex("sauce_bottle", sx, sy + (1 - self.intro_drop["sauce"].v) * 700, ss)

    def _waiting_counts(self):
        """How many of each ingredient are still on the plates (the one in the hand has left already)."""
        start = self.step_i + (0 if self.state in ("intro", "card") else 1)
        if self.state == "play" and self.phase == "fetch" and self.held is None:
            start = self.step_i                         # the hand has not picked it up yet
        counts = {}
        for kind in self.order[start:]:
            counts[kind] = counts.get(kind, 0) + 1
        return counts

    @staticmethod
    def _icon(kind):
        """Picture for the plate and the order bar (falls back while new art is not delivered)."""
        if kind == "sauce":
            return "sauce_bottle"
        from ..core.assets import get_assets
        sp = C.S6_ITEMS[kind]
        return sp["icon"] if get_assets().has(sp["icon"]) else sp.get("fallback", sp["icon"])

    def _draw_stack(self):
        pivot = (C.S6_STACK_X, C.S6_SURFACE_Y)
        n = len(self.stack.layers)
        pop = 1 + 0.25 * math.sin(self.burger_pop.v * math.pi) if self.win else 1.0
        for i, l in enumerate(self.stack.layers):
            frac = i / max(1, n - 1)
            l.draw(extra_deg=self.wobble.value * C.S6_WOBBLE_DEG * frac * 0.1, pivot=pivot, pop=pop)
        for l in self.stack.loose:
            l.draw()
        if self.held and self.state == "play":          # shadow under the held item = where it will land
            x, _ = self._held_pos()
            top = self.stack.top_layer.top
            near = clamp(1 - abs(x - self.stack.top_layer.body.position.x) / 300)
            arcade.draw_ellipse_filled(x, top + 4, 200, 24, (0, 0, 0, int(40 + 60 * near)))

    def _draw_hand(self):
        if self.state not in ("play", "win"):
            return
        if self.phase == "sauce":
            self._draw_sauce_hand()
            return
        x, y = self.hand_xy
        if self.held:
            hx, hy = self._held_pos()
            self._draw_held(hx, hy)
        t = tex(self._hold_tex() if self.held else "hand_open")
        s = C.S6_HAND_SCALE
        w, h = t.width * s, t.height * s
        cx, cy = rot(0, h / 2, x, y, self.hand_ang)     # (x, y) = bottom of the fist
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), angle=-self.hand_ang)

    def _draw_held(self, x, y):
        sp = self.held.spec
        t = item_tex(sp)
        w = t.width * sp["scale"]
        h = sp["draw_h"] or t.height * sp["scale"]
        sway = math.sin(self.time * 6) * 2                  # a little dangle while it swings
        arcade.draw_texture_rect(t, arcade.XYWH(x, y, w, h), angle=-(self.hand_ang * C.S6_HELD_TILT + sway))

    @staticmethod
    def _hold_tex():
        """Hand art while holding: the pinching hand once it is delivered, the closed fist until then."""
        from ..core.assets import get_assets
        return next((t for t in C.S6_HAND_HOLD_TEX if get_assets().has(t)), C.S6_HAND_HOLD_TEX[-1])

    def _draw_sauce_hand(self):
        """Sauce step: the guide zigzag, the bottle upside down in the hand, following the mouse."""
        pts = self._sauce_world()
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            for j in range(8):                          # dashed guide
                u0, u1 = j / 8, (j + 0.5) / 8
                arcade.draw_line(ax + (bx - ax) * u0, ay + (by - ay) * u0, ax + (bx - ax) * u1, ay + (by - ay) * u1,
                                 (255, 255, 255, 200), 4)
        for i, (px, py) in enumerate(pts):
            col = (120, 230, 120) if self.sauce_hit[i] else (255, 214, 60)
            r = 12 + (0 if self.sauce_hit[i] else 3 * math.sin(self.time * 6 + i))
            arcade.draw_circle_filled(px, py, r + 4, C.BLACK)
            arcade.draw_circle_filled(px, py, r, col)
        nx, ny = self._nozzle()
        if self.mouse[2]:                               # the stream from the nozzle to the burger
            arcade.draw_line(nx, ny, nx + math.sin(self.time * 30) * 3, ny - 60, C.S6_SAUCE_COLOR, 9)
        bt = tex("sauce_bottle")
        bs = C.S6_SAUCE_STAND[2]
        squeeze = 0.92 if self.mouse[2] else 1.0
        arcade.draw_texture_rect(bt, arcade.XYWH(nx, ny + bt.height * bs / 2, bt.width * bs * (2 - squeeze), bt.height * bs * squeeze), angle=180)
        ht = tex("hand_bottle")
        s = C.S6_HAND_SCALE
        arcade.draw_texture_rect(ht, arcade.XYWH(nx, ny + bt.height * bs * 0.75 + ht.height * s / 2 - 60, ht.width * s, ht.height * s))

    def _draw_floaters(self):
        for f in self.floaters:
            u = f["t"] / 1.3
            a = int(255 * clamp(2 - u * 2))
            y = f["y"] + out_cubic(u) * 90
            for dx, dy, col in ((4, -4, (20, 16, 24, a)), (0, 0, (*f["color"][:3], a))):
                t = self.text.get(f"fl{f['k']}_{f['size']}", f["text"], f["size"], col, anchor_x="center", font_name=C.FONT_BOLD)
                t.color = col
                t.x, t.y = f["x"] + dx, y + dy
                t.draw()

    # ================================================================ UI (screen space)
    def draw_ui(self):
        if self.flash.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (255, 60, 60, int(110 * self.flash.v)))
        self._draw_danger()
        if self.state == "drink":
            self._draw_drink_hint()
            self._draw_banner()
        if self.state in ("play", "win", "topple", "lost"):
            self._draw_order()
            self._draw_misses()
            self._draw_hints()
            self._draw_banner()
        if self.state == "card":
            self._draw_card()

    def _draw_drink_hint(self):
        d = self.drink
        if d.state != "pour" or d.total >= C.S6_DRINK_OK[0] or self.dialogue.busy:
            return
        hx, hy = C.S6_DRINK_HINT
        y = hy + math.sin(self.time * 4) * 4
        outlined_rounded_rect(hx, y, 720, 64, 26, (255, 214, 60), C.BLACK, 5)
        self.text.draw("drink_hint", script()["s6.drink_hint"], hx, y - 12, 24, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)

    def controls(self):
        """Bottom pill: the drink step has its own controls."""
        if self.state == "drink" and not self.dialogue.busy:
            return script()["s6.drink_controls"]
        return super().controls()

    def _draw_order(self):
        """Order queue (docs/03): the Big Mac recipe, current item highlighted, done items ticked."""
        cx, y = C.S6_ORDER_PANEL
        gap = C.S6_ORDER_GAP
        x0 = cx - (len(self.order) - 1) * gap / 2
        outlined_rounded_rect(cx, y, len(self.order) * gap + 24, 96, 22, (255, 250, 232, 235), C.BLACK, 5)
        for i, kind in enumerate(self.order):
            x = x0 + i * gap
            done, cur = i < self.step_i, i == self.step_i and self.state == "play"
            if cur:
                outlined_rounded_rect(x, y, gap - 10, 80, 16, (255, 214, 60), C.BLACK, 4)
            tid = self._icon(kind)
            t = tex(tid)
            s = 64 / max(t.width, t.height)
            bob = math.sin(self.time * 6) * 4 if cur else 0
            arcade.draw_texture_rect(t, arcade.XYWH(x, y + bob, t.width * s, t.height * s), alpha=110 if done else 255)
            if done:
                arcade.draw_line(x - 22, y - 2, x - 6, y - 18, (40, 170, 60), 8)
                arcade.draw_line(x - 6, y - 18, x + 26, y + 20, (40, 170, 60), 8)

    def _draw_misses(self):
        for i, p in enumerate(self.miss_pips):
            x, y = C.S6_MISS_PIPS[0] + i * 70, C.S6_MISS_PIPS[1]
            r = 26 + p.value
            arcade.draw_circle_filled(x, y, r + 5, C.BLACK)
            arcade.draw_circle_filled(x, y, r, C.RED if i < self.misses else (90, 80, 80))
            if i < self.misses:
                arcade.draw_line(x - 12, y - 12, x + 12, y + 12, (255, 255, 255), 6)
                arcade.draw_line(x - 12, y + 12, x + 12, y - 12, (255, 255, 255), 6)

    def _draw_hints(self):
        if self.state == "play" and self.phase == "sauce":        # stays up for the whole sauce step
            hx, hy = C.S6_SAUCE_HINT
            y = hy + math.sin(self.time * 4) * 4
            left = max(0.0, C.S6_SAUCE_TIME - self.phase_t)
            outlined_rounded_rect(hx, y, 600, 64, 26, (255, 214, 60), C.BLACK, 5)
            self.text.draw("sauce_hint", f"{script()['s6.sauce_prompt']}  {left:0.0f}", hx, y - 12, 24, C.BLACK,
                           anchor_x="center", font_name=C.FONT_BOLD)
            return
        if C.DIALOGUE_BAR or self.state != "play" or self.hint_t > 6.0:   # team look: the bottom hint pill (Scene.controls)
            return
        a = clamp(6.0 - self.hint_t)
        for i, line in enumerate(script()["s6.hints"]):
            y = 560 - i * 70 + math.sin(self.time * 4 + i) * 4
            outlined_rounded_rect(C.CX + 560, y, 440, 54, 24, (255, 250, 232, int(235 * a)), (20, 16, 24, int(255 * a)), 5)
            self.text.draw(f"hint{i}", line, C.CX + 560, y - 12, 24, (20, 16, 24, int(255 * a)), anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_banner(self):
        b = self.banner
        dur = 2.2
        if b["t"] < dur:
            u = b["t"] / dur
            slide = (1 - out_cubic(min(1.0, u * 3))) * -1300 + smoothstep((u - 0.75) / 0.25) * 1300
            size = b.get("size", 64)
            outlined_rounded_rect(C.CX + slide, 840, 1000, 120, 30, (255, 214, 60), C.BLACK, 7)
            self.text.draw(f"banner{size}", b["text"], C.CX + slide, 840 - size * 0.4, size, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        if self.win and self.state == "win" and b["t"] > 0.5:
            for i in range(3):
                pop = out_cubic(clamp((b["t"] - 0.5 - i * 0.18) * 4))
                if pop > 0:
                    draw_star(C.CX + (i - 1) * 120, 700, 44 * pop, C.GOLD if i < self.stars else (90, 80, 90))

    def _draw_card(self):
        sc = script()["s6.card"]
        k = max(0.01, self.card_pop.v)
        cx, cy, w, h = C.CX, C.CY + 70, 1160 * k, 650 * k
        outlined_rounded_rect(cx, cy, w, h, 34, (255, 250, 232), C.BLACK, 8)
        if k < 0.95:
            return
        arcade.draw_lbwh_rectangle_filled(cx - w / 2 + 8, cy + h / 2 - 96, w - 16, 90, C.RED)
        self.text.draw("c_title", sc["title"], cx, cy + h / 2 - 76, 48, (255, 255, 255), anchor_x="center", font_name=C.FONT_BOLD)
        self.text.draw("c_intro", sc["intro"], cx, cy + h / 2 - 150, 32, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        for i, (line, icon) in enumerate(zip(sc["controls"], ("hand_grip", "patty_side", "sauce_bottle"))):
            y = cy + 110 - i * 96
            t = tex(icon)
            draw_tex(icon, cx - w / 2 + 110, y, 84 / max(t.width, t.height))
            tx = self.text.get(f"c_l{i}", line, 25, C.BLACK, width=int(w - 280), multiline=True, font_name=C.FONT_BOLD)
            tx.x, tx.y, tx.anchor_y = cx - w / 2 + 200, y + 34, "top"
            tx.draw()
        tx = self.text.get("c_rule", sc["rule"], 23, (90, 30, 30), width=int(w - 100), multiline=True, italic=True, font_name=C.FONT)
        tx.x, tx.y, tx.anchor_y = cx - w / 2 + 50, cy - 175, "top"
        tx.draw()
        by = cy - h / 2 - 62 + math.sin(self.time * 5) * 5
        outlined_rounded_rect(cx, by + 10, 620, 66, 30, (255, 214, 60), C.BLACK, 6)
        self.text.draw("c_go", sc["go"], cx, by - 4, 30, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)

    # ================================================================ input
    def _world_mouse(self, x, y):
        p = self.camera.unproject((x, y))           # world camera drifts / shakes: unproject through it
        self.mouse[0], self.mouse[1] = p.x, p.y

    def on_press(self, x, y):
        if self.state == "card":
            self._go()

    def on_mouse_press(self, x, y, button, modifiers):
        super().on_mouse_press(x, y, button, modifiers)
        self._world_mouse(x, y)
        if self.state == "play" and self.phase == "sauce":
            self.mouse[2] = True
        if self.state == "drink" and not self.dialogue.busy:
            self.drink.press()

    def on_mouse_release(self, x, y, button, modifiers):
        self.mouse[2] = False
        if self.drink:
            self.drink.release()

    def on_key_release(self, symbol, modifiers):
        if self.drink and symbol in KEYS_DROP:
            self.drink.release()

    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        self._world_mouse(x, y)

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self._world_mouse(x, y)

    def on_key_scene(self, sym):
        if self.state == "card" and sym in (K.SPACE, K.ENTER, K.RETURN):
            self._go()
            return
        if sym in KEYS_DROP:
            if self.state == "drink":                   # SPACE also tips the bottle (hold)
                self.drink.press()
            else:
                self.drop()
