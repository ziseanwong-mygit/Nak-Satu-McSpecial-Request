"""S4 - The Special Request (alpha). Storyboard panel 4: back in the kitchen, Sean asks his favour.

Beats (docs/03 + docs/04 + docs/12, text verbatim from dialogue.json):
  N4 sentence 1 + B6 "Thanks for helping out, sir."  (Xue Xian: thumbs up)
  -> N4 sentence 2 -> Sean thinks (he asks "reluctantly") -> TONE CHOICE: polite / cheeky / dramatic
  -> B7 delivered in that tone (bow / wink / spotlight + push-in) + a matching reaction from Xue Xian
  -> Xue Xian ponders "..." -> N4 sentence 3 + B8 "Urm... I think we can make that happen."
  -> MISE-EN-PLACE MONTAGE: a prep counter slides up, ingredients fly onto the tray one by one
     (arc + spin, thunk, squash, dust, label pop); Jayvee's stomach growls from far away
  -> the loaded tray floats up to Sean, "ORDER READY!", hold ~1 s -> tray-slide wipe into S5.

State machine:  intro -> choice -> ask -> ponder -> agree -> montage -> ready -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.tween import Spring, Value, clamp
from .counter import CounterScene
from .kitchen import Actor
from .kitchen_stations import tex, draw_tex


class FlyingItem:
    """One ingredient (side view): flies along a parabola from off-screen onto its spot on the tray,
    spinning, then squashes on landing. `t` runs 0 -> 1 during the flight.
    Placement is in TRAY space (counter size): lx = x from the tray centre, gy = how far down the tray picture
    the foot of the item stands (small = back of the tray, big = front, the tray is drawn in perspective),
    ly = height above that spot (pieces of one pile rest on each other)."""

    def __init__(self, spec, start, ly):
        self.id, self.lx, self.gy, self.scale, self.label = spec[:5]
        self.ly = ly
        self.sx, self.sy = start
        self.t = 0.0
        self.flying = False
        self.landed = False
        self.squash = Spring(0.0, 0.0, 260, 9)


def draw_pop_floaters(scene):
    """Comic words that pop in and float away. Same look as CounterScene.draw_floaters, but the font size
    is re-applied every frame (TextCache keeps the size a Text was created with, so a pop-in that starts
    small would stay small). Size never below 12 (Windows DirectWrite crashes on 0), snapped to 4 px."""
    for f in scene.floaters:
        k = f["t"] / 1.4
        pop = min(1.0, f["t"] * 8) * (1 + 0.25 * math.sin(min(1.0, f["t"] * 6) * math.pi))
        a = int(255 * clamp(1.6 - k * 1.6))
        size = max(12, int(f["size"] * pop / 4) * 4)
        y = f["y"] + 120 * k
        for key, dx, dy, col in ((f"fl{id(f)}s", 4, -4, (20, 16, 24, a)), (f"fl{id(f)}", 0, 0, (*f["color"][:3], a))):
            t = scene.text.get(key, f["text"], size, col, anchor_x="center", font_name=C.FONT_BOLD)
            if t.font_size != size:
                t.font_size = size
            t.x, t.y = f["x"] + dx, y + dy
            t.draw()


class SpecialRequestScene(CounterScene):
    index = 4
    bg_color = (30, 30, 40)
    music_intensity = 0.1

    def __init__(self, flow, n=4):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.floaters: list[dict] = []
        self.tone = -1
        self.spot = Value(0.0)                       # dramatic spotlight strength 0..1
        sc, fy = C.S4_CAST_SCALE, C.S4_FEET_Y
        self.xue = Actor("xuexian", C.S4_XUEXIAN_X, fy, sc)
        self.sean = Actor("sean", C.S4_SEAN_X, fy, sc)
        self.speaking_rigs = {"Sean": self.sean, "Xue Xian": self.xue}
        # montage objects
        self.counter_y = Value(-400.0)               # prep counter slides up from below the screen
        self.tray_lift = Value(0.0)                  # 0 on the counter -> 1 at Sean's hands
        self.tray_bounce = Spring(0.0, 0.0, 300, 10)
        self.items = self._make_items()
        self.next_item = 0
        self.throw_wait = 0.0
        full = tex("steel_counter")
        cw = min(full.width, C.S4_COUNTER[2])
        self.counter_tex = full.crop(int((full.width - cw) / 2), 0, int(cw), full.height)

        # life of the kitchen (Quality Bar: no still scenes)
        sx, sy = C.S4_STEAM
        self.particles.emitter("steam", sx, sy, 7, spread=(90, 8))
        self.particles.emitter("heat", sx - 120, sy - 40, 4, spread=(120, 6))
        for name, vol in C.S4_AMB:
            self.audio.loop(name, "amb", vol)
        self.rig.push_in(C.S4_PUSH_IN[0], C.S4_PUSH_IN[1], focus=(C.CX, C.CY - 60), ease="linear")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        self.tweens.after(0.6, self._intro)

    # ================================================================ story beats
    def _intro(self):
        self.xue.pose = "thumbs"
        self.xue.squash.kick(5)
        self.say_key("s4.intro", on_done=self._request)

    def _request(self):
        self.xue.pose = "idle"
        self.sean.pose = "think"                     # Sean asks "reluctantly" (docs/04 proposal note)
        self.say_key("s4.request_narr", on_done=self._choice)

    def _choice(self):
        self.state, self.state_t = "choice", 0.0
        self.dialogue.ask(self.text_of("s4.choice_prompt"), self.text_of("s4.choice_options"), self._picked, speaker="Sean")
        if self.demo:
            self.tweens.after(0.5, lambda: self.dialogue._pick(C.S4_BOT_TONE))

    def _picked(self, i, label):
        self.state, self.state_t = "ask", 0.0
        self.tone = i
        S.choices["request_tone"] = C.S4_TONE_IDS[i]
        self.hud.hype_from(C.CX, C.CY)                   # the "+N HYPE" number flies from the choice to the meter
        S.add_hype(C.S4_TONE_HYPE[i])
        self.sean.pose = "idle"
        (self._polite, self._cheeky, self._dramatic)[i]()

    # ---- the three tones: same verbatim B7, different acting
    def _polite(self):
        self.sean.squash.kick(-6)                    # a little bow
        self.audio.sfx("chime", 0.6)
        self.say_key("s4.ask", on_done=self._tone_reaction)

    def _cheeky(self):
        self.sean.squash.kick(4)
        self.audio.sfx("whistle", 0.7)
        self.floater(";)", self.sean.x + 130, self.sean.head[1] - 40, C.GOLD, 60)
        self.say_key("s4.ask", on_done=self._tone_reaction)

    def _dramatic(self):
        """Lights down, spotlight on Sean, camera pushes in, drumroll."""
        self.sean.pose = "cheer"
        self.audio.sfx("drumroll", 0.7)
        self.tweens.to(self.spot, "v", 1.0, 0.5)
        self.rig.push_in(C.S4_DRAMA_ZOOM, 0.7, focus=(self.sean.x - 120, C.CY))
        self.rig.shake(0.3)
        self.say_key("s4.ask", on_done=self._tone_reaction)

    def _tone_reaction(self):
        if self.tone == 1:
            self.xue.pose = "point"
        elif self.tone == 2:
            self.xue.pose = "panic"
        self.say_key(f"s4.tone.{C.S4_TONE_IDS[self.tone]}", on_done=self._ponder)

    def _ponder(self):
        self.state, self.state_t = "ponder", 0.0
        self.tweens.to(self.spot, "v", 0.0, 0.5)
        self.rig.push_in(C.S4_PUSH_IN[0], 0.7, focus=(C.CX, C.CY - 60))
        self.sean.pose = "idle"
        self.xue.pose = "idle"
        keep = self.dialogue.auto
        self.dialogue.auto = C.DEMO_AUTO_ADVANCE if self.demo else C.S4_PONDER_S

        def done():
            self.dialogue.auto = keep
            self._agree()
        self.say_key("s4.ponder", on_done=done)

    def _agree(self):
        self.state, self.state_t = "agree", 0.0
        self.say_key("s4.agree", on_done=self._agreed)

    def _agreed(self):
        self.xue.pose = "thumbs"
        self.xue.squash.kick(6)
        self.sean.pose = "cheer"
        self.sean.squash.kick(6)
        self.audio.sfx("jingle_win", 0.6)
        self.particles.burst("confetti", C.CX, C.H - 160, 50)
        self.tweens.after(0.9, self._montage)

    # ================================================================ mise-en-place montage
    def _start_point(self, i):
        """Items come from the left, the top and the right in turn (reads as a busy kitchen)."""
        side = i % 3
        if side == 0:
            return (-200, 700)
        if side == 1:
            return (C.CX + (i * 97) % 500 - 250, C.H + 200)
        return (C.W + 200, 650)

    def _make_items(self):
        """Work out the height `ly` each piece rests at.
        A spec with a 6th field (index of an earlier item) rests ON that item (buns on their plate, each topping
        on the topping plate); otherwise pieces with the same x form a pile. S4_PILE_KEEP says how much of the lower
        piece is kept visible under the next one (< 1 = they overlap a little, so a stack has no gaps)."""
        items, top = [], {}
        for i, spec in enumerate(C.S4_ITEMS):
            aid, lx = spec[0], spec[1]
            if len(spec) > 5:
                low = items[spec[5]]
                ly = low.ly + tex(low.id).height * low.scale * C.S4_PILE_KEEP.get(low.id, 0.92)
            else:
                ly = top.get(lx, 0.0)
            items.append(FlyingItem(spec, self._start_point(i), ly))
            top[lx] = ly + tex(aid).height * spec[3] * C.S4_PILE_KEEP.get(aid, 0.92)
        return items

    def _montage(self):
        self.state, self.state_t = "montage", 0.0
        self.sean.pose = "idle"
        self.xue.pose = "idle"
        sx_x, sx_s = C.S4_SIDE_X
        self.tweens.to(self.xue, "x", sx_x, 0.8, "in_out_cubic")       # step aside: the counter comes in
        self.tweens.to(self.sean, "x", sx_s, 0.8, "in_out_cubic")
        self.tweens.to(self.counter_y, "v", C.S4_COUNTER[1], 0.7, "out_back", delay=0.3)
        self.audio.sfx("whoosh", 0.8)
        self.say_key("s4.montage")
        if not C.DIALOGUE_BAR:      # team look: the hint pill shows this during the montage (Scene.controls)
            self.floater(self.text_of("s4.hint"), C.CX, C.H - 260, (255, 255, 255), 30)
        self.throw_wait = 1.2

    def _throw_next(self):
        if self.next_item >= len(self.items):
            return
        it = self.items[self.next_item]
        it.flying = True
        self.next_item += 1
        self.throw_wait = C.S4_FLY_EVERY
        self.audio.sfx("whoosh_flick", 0.6, speed=1.0 + 0.04 * self.next_item)
        if self.next_item == C.S4_GROWL_AT:
            self.tweens.after(0.3, self._growl)

    def _growl(self):
        self.audio.sfx("stomach_growl", 0.9)
        self.rig.shake(0.35)
        gx, gy = C.S4_GROWL_AT_XY
        self.floater(self.text_of("s4.growl_word"), gx, gy, C.RED, 60)
        self.floater(self.text_of("s4.growl_from"), gx + 40, gy - 70, (255, 230, 200), 24)
        S.add_hype(3)

    # ---- the tray is one rigid group: everything on it is placed in TRAY space ----
    def _tray_frame(self):
        """(x, y, g): world position of the tray picture's TOP EDGE centre and the group scale g.
        On the counter g = 1; in Sean's hands the whole loaded tray is scaled down to the carry size.
        `tray_lift` blends the two, so the food can never be left behind or fall off."""
        cx, ts = C.S4_TRAY
        th = tex("tray").height * ts
        cs = C.S4_COUNTER[3]
        counter_top = C.S4_COUNTER[1] + self.counter_tex.height * cs
        if self.state == "montage":
            counter_top += self.counter_y.v - C.S4_COUNTER[1]          # rides the counter while it slides in
        x0, y0 = cx, counter_top + th - C.S4_TRAY_SINK + self.tray_bounce.value * 2
        hx, hy, g1 = self._hands()
        k = self.tray_lift.v
        arc = math.sin(k * math.pi) * C.S4_LIFT_ARC                    # a little hop on the way up
        return x0 + (hx - x0) * k, y0 + (hy - y0) * k + arc, 1.0 + (g1 - 1.0) * k

    def _hands(self):
        """Tray top edge when held: the tray's underside rests on Sean's palms (sean_carry pose)."""
        sc = self.sean.scale
        dx, dy = C.S4_CARRY_HANDS
        breathe = 1 + math.sin(self.sean.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        tray = tex("tray")
        g = C.S4_CARRY_TRAY_W / (tray.width * C.S4_TRAY[1])
        top = self.sean.feet_y + dy * sc * breathe + (tray.height * C.S4_TRAY[1] - C.S4_TRAY_SINK) * g
        return self.sean.x + dx * sc, top, g

    def _item_target(self, it):
        """World position of the CENTRE of a landed item (its foot stands on the tray floor, `gy` px down the picture)."""
        x, y, g = self._tray_frame()
        h = tex(it.id).height * it.scale
        foot = y - it.gy * C.S4_TRAY[1] * g + it.ly * g
        return x + it.lx * g, foot + h * g / 2

    def _land(self, it):
        it.flying, it.landed = False, True
        it.squash.kick(-9)
        self.tray_bounce.kick(-6)
        x, y = self._item_target(it)
        self.audio.sfx("thunk_patty" if it.id.startswith(("patty", "bun", "cheese")) else "thunk", 0.7)
        self.particles.burst("dust", x, y - 20, 8)
        self.particles.burst("spark", x, y + 20, 6)
        n = self.items.index(it)
        if it.label:                                                     # (extra slices of a heap have no label)
            self.floater(it.label, x, y + 90 + 45 * (n % 2), C.GOLD, 34)     # alternate heights: labels never overlap
        S.add_hype(0.5)
        if all(i.landed for i in self.items):
            self.tweens.after(0.5, self._ready)

    def _update_items(self, dt):
        if self.state != "montage" or self.counter_y.v < C.S4_COUNTER[1] - 5:
            return
        self.throw_wait -= dt
        if self.throw_wait <= 0:
            self._throw_next()
        for it in self.items:
            it.squash.update(dt)
            if it.flying:
                it.t = min(1.0, it.t + dt / C.S4_FLY_TIME)
                if it.t >= 1.0:
                    self._land(it)

    # ================================================================ the tray goes to Sean, then S5
    def _ready(self):
        self.state, self.state_t = "ready", 0.0
        self.tweens.to(self.counter_y, "v", -300.0, 0.8, "in_back", delay=0.4)     # the prep counter leaves
        self.sean.pose = "carry"                     # palms up: the tray lands on them and stays there
        self.tweens.to(self.tray_lift, "v", 1.0, C.S4_LIFT_S, "in_out_cubic", on_done=self._ready_pop)
        self.audio.sfx("whoosh", 0.7)

    def _ready_pop(self):
        self.audio.sfx("ding_station", 0.9)
        self.sean.squash.kick(5)
        self.floater(self.text_of("s4.ready"), C.CX, C.CY + 200, C.GOLD, 84)
        self.particles.burst("confetti", self.sean.x, 700, 60)
        self.rig.shake(0.25)
        self.tweens.after(C.S4_HOLD_END, self._finish)

    def _finish(self):
        if self.state == "done":
            return
        if self.dialogue.busy or self.flow.transitions.active:
            self.tweens.after(0.3, self._finish)
            return
        self.state = "done"
        self.flow.complete(4, stars=0, hype=0)           # tray-slide wipe (TRANSITION_AFTER[4])

    # ================================================================ per frame
    def update_scene(self, dt):
        self.state_t += dt
        self.xue.update(dt)
        self.sean.update(dt)
        self.tray_bounce.update(dt)
        self._update_items(dt)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.4]

    def anchors(self):
        out = {}
        for name, actor in self.speaking_rigs.items():
            hx, hy = actor.head
            out[name] = (hx, min(hy, C.H - C.S4_BUBBLE_TOP))
        return out

    # ================================================================ draw
    def draw_world(self):
        arcade.draw_texture_rect(tex(C.S4_BG), arcade.XYWH(C.CX, C.CY, C.W * 1.05, C.H * 1.05))
        self._draw_lamp()
        self.xue.draw()
        self.sean.draw()
        self._draw_spotlight()
        self._draw_counter_and_tray()
        draw_pop_floaters(self)

    def _draw_lamp(self):
        """Warm heat lamp: a soft glow that flickers a little (docs/03 S4 effects)."""
        lx, ly = C.S4_LAMP
        f = 0.5 + 0.5 * math.sin(self.time * 23) * math.sin(self.time * 7.3)
        lo, hi = C.S4_LAMP_FLICKER
        a = int(lo + (hi - lo) * f)
        arcade.draw_circle_filled(lx, ly - 30, 160, (255, 200, 120, a * 3))
        arcade.draw_lbwh_rectangle_filled(-100, -100, C.W + 200, C.H + 200, (255, 190, 120, a))

    def _draw_spotlight(self):
        """Dramatic tone: dark room + a cone of light on Sean (drawn in code)."""
        s = self.spot.v
        if s <= 0.01:
            return
        arcade.draw_lbwh_rectangle_filled(-200, -200, C.W + 400, C.H + 400, (10, 6, 20, int(150 * s)))
        x = self.sean.x
        arcade.draw_triangle_filled(x, C.H + 100, x - 330, C.S4_FEET_Y, x + 330, C.S4_FEET_Y, (255, 240, 180, int(70 * s)))
        arcade.draw_ellipse_filled(x, C.S4_FEET_Y + 10, 520, 70, (255, 240, 180, int(90 * s)))
        self.sean.draw()                             # Sean stays lit inside the spotlight

    def _draw_counter_and_tray(self):
        cy0 = self.counter_y.v
        cx, _, _, cs = C.S4_COUNTER
        ct = self.counter_tex
        if cy0 > -ct.height * cs:                       # the prep counter (only while it is on screen)
            arcade.draw_texture_rect(ct, arcade.LBWH(cx - ct.width * cs / 2, cy0, ct.width * cs, ct.height * cs))
        if self.state in ("montage", "ready", "done"):
            self._draw_tray()

    def _draw_tray(self):
        """The orange tray (proposal art) + the food standing on it, all drawn from one frame (see _tray_frame).
        Items are sorted back to front, so small pieces at the front hide the foot of the tall ones behind."""
        x, y, g = self._tray_frame()
        tt = tex("tray")
        ts = C.S4_TRAY[1] * g
        arcade.draw_texture_rect(tt, arcade.XYWH(x, y - tt.height * ts / 2, tt.width * ts, tt.height * ts))
        for it in sorted((i for i in self.items if i.landed), key=lambda i: i.gy):
            self._draw_landed(it, g)
        for it in self.items:                        # flying ones on top
            if it.flying:
                self._draw_flying(it)

    def _draw_landed(self, it, g):
        x, y = self._item_target(it)
        sq = it.squash.value * 0.05
        t = tex(it.id)
        w, h = t.width * it.scale * g * (1 + sq), t.height * it.scale * g * (1 - sq)
        bottom = y - t.height * it.scale * g / 2           # squash keeps the bottom on the tray
        arcade.draw_texture_rect(t, arcade.XYWH(x, bottom + h / 2, w, h))

    def _draw_flying(self, it):
        """Straight line + a parabola bump on top; the spin settles as it lands."""
        gx, gy = self._item_target(it)
        u = it.t
        e = 1 - (1 - u) ** 2
        x = it.sx + (gx - it.sx) * e
        y = it.sy + (gy - it.sy) * e + C.S4_FLY_ARC * 4 * u * (1 - u)
        draw_tex(it.id, x, y, it.scale * (1.2 - 0.2 * u), angle=(1 - u) * 540)

    # ================================================================ input
    def on_press(self, x, y):
        if self.state == "montage":
            self.throw_wait = min(self.throw_wait, 0.0)

    def on_key_scene(self, sym):
        if sym == arcade.key.SPACE and self.state == "montage":
            self.throw_wait = min(self.throw_wait, 0.0)
