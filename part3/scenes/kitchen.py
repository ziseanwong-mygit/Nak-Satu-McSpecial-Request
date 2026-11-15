"""S3 - Kitchen Rush (Milestone A). Three stations, order tickets, 2 waves, shift timer, win / fail + retry.

State machine:  intro (dialogue) -> card (how to play) -> countdown -> play -> end (win | fail)
Inside `play`:  waves print tickets on the rail; stations produce items; items fly to the ticket lines.

The scene owns the mouse (all gameplay is mouse based). It hands the stations a `Mouse` snapshot
every frame; the demo bot (kitchen_bot.py) writes into the very same object.
"""
import json
import math
import random
import arcade
from .. import config as C
from ..state import S
from ..core.assets import get_assets
from ..core.draw import outlined_rounded_rect, rounded_rect, draw_star
from ..core.scene import Scene
from ..core.tween import Spring, Value, clamp, lerp, out_cubic, smoothstep
from ..core.animator import Animator
from .kitchen_stations import Fryer, Griddle, Soda, Mouse, draw_tex, rot, tex

_script_cache = None
_ANIM_MIRRORED: dict = {}               # flipped copies of mirror-able characters' frames (never Sean)


def script():
    """The S3 text from part3/data/dialogue.json (story text never lives in code, rule 7)."""
    global _script_cache
    if _script_cache is None:
        _script_cache = json.loads(C.DIALOGUE_JSON.read_text(encoding="utf-8"))
    return _script_cache


# ---------------------------------------------------------------- small helper objects
class Actor:
    """A standing character: swaps pose images by id, breathes, squashes, flaps its mouth while talking.
    Never mirrored (Sean's polo is asymmetric). Art is only moved/scaled, never edited (rule 5).
    Acting is procedural so it is smooth:
      walking   bob + lean follow how fast x is changing (so tweened entrances look like steps)
      talking   a smoothed `talk_amt` blends in a nod, a sway and tiny squash pulses, mouth flaps slowly
    """

    def __init__(self, name, x, feet_y, scale, color=(200, 200, 200), slide=False):
        self.name, self.x, self.feet_y, self.scale = name, x, feet_y, scale
        self.slide = slide              # S3 intro/outro: glide in and out standing still, no walk cycle (Sean, 15 Nov)
        self.pose = "idle"
        self.talking = False
        self.t = random.random() * 6
        self.squash = Spring(0.0, 0.0, 240, 10)
        self.alpha = 255
        self.visible = True
        self.talk_amt = 0.0
        self.walk = 0.0
        self.phase = 0.0
        self._lastx = x
        self.lean = 0.0
        self.anim = Animator(name, scale) if C.ANIM_ON else None   # revamp: picks walk frames / mouth / fades

    def update(self, dt):
        self.t += dt
        self.squash.update(dt)
        dx = self.x - self._lastx
        self._lastx = self.x
        if self.slide:
            dx_walk = 0.0                                 # sliding: the body is not stepping, so no bob / lean / walk frames
        else:
            dx_walk = dx
        speed = abs(dx_walk) / max(dt, 1e-3)
        self.walk += (clamp(speed / 500.0) - self.walk) * min(1.0, dt * 10)
        self.phase += abs(dx_walk) * 0.045                # one bob per ~70 px travelled
        self.lean = clamp(dx_walk / max(dt, 1e-3) / 900.0, -1, 1) * 4.0
        self.talk_amt += ((1.0 if self.talking else 0.0) - self.talk_amt) * min(1.0, dt * 8)
        if self.anim:
            self.anim.scale = self.scale
            self.anim.update(dt, dx_walk, self.talking)
            self._step_weight()

    # ---------------------------------------------------------------- revamp: weight on every step
    def _step_weight(self):
        """Classic animation principles on the Animator's events: anticipation (squash when a walk
        starts), a tiny squash on every footfall, a settle when it stops. Footfalls also kick up
        dust and play a quiet step, using the sound + particle systems of the scene on screen."""
        a = self.anim
        if a.started:
            self.squash.kick(-C.ANIM_START_SQUASH)
        if a.stopped:
            self.squash.kick(-C.ANIM_STOP_SETTLE)
        if not a.stepped or not self.visible or self.alpha <= 0:
            return
        self.squash.kick(-C.ANIM_STEP_SQUASH)
        try:
            view = arcade.get_window().current_view
        except Exception:                                  # no window (pure unit test): no fx
            return
        if C.ANIM_STEP_DUST and getattr(view, "particles", None):
            view.particles.burst("dust", self.x, self.feet_y + C.ANIM_DUST_DY, C.ANIM_DUST_N)
        if C.ANIM_STEP_SFX and getattr(view, "audio", None):
            view.audio.sfx(C.ANIM_STEP_SFX, C.ANIM_STEP_VOL, speed=random.uniform(*C.ANIM_STEP_PITCH))

    def _pose_scale(self, asset_id):
        """Some poses were drawn bigger/smaller by ChatGPT; CastActor corrects them (S12_POSE_SCALE)."""
        return 1.0

    def _layer_tex(self, asset_id, mirror):
        if not mirror or self.name in C.NO_FLIP:          # second guard: Sean is NEVER mirrored
            return tex(asset_id)
        key = asset_id + ":mirror"
        if key not in _ANIM_MIRRORED:
            _ANIM_MIRRORED[key] = tex(asset_id).flip_left_right()
        return _ANIM_MIRRORED[key]

    def _draw_anim(self):
        """Revamp draw: the same breathing / lean / nod maths as the old draw, but the image(s) come
        from the Animator. While cross-fading there are two layers in the SAME rectangle (all poses of a
        character share one canvas after prep_assets), the new one on top."""
        layers = self.anim.layers(self.pose)
        breathe, sq, bob, ang = self._body_params()
        for aid, mirror, k in layers:
            t = self._layer_tex(aid, mirror)
            s = self.scale * self._pose_scale(aid)
            fs = s * C.ANIM_FRAME_SCALE.get(aid, 1.0)            # frame normalising (edited art drawn smaller)
            w, h = t.width * fs * (1 - sq) / breathe, t.height * fs * (1 + sq) * breathe
            cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
            flipped = self._is_flipped(aid, mirror)
            cx = self.x + C.ANIM_FRAME_DX.get(aid, 0) * s * (-1 if flipped else 1)   # body lines up with idle
            alpha = int(clamp(self.alpha * k, 0, 255))
            if alpha > 0:
                arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), alpha=alpha, angle=ang)

    def _body_params(self):
        """(breathe, squash, bob, angle) of the body this frame: breathing, squash, step bob, nod and sway.
        Shared by the draw and by body_point(), so things held in the hands move exactly with the body."""
        a = self.anim
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        pulse = 0.0 if a.flapping else self.talk_amt * math.sin(self.t * 8.5) * 0.035   # a real mouth carries the speech
        sq = self.squash.value * 0.06 + pulse
        if a.frames_used:       # the drawn frames carry the leg motion: only a small dip on contact frames
            bob = -C.ANIM_CONTACT_DROP if a.contact else 0.0
        else:                   # no frames for this way (Sean walking left): the old step bob ("shuffle")
            bob = abs(math.sin(self.phase)) * 22 * self.walk
        bob += self.talk_amt * math.sin(self.t * 8.5 * 0.5) * 5
        sway = self.talk_amt * math.sin(self.t * 3.1) * 2.0
        balance = 0.0
        if self.pose == "carry":       # a full tray in the hands: hold still, only a slow balancing sway
            sway *= C.CARRY_TALK_SWAY
            balance = math.sin(self.t * C.CARRY_BALANCE_HZ * math.tau) * C.CARRY_BALANCE_DEG
        ang = math.sin(self.t * 1.3) * 0.7 + self.lean * self.walk + sway + balance
        return breathe, sq, bob, ang

    def body_point(self, px, py):
        """World position of a point of the shown image, given in sprite px from the feet point
        (px right of the centre line, py up from the feet), placed exactly like _draw_anim places the image
        (scale, squash, breathing, bob, rotation about the image centre)."""
        breathe, sq, bob, ang = self._body_params()
        aid = self.anim.shown[0] if self.anim.shown else f"{self.name}_{self.pose}"
        t = tex(aid)
        fs = self.scale * self._pose_scale(aid) * C.ANIM_FRAME_SCALE.get(aid, 1.0)
        sx, sy = fs * (1 - sq) / breathe, fs * (1 + sq) * breathe
        h = t.height * sy
        cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
        lx = px * sx
        ly = (py + C.S3_ACTOR_FEET_PAD) * sy - h / 2      # from the image centre (the feet pad is inside the image)
        return rot(lx, ly, self.x, cy, -ang)              # arcade's angle turns clockwise, rot() anti-clockwise

    def _is_flipped(self, asset_id, mirror):
        """True if _layer_tex draws this layer mirrored (the frame offset then points the other way)."""
        return bool(mirror) and self.name not in C.NO_FLIP

    def draw(self):
        if not self.visible:
            return
        if self.anim:
            self._draw_anim()
            return
        pose = self.pose
        if self.talking and pose == "idle" and math.sin(self.t * 8.5) > 0.1:
            pose = "talk"
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        pulse = self.talk_amt * math.sin(self.t * 8.5) * 0.035
        sq = self.squash.value * 0.06 + pulse
        t = tex(f"{self.name}_{pose}")
        w, h = t.width * self.scale * (1 - sq) / breathe, t.height * self.scale * (1 + sq) * breathe
        bob = abs(math.sin(self.phase)) * 22 * self.walk + self.talk_amt * math.sin(self.t * 8.5 * 0.5) * 5
        ang = math.sin(self.t * 1.3) * 0.7 + self.lean * self.walk + self.talk_amt * math.sin(self.t * 3.1) * 2.0
        cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
        arcade.draw_texture_rect(t, arcade.XYWH(self.x, cy, w, h), alpha=self.alpha, angle=ang)

    @property
    def head(self):
        return (self.x, self.feet_y + tex(f"{self.name}_idle").height * self.scale * 0.92)


class Line:
    def __init__(self, kind):
        self.kind, self.done, self.reserved, self.pop = kind, False, False, Spring(0, 0, 300, 10)


class Ticket:
    def __init__(self, tid, kinds, seconds):
        self.id = tid
        self.lines = [Line(k) for k in kinds]
        self.total = self.left = seconds
        self.x, self.y = C.S3_TICKET_SLOT_X0, C.H + 400        # drops in from above the screen
        self.state = "live"             # live | done | expired
        self.gone_t = 0.0
        self.pop = Spring(0.0, 0.0, 240, 9)
        self.panic = False

    @property
    def complete(self):
        return all(l.done for l in self.lines)


# ---------------------------------------------------------------- the scene
class KitchenScene(Scene):
    index = 3
    bg_color = (24, 22, 28)
    music_intensity = 0.35

    def __init__(self, flow, n=3):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        C_ = C
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.dt_real = 0.016
        self.mouse = Mouse()
        self.mouse.x, self.mouse.y = C.CX, C.CY
        self.flash = Value(0.0)             # red mistake flash
        self.green = Value(0.0)             # soft green pulse on a good delivery
        self.dim = Value(0.55)              # stations are dimmed while the cutscene talks
        self.shift_left = float(C.S3_SHIFT_SECONDS)
        self.mistakes = 0
        self.mistake_pips = [Spring(0, 0, 300, 9) for _ in range(C.S3_MAX_MISTAKES)]
        self.combo = self.best_combo = 0
        self.stock = {k: 0 for k in C.S3_STOCK_CAP}
        self.tickets: list[Ticket] = []
        self.flyers: list[dict] = []
        self.floaters: list[dict] = []
        self.puddles: list[dict] = []
        self.queue: list[tuple] = []        # orders of the current wave that have not been printed yet
        self.wave_i = -1
        self.spawn_t = 0.0
        self.next_id = 41                   # ticket numbers start like a busy shift
        self.banner = dict(text="", t=99.0)
        self.count_i, self.count_t = 3, 0.0
        self.shout_t, self.shout_text, self.shout_rise = 0.0, "", Value(0.0)
        self.shout_cd = 5.0
        self.last_tick = -1
        self.finished = False
        self.last_fail = "burnt"
        self.perfects = 0

        self._build_environment()
        self.fryer, self.griddle, self.soda = Fryer(self), Griddle(self), Soda(self)
        self.stations = (self.fryer, self.soda, self.griddle)

        # actors for the intro / boss shout (poses come from assets/gen by id)
        self.xue = Actor("xuexian", -300, -10, C.S3_ACTOR_SCALE, slide=True)
        self.sean = Actor("sean", C.W + 300, -10, C.S3_ACTOR_SCALE, slide=True)
        self.speaking_rigs = {"Xue Xian": self.xue, "Sean": self.sean}
        self.peek = Actor("xuexian", C.S3_PEEK_X, 0, C.S3_PEEK_SCALE)
        self.peek.pose = "panic"

        self.audio.loop("mcd_machine_sound", "amb", 0.30)       # required kitchen bed (docs/08), 0.30 in S3
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self.bot = None
        if self.demo:
            from .kitchen_bot import KitchenBot
            self.bot = KitchenBot(self)
        self._start_intro()

    def _build_environment(self):
        p = self.particles
        # steam leaking out of both vent hoods: the kitchen is never still
        for key in ("fryer", "griddle"):
            x = C.S3_STATION_X[key]
            p.emitter("steam", x, C.S3_HOOD_BOTTOM_Y - 20, 3.0, spread=(150, 5))
        self.puddle_tex = "puddle"
        self.postfx.glow_pos = (C.S3_STATION_X["griddle"], 330)

    # ================================================================ intro cutscene
    def _start_intro(self):
        self.tweens.to(self.xue, "x", C.S3_XUEXIAN_X, 1.1, "out_cubic")
        self.tweens.to(self.sean, "x", C.S3_SEAN_X, 1.2, "out_cubic", delay=0.25)
        self.tweens.after(1.1, lambda: self.xue.squash.kick(-5))
        self.tweens.after(1.45, lambda: self.sean.squash.kick(-5))
        anchors = {"Xue Xian": (C.S3_XUEXIAN_X, 520)}
        self.tweens.after(1.3, lambda: self.dialogue.play_key("s3.intro", anchors, on_done=self._show_card))

    def _show_card(self):
        self.state, self.state_t = "card", 0.0
        self.audio.sfx("pop", 0.6)
        self.card_pop = Value(0.0)
        self.tweens.to(self.card_pop, "v", 1.0, 0.5, "out_back")
        self.tweens.to(self.xue, "x", -300, 1.0, "in_out_cubic", delay=0.25)
        self.tweens.to(self.sean, "x", C.W + 300, 1.0, "in_out_cubic", delay=0.25)

    def _start_countdown(self):
        self.state, self.state_t = "countdown", 0.0
        self.count_i, self.count_t = 3, 0.0
        self.tweens.to(self.dim, "v", 0.0, 0.5)
        self.audio.sfx("pop", 0.5)

    def _go(self):
        self.state, self.state_t = "play", 0.0
        self.audio.sfx("chime", 0.8)
        self.rig.shake(0.25)
        self._start_wave(0)

    # ================================================================ waves + tickets
    def _start_wave(self, i):
        self.wave_i = i
        w = C.S3_WAVES[i]
        self.queue = list(w["orders"])
        self.spawn_t = 1.2
        self.banner = dict(text=w["name"], t=0.0)
        self.audio.sfx("whoosh", 0.7)
        if i > 0:
            self.shout(script()["s3.shout_rush"])
            self.rig.shake(0.4)

    def _print_ticket(self):
        kinds = self.queue.pop(0)
        w = C.S3_WAVES[self.wave_i]
        tk = Ticket(self.next_id, kinds, w["ticket_time"])
        self.next_id += 1
        self.tickets.append(tk)
        self.audio.sfx("ding_printer", 0.7)
        self.rig.shake(0.1)
        self._use_stock()

    def _rail_target(self, tk):
        live = [t for t in self.tickets if t.state == "live"]
        idx = live.index(tk) if tk in live else len(live)
        return (C.S3_TICKET_SLOT_X0 + idx * C.S3_TICKET_SLOT_DX,
                C.H - C.S3_TICKET_TOP_MARGIN - tex("ticket_blank").height * C.S3_TICKET_SCALE / 2)

    def line_pos(self, tk, li):
        top = tk.y + tex("ticket_blank").height * C.S3_TICKET_SCALE / 2
        return tk.x, top - C.S3_TICKET_LINE_Y[li] * C.S3_TICKET_SCALE + 10

    # ---- demand bookkeeping (stations only cook what orders need) ----
    def remaining(self, kind):
        n = sum(1 for t in self.tickets if t.state == "live" for l in t.lines
                if l.kind == kind and not l.done and not l.reserved)
        return n + sum(o.count(kind) for o in self.queue)

    def want(self, kind, in_progress=0):
        if self.state != "play":
            return False
        return self.remaining(kind) > self.stock[kind] + in_progress

    def drink_wanted(self):
        """Which drink the next cup should be: the oldest ticket line first, else the next printed order."""
        if self.state != "play":
            return None
        for t in self.tickets:
            if t.state != "live":
                continue
            for l in t.lines:
                if l.kind in ("cola", "sprite") and not l.done and not l.reserved and self.stock[l.kind] == 0:
                    return l.kind
        for o in self.queue:
            for k in o:
                if k in ("cola", "sprite") and self.stock[k] == 0 and self.remaining(k) > 0:
                    return k
        return None

    def _use_stock(self):
        """Finished items waiting on the pass jump to freshly printed tickets."""
        for t in self.tickets:
            if t.state != "live":
                continue
            for l in t.lines:
                if not l.done and not l.reserved and self.stock[l.kind] > 0:
                    self.stock[l.kind] -= 1
                    st = self._station_for(l.kind)
                    self._fly(l, t, st[0], st[1])

    def _station_for(self, kind):
        return {"fries": (C.S3_STATION_X["fryer"], 260), "patty": (C.S3_STATION_X["griddle"], 280),
                "cola": (C.S3_STATION_X["soda"], 200), "sprite": (C.S3_STATION_X["soda"], 200)}[kind]

    # ---- delivering items ----
    def fly_item(self, kind, x, y, perfect):
        """A station finished an item: reserve a ticket line (or the pass) and animate it there."""
        for t in self.tickets:
            if t.state != "live":
                continue
            for l in t.lines:
                if l.kind == kind and not l.done and not l.reserved:
                    self._fly(l, t, x, y, perfect)
                    return
        self.stock[kind] = min(C.S3_STOCK_CAP[kind], self.stock[kind] + 1)    # nothing wants it yet: it waits
        self.floater(f"{C.S3_ITEM_LABEL[kind]} ready", x, y + 40, (255, 255, 255))

    def _fly(self, line, ticket, x, y, perfect=True):
        line.reserved = True
        self.flyers.append(dict(kind=line.kind, line=line, ticket=ticket, x0=x, y0=y, t=0.0, perfect=perfect,
                                spin=random.uniform(-360, 360)))
        self.audio.sfx("whoosh", 0.5, speed=1.4)

    def _arrive(self, f):
        line, tk = f["line"], f["ticket"]
        line.reserved = False
        if tk.state != "live":                              # ticket vanished while the item was in flight
            self.stock[f["kind"]] = min(C.S3_STOCK_CAP[f["kind"]], self.stock[f["kind"]] + 1)
            return
        line.done = True
        line.pop.kick(9)
        x, y = self.line_pos(tk, tk.lines.index(line))
        self.particles.burst("spark", x, y, 8)
        self.audio.sfx("ding_station", 0.7, speed=1.0 + 0.05 * len(tk.lines))
        if f["perfect"]:
            self.combo += 1
            self.perfects += 1
            self.best_combo = max(self.best_combo, self.combo)
        if tk.complete:
            self._ticket_done(tk)

    def _ticket_done(self, tk):
        tk.state, tk.gone_t = "done", 0.0
        tk.pop.kick(10)
        self.hit_stop(C.S3_HITSTOP_PERFECT)
        self.audio.sfx("chime", 0.8)
        self.particles.burst("confetti", tk.x, tk.y, 22)
        self.green.v = 1.0
        self.tweens.to(self.green, "v", 0.0, 0.8)
        S.add_hype(1)
        word = "ORDER UP!" if self.combo < C.S3_COMBO_FOR_BONUS else f"COMBO x{self.combo}!"
        self.floater(word, tk.x, tk.y - 150, C.S3_COL_GOOD, size=34)

    # ---- feedback helpers used by the stations ----
    def station_success(self, x, y, perfect, word):
        self.green.v = 0.6
        self.tweens.to(self.green, "v", 0.0, 0.6)
        self.audio.sfx("ding_station", 0.6)
        self.floater(("PERFECT! " if perfect else "") + word, x, y, C.S3_COL_GOOD if perfect else (255, 255, 255), size=30 if perfect else 24)
        self.particles.burst("spark", x, y - 30, 10)

    def mistake(self, reason, x, y):
        """Burnt / dropped / overflow / expired: shake, hit-stop, red flash, pip pops, Xue Xian reacts."""
        if self.state != "play":
            return
        self.mistakes += 1
        self.combo = 0
        self.last_fail = "time" if "expired" in reason.lower() else "burnt"
        self.audio.sfx("fail", 0.8)
        self.rig.shake(C.S3_SHAKE_MISTAKE)
        self.hit_stop(C.S3_HITSTOP_MISTAKE)
        self.flash.v = 1.0
        self.tweens.to(self.flash, "v", 0.0, 1.0 / C.S3_FLASH_FADE)
        self.floater(reason, x, y, C.S3_COL_BURNT, size=34)
        if self.mistakes <= C.S3_MAX_MISTAKES:
            self.mistake_pips[self.mistakes - 1].kick(14)
        if self.mistakes >= C.S3_MAX_MISTAKES:
            self._end(False)
        else:
            self.shout(random.choice(script()["s3.shout"]))

    def floater(self, text, x, y, color, size=26):
        x = clamp(x, 170, C.W - 170)
        self.floaters.append(dict(text=text, x=x, y=y, t=0.0, color=color, size=size, k=len(self.floaters) % 7))

    def add_puddle(self, x, y):
        self.puddles.append(dict(x=x, y=y, t=0.0))

    def shout(self, text):
        """Boss-pressure shout: Xue Xian pops up from the bottom edge, panicking (non-blocking bubble)."""
        if self.shout_t > 0 or self.state != "play":
            return
        self.shout_text, self.shout_t = text, C.S3_SHOUT_SECONDS
        self.shout_cd = C.S3_SHOUT_COOLDOWN
        self.tweens.to(self.shout_rise, "v", 1.0, 0.35, "out_back")
        self.peek.talking = False
        for i in range(C.S3_SHOUT_BLIPS):          # Xue Xian babbles in talk blips like every other line (no VO)
            self.tweens.after(i * C.S3_SHOUT_BLIP_GAP, lambda: self.audio.blip("Xue Xian"))
        self.tweens.after(0.1, lambda: self.peek.squash.kick(6))

    # ================================================================ end of scene
    def _end(self, win):
        if self.state == "end":
            return
        self.state, self.state_t = "end", 0.0
        self.win = win
        self.finished = True
        for st in self.stations:
            if getattr(st, "pouring", False):
                st.pouring = False
        if win:
            frac = self.shift_left / C.S3_SHIFT_SECONDS
            self.stars = 3 if (self.mistakes == 0 and frac >= C.S3_STAR_TIME_FRAC) else (2 if self.mistakes <= 1 else 1)
            self.particles.burst("confetti", C.CX, 420, 80)
            self.audio.sfx("chime", 1.0)
            self.slow_mo(0.4, 0.8)
            key = "s3.win"
            self.banner = dict(text="ALL ORDERS DONE!", t=0.0)
        else:
            self.stars = 0
            key = "s3.fail_time" if self.last_fail == "time" else "s3.fail_burnt"
            self.audio.sfx("fail", 1.0)
            self.audio.meme("s3_time" if self.last_fail == "time" else "s3_burnt")
            self.rig.shake(0.9)
            self.banner = dict(text="SHIFT FAILED", t=0.0)
        self.xue.pose = "idle"
        self.tweens.to(self.xue, "x", C.S3_XUEXIAN_X, 1.0, "out_cubic", delay=0.4)
        self.xue.pose = "panic" if not win else "idle"
        self.tweens.after(1.1, lambda: self.dialogue.play_key(key, {"Xue Xian": (C.S3_XUEXIAN_X, 520)}, on_done=self._leave))

    def _leave(self):
        if self.win:
            self.flow.complete(3, stars=self.stars, hype=C.S3_HYPE_PER_STAR * self.stars)
        else:
            self.flow.fail(3, "Kitchen Rush failed!")

    # ================================================================ per frame
    def update_scene(self, dt):
        self.dt_real = dt if self.time_scale == 0 else dt / max(self.time_scale, 1e-3)
        self.dt_real = min(self.dt_real, 1 / 20)
        self.state_t += dt
        if self.window:      # the hands replace the system cursor only while the player is cooking
            self.window.set_mouse_visible(self.state not in ("play", "countdown"))
        for a in (self.xue, self.sean, self.peek):
            if C.ANIM_ON and a in self.speaking_rigs.values():
                continue            # Scene.on_update already updated it this frame (twice = mouths at double speed)
            a.update(dt)
        self.banner["t"] += dt
        self._update_juice(dt)
        play = self.state == "play"
        # the bot (demo only) writes into self.mouse exactly like the OS mouse would
        if self.bot and play:
            self.bot.update(dt)
        self.mouse.record(self.time)
        gdt = dt if play else 0.0
        for st in self.stations:
            st.update(gdt, self.mouse)
        if play:
            self._update_play(dt)
        elif self.state == "card" and self.demo and self.state_t > 0.9:
            self._start_countdown()
        elif self.state == "countdown":
            self.count_t += dt
            if self.count_t >= C.S3_COUNTDOWN_STEP:
                self.count_t = 0.0
                self.count_i -= 1
                self.audio.sfx("pop", 0.5, speed=1.0 + 0.2 * (3 - self.count_i))
                if self.count_i < 0:
                    self._go()
        self._update_flyers(dt)
        self.audio.set_intensity(self._intensity())

    def _intensity(self):
        if self.state != "play":
            return 0.3
        frac = 1 - self.shift_left / C.S3_SHIFT_SECONDS
        live = [t for t in self.tickets if t.state == "live"]
        urgent = max([1 - t.left / t.total for t in live], default=0.0)
        return clamp(0.25 + 0.45 * frac + 0.3 * urgent + 0.1 * self.mistakes)

    def _update_play(self, dt):
        self.shift_left -= dt
        left_i = int(math.ceil(self.shift_left))
        if self.shift_left <= C.S3_LAST_SECONDS and left_i != self.last_tick and self.shift_left > 0:
            self.last_tick = left_i
            self.audio.sfx("tick_timer", 0.5)
        if self.shift_left <= 0:
            self.shift_left = 0
            self.last_fail = "time"
            self._end(False)
            return
        # print queued tickets
        if self.queue:
            self.spawn_t -= dt
            if self.spawn_t <= 0:
                self._print_ticket()
                self.spawn_t = C.S3_WAVES[self.wave_i]["gap"]
        # ticket timers
        for t in self.tickets:
            if t.state != "live":
                continue
            t.left -= dt
            if not t.panic and t.left < t.total * C.S3_TICKET_PANIC_FRAC:
                t.panic = True          # the ticket shakes and its bar goes red; no shout / VO (Sean, 14 Nov)
            if t.left <= 0:
                t.state, t.gone_t = "expired", 0.0
                self.mistake("ORDER EXPIRED!", t.x, t.y - 150)
                if self.state != "play":
                    return
        self.shout_cd -= dt
        self._use_stock()
        # wave finished?
        if not self.queue and all(t.state != "live" for t in self.tickets) and not self.flyers:
            if self.wave_i + 1 < len(C.S3_WAVES):
                self.tickets = [t for t in self.tickets if t.state == "live"]
                self._start_wave(self.wave_i + 1)
            else:
                self._end(True)

    def _update_juice(self, dt):
        # tickets: slide to the rail slots, drop in with a bounce, leave when done / expired
        for t in self.tickets:
            t.pop.update(dt)
            tx, ty = self._rail_target(t)
            if t.state == "live":
                k = min(1.0, dt * C.S3_TICKET_SLIDE)
                t.x += (tx - t.x) * k
                t.y += (ty - t.y) * min(1.0, dt * 6)
            else:
                t.gone_t += dt
                t.y += (60 + 600 * t.gone_t) * dt * (1 if t.state == "done" else -1)
            for l in t.lines:
                l.pop.update(dt)
        self.tickets = [t for t in self.tickets if t.gone_t < 1.2]
        for s in self.mistake_pips:
            s.update(dt)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < C.S3_FLOATER_SECONDS]
        for p in self.puddles:
            p["t"] += dt
        self.puddles = [p for p in self.puddles if p["t"] < C.S3_PUDDLE_FADE]
        if self.shout_t > 0:
            self.shout_t -= dt
            self.peek.talking = True
            if self.shout_t <= 0:
                self.peek.talking = False
                self.tweens.to(self.shout_rise, "v", 0.0, 0.3, "in_back")

    def _update_flyers(self, dt):
        for f in self.flyers:
            f["t"] += dt
        done = [f for f in self.flyers if f["t"] >= C.S3_FLY_TIME]
        self.flyers = [f for f in self.flyers if f["t"] < C.S3_FLY_TIME]
        for f in done:
            self._arrive(f)

    # ================================================================ drawing
    def sized(self, key, text, size, color, **kw):
        """Text whose size animates (pops): one cached arcade.Text per 4 px size bucket.
        (Changing font_size on a live Text crashes pyglet, so we never mutate it.)"""
        size = max(8, int(round(size / 4.0) * 4))
        t = self.text.get(f"{key}@{size}", text, size, color, **kw)
        return t

    def draw_world(self):
        W, H = C.W, C.H
        arcade.draw_texture_rect(tex("bg_kitchen_tiles"), arcade.LBWH(-60, -40, W + 120, H + 80))
        self._draw_hoods()
        self._draw_counter()
        for st in self.stations:
            st.draw()
        self._draw_puddles()
        self._draw_flyers()
        self._draw_floaters()
        self._draw_peek()
        if self.dim.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(-60, -40, W + 120, H + 80, (14, 10, 20, int(190 * self.dim.v)))
            self.xue.draw(); self.sean.draw()
        self._draw_cursor()

    def _draw_hoods(self):
        sc = C.S3_HOOD_SCALE
        t = tex("vent_hood")
        for key in ("fryer", "griddle"):
            x = C.S3_STATION_X[key]
            hh = t.height * sc
            flue_h = C.H - C.S3_HOOD_BOTTOM_Y - hh + 60
            arcade.draw_lbwh_rectangle_filled(x - C.S3_FLUE_W / 2, C.S3_HOOD_BOTTOM_Y + hh - 10, C.S3_FLUE_W, flue_h, (120, 124, 132))
            arcade.draw_lbwh_rectangle_filled(x - C.S3_FLUE_W / 2, C.S3_HOOD_BOTTOM_Y + hh - 10, 10, flue_h, (170, 174, 182))
            arcade.draw_lbwh_rectangle_outline(x - C.S3_FLUE_W / 2, C.S3_HOOD_BOTTOM_Y + hh - 10, C.S3_FLUE_W, flue_h, (20, 16, 24), 4)
            draw_tex("vent_hood", x, C.S3_HOOD_BOTTOM_Y + hh / 2, sc)
            # warm lamp light under the hood flickers a little
            a = int(55 + 25 * math.sin(self.time * 2.1 + x))
            arcade.draw_triangle_filled(x - 120, C.S3_HOOD_BOTTOM_Y, x + 120, C.S3_HOOD_BOTTOM_Y, x, C.S3_HOOD_BOTTOM_Y - 170, (255, 225, 150, a))

    def _draw_counter(self):
        t = tex("steel_counter")
        w = t.width * C.S3_COUNTER_SCALE
        h = t.height * C.S3_COUNTER_SCALE
        x = w / 2
        while x - w / 2 < C.W + 60:                 # tile horizontally across the screen
            arcade.draw_texture_rect(t, arcade.XYWH(x, h / 2, w + 1, h))
            x += w
        # shiny sweep across the steel: a slow highlight keeps the counter alive
        sx = (self.time * 90) % (C.W + 400) - 200
        arcade.draw_polygon_filled([(sx, 4), (sx + 60, 4), (sx + 120, h - 4), (sx + 60, h - 4)], (255, 255, 255, 22))

    def _draw_puddles(self):
        for p in self.puddles:
            a = 255 * (1 - smoothstep(p["t"] / C.S3_PUDDLE_FADE))
            grow = out_cubic(clamp(p["t"] / 0.5))
            draw_tex("puddle", p["x"], p["y"], C.S3_PUDDLE_SCALE * grow, 0, a)
            if p["t"] < 4.0:
                draw_tex("wet_sign", p["x"] + 150, p["y"] + 64, 0.34 * grow, 0, a)

    def _draw_flyers(self):
        icon = {"fries": ("fry_single", 0.24), "patty": ("patty_cooked", 0.22), "cola": ("cup_cola", 0.28), "sprite": ("cup_sprite", 0.28)}
        for f in self.flyers:
            u = clamp(f["t"] / C.S3_FLY_TIME)
            tx, ty = self.line_pos(f["ticket"], f["ticket"].lines.index(f["line"])) if f["ticket"] in self.tickets else (f["x0"], f["y0"])
            e = out_cubic(u)
            x = lerp(f["x0"], tx, e)
            y = lerp(f["y0"], ty, e) + math.sin(u * math.pi) * 160
            tid, sc = icon[f["kind"]]
            draw_tex(tid, x, y, sc * (1.0 - 0.25 * u), f["spin"] * u)

    def _draw_floaters(self):
        for f in self.floaters:
            u = f["t"] / C.S3_FLOATER_SECONDS
            pop = 1 + 0.35 * math.sin(min(1.0, u * 4) * math.pi)
            a = int(255 * (1 - smoothstep((u - 0.6) / 0.4)))
            col = (*f["color"][:3], a)
            y = f["y"] + 70 * out_cubic(u)
            t = self.sized(f"fl{f['k']}", f["text"], f["size"] * pop, col, anchor_x="center", font_name=C.FONT_BOLD)
            t.text = f["text"]
            t.x, t.y = f["x"] + 2, y - 2
            t.color = (20, 16, 24, a)          # dark drop shadow, then the coloured text on top
            t.draw()
            t.x, t.y = f["x"], y
            t.color = col
            t.draw()

    def _draw_peek(self):
        r = self.shout_rise.v
        if r <= 0.01:
            return
        h = tex("xuexian_panic").height * C.S3_PEEK_SCALE
        self.peek.feet_y = -h + C.S3_PEEK_VISIBLE * r + 0
        self.peek.x = C.S3_PEEK_X + math.sin(self.time * 14) * 3 * r          # panicky trembling
        self.peek.draw()
        # shout bubble in the empty wall space above the griddle
        spec = C.SPEAKERS["Xue Xian"]
        w = 560
        bx, by = 1490, 560 + 8 * math.sin(self.time * 6)
        s = min(1.0, r)
        arcade.draw_triangle_filled(bx + 150, by - 50 * s, bx + 250, by - 50 * s, C.S3_PEEK_X - 20, 400, spec["edge"])
        outlined_rounded_rect(bx, by, w * s, 110 * s, 28, spec["fill"], spec["edge"], 6)
        if s > 0.8:
            self.text.draw("shout_n", "XUE XIAN", bx - w / 2 + 20, by + 38, 16, spec["name"], font_name=C.FONT_BOLD)
            t = self.text.get("shout_t", self.shout_text, 24, C.BLACK, width=w - 40, multiline=True, font_name=C.FONT_BOLD)
            t.x, t.y = bx - w / 2 + 22, by + 30
            t.anchor_y = "top"
            t.draw()

    def _draw_cursor(self):
        """The hands are the player's cursor: open = idle, grip = basket / patty / spatula, bottle = pouring.
        The arm comes UP from below the screen (first-person view), aimed from a 'shoulder' under the
        bottom edge, so only a short forearm + sleeve is visible over the stations."""
        if self.state not in ("play", "countdown"):
            return
        m = self.mouse
        pid = "hand_open"
        if self.fryer.held or self.griddle.drag or self.griddle.has_spatula:
            pid = "hand_grip"
        elif self.soda.pouring:
            pid = "hand_bottle"
        px, py = m.x, m.y + math.sin(self.time * 5) * 1.0          # where the fingers are
        if self.griddle.has_spatula:
            px, py = self._draw_held_spatula(m.x, m.y)               # the hand grips the handle instead
        self._draw_arm(pid, px, py)

    def _draw_held_spatula(self, bx, by):
        """Spatula in hand: its BLADE sits exactly on the pointer (that is what hits the patties).
        Returns the handle point the hand holds."""
        t = tex("spatula")
        sc = C.S3_HELD_SPATULA_SCALE
        w, h = t.width * sc, t.height * sc
        (fx, fy), (gx, gy) = C.S3_SPATULA_BLADE, C.S3_SPATULA_GRIP
        cx, cy = bx + (0.5 - fx) * w, by - (0.5 - fy) * h          # sprite centre from the blade point (y up)
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h))
        return cx + (gx - 0.5) * w, cy + (0.5 - gy) * h

    def _draw_arm(self, pid, px, py):
        """Hand sprite turned upside down (fingers up) and tilted along the shoulder -> hand line,
        plus the sleeve continued down to the shoulder. Rotating is moving, not editing the art."""
        t = tex(pid)
        sc = C.S3_HAND_SCALE
        w, h = t.width * sc, t.height * sc
        hx, hy = C.S3_HAND_HOTSPOT
        shx = lerp(C.CX, px, C.S3_SHOULDER_FOLLOW) + C.S3_SHOULDER_DX
        shy = C.S3_SHOULDER_Y
        dx, dy = px - shx, py - shy
        dist = max(1.0, math.hypot(dx, dy))
        theta = math.degrees(math.atan2(dy, dx)) - 90 + 180       # CCW maths angle: sprite fingers point along the arm
        # sprite centre: start from the fingertip point and rotate the (hotspot -> centre) offset
        cx, cy = rot((0.5 - hx) * w, (hy - 0.5) * h, px, py, theta)
        # sleeve: continue the cut-off sleeve from the sprite's top edge to past the shoulder
        col, x0, x1 = self._sleeve(pid)
        ux, uy = -dx / dist, -dy / dist                             # towards the shoulder
        a = rot(x0 * sc - w / 2, h / 2 - 2, cx, cy, theta)
        b = rot(x1 * sc - w / 2, h / 2 - 2, cx, cy, theta)
        far = dist + 400
        a2, b2 = (a[0] + ux * far, a[1] + uy * far), (b[0] + ux * far, b[1] + uy * far)
        arcade.draw_polygon_filled([a, b, b2, a2], col)
        arcade.draw_line(a[0], a[1], a2[0], a2[1], (20, 16, 24), 4)
        arcade.draw_line(b[0], b[1], b2[0], b2[1], (20, 16, 24), 4)
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), angle=-theta)     # arcade angles are clockwise

    _sleeve_cache = {}

    def _sleeve(self, pid):
        """(colour, x0, x1) of the sleeve on the top row of a hand sprite, measured once from the image."""
        if pid not in self._sleeve_cache:
            from PIL import Image
            path = get_assets()._index.get(pid)
            col, x0, x1 = (52, 98, 170), 40, 120
            if path is not None:
                img = Image.open(path).convert("RGBA")
                row = [img.getpixel((x, 3)) for x in range(img.width)]
                xs = [x for x, px in enumerate(row) if px[3] > 200]
                if xs:
                    x0, x1 = xs[0] + 4, xs[-1] - 4
                    col = row[(xs[0] + xs[-1]) // 2][:3]
            self._sleeve_cache[pid] = (col, x0, x1)
        return self._sleeve_cache[pid]

    # ---- UI (screen space) ----
    def draw_ui(self):
        self._draw_ticket_rail()
        self._draw_timer()
        self._draw_flash()
        self._draw_banner_and_card()

    def _draw_ticket_rail(self):
        # steel rail across the top the tickets hang from
        y = C.H - 8
        arcade.draw_lbwh_rectangle_filled(C.S3_TICKET_SLOT_X0 - 100, y - 8, 4 * C.S3_TICKET_SLOT_DX + 80, 14, (150, 154, 162))
        arcade.draw_lbwh_rectangle_outline(C.S3_TICKET_SLOT_X0 - 100, y - 8, 4 * C.S3_TICKET_SLOT_DX + 80, 14, (20, 16, 24), 3)
        sc = C.S3_TICKET_SCALE
        th = tex("ticket_blank").height * sc
        tw = tex("ticket_blank").width * sc
        for t in self.tickets:
            sway = math.sin(self.time * 2.2 + t.id) * (1.0 if not t.panic else 3.5)
            shake = math.sin(self.time * 40) * 3 if (t.state == "live" and t.panic) else 0
            col = (255, 255, 255) if t.state != "expired" else (255, 150, 140)
            ps = 1 + t.pop.value * 0.04
            t_x = t.x + shake
            # ticket card: swap a trailing sway for the printed-paper look
            arcade.draw_texture_rect(tex("ticket_blank"), arcade.XYWH(t_x, t.y, tw * ps, th * ps), angle=sway, color=arcade.types.Color(*col, 255))
            top = t.y + th / 2
            self.text.draw(f"tk_n{t.id}", f"#{t.id}", t_x, top - 40 * sc, 20, (200, 30, 40), anchor_x="center",
                           font_name=C.FONT_BOLD)
            for i, l in enumerate(t.lines):
                ly = top - C.S3_TICKET_LINE_Y[i] * sc + 7
                lx = t_x - tw / 2 + 20
                label = C.S3_ITEM_LABEL[l.kind]
                c = (40, 150, 70) if l.done else ((200, 140, 20) if l.reserved else (30, 26, 36))
                tt = self.sized(f"tk{t.id}_{i}", label, C.S3_TICKET_FONT * (1 + 0.12 * l.pop.value), c, font_name=C.FONT_BOLD)
                tt.color = c
                tt.x, tt.y = lx, ly
                tt.draw()
                if l.done:      # tick mark + strike-through
                    arcade.draw_line(lx - 4, ly + 9, lx + len(label) * 12.5, ly + 9, (40, 150, 70), 4)
                    arcade.draw_line(t_x + tw / 2 - 36, ly + 8, t_x + tw / 2 - 28, ly, (40, 150, 70), 5)
                    arcade.draw_line(t_x + tw / 2 - 28, ly, t_x + tw / 2 - 14, ly + 18, (40, 150, 70), 5)
            frac = clamp(t.left / t.total)
            bar_col = C.S3_COL_OK if frac > 0.4 else (C.S3_COL_GOOD if frac > C.S3_TICKET_PANIC_FRAC else C.S3_COL_BURNT)
            bw = tw - 10
            by = t.y - th / 2 - 14
            arcade.draw_lbwh_rectangle_filled(t_x - bw / 2, by, bw, 10, (40, 36, 48))
            arcade.draw_lbwh_rectangle_filled(t_x - bw / 2, by, bw * frac, 10, bar_col)
            arcade.draw_lbwh_rectangle_outline(t_x - bw / 2, by, bw, 10, (20, 16, 24), 2)

    def _draw_timer(self):
        if self.state not in ("play", "end"):
            return
        left = max(0, self.shift_left)
        m, s = int(left // 60), int(left % 60)
        urgent = left <= C.S3_LAST_SECONDS and self.state == "play"
        pulse = 1 + (0.12 * abs(math.sin(self.time * 6)) if urgent else 0)
        x, y = C.W - 150, C.H - 190 - C.HUD_TOP_OFFSET * C.HEADER     # sits under the team header + stars
        outlined_rounded_rect(x, y, 200, 74, 18, (255, 250, 235), (20, 16, 24), 5)
        t = self.sized("clock", f"{m}:{s:02d}", 46 * pulse, C.S3_COL_BURNT if urgent else C.BLACK, bold=True,
                       anchor_x="center", font_name=C.FONT)
        t.text = f"{m}:{s:02d}"
        t.color = C.S3_COL_BURNT if urgent else C.BLACK
        t.x, t.y = x, y - 18
        t.draw()
        self.text.draw("clock_l", "SHIFT", x, y + 46, 16, (255, 255, 255), anchor_x="center", font_name=C.FONT_BOLD)
        # mistake pips: three burnt burgers' worth of strikes
        for i in range(C.S3_MAX_MISTAKES):
            px = x - 60 + i * 60
            py = y - 74
            r = 20 + self.mistake_pips[i].value * 6
            used = i < self.mistakes
            arcade.draw_circle_filled(px, py, r + 4, (20, 16, 24))
            arcade.draw_circle_filled(px, py, r, C.S3_COL_BURNT if used else (70, 62, 78))
            if used:
                arcade.draw_line(px - 9, py - 9, px + 9, py + 9, (255, 255, 255), 5)
                arcade.draw_line(px - 9, py + 9, px + 9, py - 9, (255, 255, 255), 5)
        if self.combo >= 2:
            self.text.draw("combo", f"COMBO x{self.combo}", C.HUD_MARGIN + 6, C.H - 150 - C.HUD_TOP_OFFSET * C.HEADER, 28, C.S3_COL_GOOD, font_name=C.FONT_BOLD)

    def _draw_flash(self):
        if self.flash.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (230, 40, 30, int(95 * self.flash.v)))
        if self.green.v > 0.01:
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (120, 255, 150, int(34 * self.green.v)))
        if self.state == "play" and self.shift_left <= C.S3_LAST_SECONDS:      # red vignette pulse in the last seconds
            pulse = 0.5 + 0.5 * math.sin(self.time * 7)
            a = int(55 * pulse)
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, 40, (230, 40, 30, a))
            arcade.draw_lbwh_rectangle_filled(0, C.H - 40, C.W, 40, (230, 40, 30, a))
            arcade.draw_lbwh_rectangle_filled(0, 0, 40, C.H, (230, 40, 30, a))
            arcade.draw_lbwh_rectangle_filled(C.W - 40, 0, 40, C.H, (230, 40, 30, a))

    def _draw_banner_and_card(self):
        if self.state == "card":
            self._draw_card()
        elif self.state == "countdown":
            label = str(self.count_i) if self.count_i > 0 else "GO!"
            u = clamp(self.count_t / C.S3_COUNTDOWN_STEP)
            k = 1.6 - 0.6 * out_cubic(min(1.0, u * 3))
            t = self.sized("count", label, C.S3_COUNT_SIZE * k, C.GOLD, anchor_x="center", font_name=C.FONT_BOLD)
            t.text = label
            for dx, dy in ((6, -6), (0, 0)):
                t.color = (20, 16, 24, 255) if dx else (*C.GOLD, 255)
                t.x, t.y = C.CX + dx, C.CY - 50 + dy
                t.draw()
        b = self.banner
        if b["t"] < C.S3_WAVE_BANNER_S and self.state in ("play", "end"):
            u = b["t"] / C.S3_WAVE_BANNER_S
            slide = (1 - out_cubic(min(1.0, u * 3))) * -1200 + smoothstep((u - 0.75) / 0.25) * 1200
            outlined_rounded_rect(C.CX + slide, 600, 1000, 130, 30, (255, 214, 60), (20, 16, 24), 7)
            self.text.draw("banner", b["text"], C.CX + slide, 600 - 26, 64, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_card(self):
        sc = script()["s3.card"]
        k = max(0.01, self.card_pop.v)
        cx, cy, w, h = C.CX, C.CY + 70, 1160 * k, 650 * k
        outlined_rounded_rect(cx, cy, w, h, 34, (255, 250, 232), (20, 16, 24), 8)
        if k < 0.95:
            return
        arcade.draw_lbwh_rectangle_filled(cx - w / 2 + 8, cy + h / 2 - 96, w - 16, 90, C.RED)
        self.text.draw("c_title", sc["title"], cx, cy + h / 2 - 76, 48, (255, 255, 255), anchor_x="center", font_name=C.FONT_BOLD)
        self.text.draw("c_intro", sc["intro"], cx, cy + h / 2 - 150, 32, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        icons = ("fry_basket_raw", "patty_cooked", "cup_cola")
        for i, line in enumerate(sc["controls"]):
            y = cy + 118 - i * 104                       # 104 px per row: room for a 2-line entry (no overlap)
            draw_tex(icons[i], cx - w / 2 + 110, y, 0.28 if i != 2 else 0.3)
            t = self.text.get(f"c_l{i}", line, 23, C.BLACK, width=int(w - 280), multiline=True, font_name=C.FONT_BOLD)
            t.x, t.y, t.anchor_y = cx - w / 2 + 200, y + 36, "top"
            t.draw()
        t = self.text.get("c_rule", sc["rule"], 23, (90, 30, 30), width=int(w - 100), multiline=True, italic=True, font_name=C.FONT)
        t.x, t.y, t.anchor_y = cx - w / 2 + 50, cy - 200, "top"
        t.draw()
        bob = math.sin(self.time * 5) * 5
        by = cy - h / 2 - 62 + bob                       # prompt sits BELOW the box on its own pill
        outlined_rounded_rect(cx, by + 10, 620, 66, 30, (255, 214, 60), (20, 16, 24), 6)
        self.text.draw("c_go", sc["go"], cx, by - 4, 30, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)

    # ================================================================ input
    def _world(self, x, y):
        p = self.camera.unproject((x, y))
        return p.x, p.y

    def on_show_view(self):
        super().on_show_view()

    def on_hide_view(self):
        super().on_hide_view()
        self.window.set_mouse_visible(True)

    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        self.mouse.x, self.mouse.y = self._world(x, y)

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self.mouse.x, self.mouse.y = self._world(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        gx, gy = self.to_game(x, y)
        if self.dialogue.on_click(gx, gy):
            return
        self.mouse.x, self.mouse.y = self._world(x, y)
        if self.state == "card":
            self._start_countdown()
        else:
            self.press()

    def on_mouse_release(self, x, y, button, modifiers):
        self.mouse.x, self.mouse.y = self._world(x, y)
        self.release()

    def press(self):
        """Left button down: the first station that wants the click takes it."""
        if self.state != "play":
            return
        self.mouse.down = True
        for st in self.stations:
            # spatula rule: hands must be free (spatula back on its hook) before using another station
            if self.griddle.has_spatula and st is not self.griddle and st.hit_test(self.mouse):
                self.griddle.nag_hang_back()
                return
            if st.press(self.mouse):
                return

    def release(self):
        self.mouse.down = False
        for st in self.stations:
            st.release(self.mouse)

    def on_key_scene(self, sym):
        if sym == arcade.key.SPACE and self.state == "card":
            self._start_countdown()
