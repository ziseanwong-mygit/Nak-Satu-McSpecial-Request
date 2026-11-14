"""S4 - The Special Request (alpha). Storyboard panel 4: back in the kitchen, Sean asks his favour.

Beats (docs/03 + docs/04 + docs/12, text verbatim from dialogue.json):
  N4 sentence 1 + B6 "Thanks for helping out, sir."  (Xue Xian: thumbs up)
  -> N4 sentence 2 -> Sean thinks (he asks "reluctantly") -> TONE CHOICE: polite / cheeky / dramatic
  -> B7 delivered in that tone (bow / wink / spotlight + push-in) + a matching reaction from Xue Xian
  -> Xue Xian ponders "..." -> N4 sentence 3 + B8 "Urm... I think we can make that happen."
  -> MISE-EN-PLACE (the player does it): the camera tilts down to the prep counter in front of the cast.
     The empty orange tray is in the middle with its plates and faded "ghost" pictures of every ingredient;
     the ingredients wait on the counter to the left and right. Drag each one onto the tray (mouse).
     Drop it on the tray -> it snaps to its spot (thunk, squash, dust, label pop). Drop it anywhere else
     -> it slides back home. No timer, no penalty. Jayvee's stomach growls from far away half-way through.
  -> all placed: the camera tilts back up, the loaded tray floats up to Sean, "ORDER READY!",
     hold ~1 s -> tray-slide wipe into S5.

State machine:  intro -> choice -> ask -> ponder -> agree -> montage (drag & drop) -> ready -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.tween import Spring, Value, clamp
from ..core.tray_spring import TraySpring
from .counter import CounterScene
from .kitchen import Actor
from .kitchen_stations import tex, draw_tex
from ..core.animator import clip_frames


class Piece:
    """One ingredient the player drags onto the tray (side-view art).
    `layers` = [(texture id, dx, dy, scale)] relative to the piece's foot (a topping heap has 3 slices).
    `slot`   = its spot on the tray from S4_ITEMS (lx from the tray centre, gy = row, ly = height above the
               row floor, e.g. a bun resting on the bun below). `base` = the piece it rests on (None = plate/tray).
    `home`   = where it waits on the counter (world x, foot y). `x, y` = where its foot is drawn now."""

    def __init__(self, kind, label, lx, gy, ly, layers, base):
        self.kind, self.label = kind, label
        self.lx, self.gy, self.ly = lx, gy, ly
        self.layers, self.base = layers, base
        self.home = (0.0, 0.0)
        self.x = self.y = 0.0
        self.placed = False            # sitting on the tray
        self.snap = Value(1.0)         # 0 -> 1 while it glides into its slot after a drop
        self.snap_from = (0.0, 0.0)
        self.squash = Spring(0.0, 0.0, 260, 9)

    def size(self, g=1.0):
        """(width, height) of the whole piece at group scale g (for hit tests and the hover glow)."""
        w = max(tex(t).width * sc for t, _, _, sc in self.layers) * g
        h = max(dy + tex(t).height * sc for t, _, dy, sc in self.layers) * g
        return w, h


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
        # mise-en-place objects: the prep counter waits BELOW the screen; the camera tilts down to it later
        self.tray_lift = Value(0.0)                  # 0 on the counter -> 1 at Sean's hands
        self.tray_bounce = Spring(0.0, 0.0, 300, 10)
        self.tray_spring = TraySpring(0.0, 0.0, *C.ANIM_TRAY_SPRING, C.ANIM_TRAY_MAX_LAG)   # revamp: catch dip
        self.caught = False
        self.plates, self.pieces = self._make_pieces()
        self.drag = None                             # the piece in the player's hand
        self.drag_off = (0.0, 0.0)
        self.hover = None
        self.mouse = (C.CX, C.CY)                    # game-space mouse (for the hand cursor)
        self.placed_n = 0
        self.bot_t = 0.0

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
    def _make_pieces(self):
        """S4_ITEMS (shared with S5) -> fixed plates + draggable pieces.
        Heights: a spec with a 6th field rests ON that earlier item; otherwise pieces with the same x pile up.
        An unlabelled entry is an extra slice of the heap above it (it is dragged together with it)."""
        lys, top = [], {}
        for spec in C.S4_ITEMS:
            aid, lx, sc = spec[0], spec[1], spec[3]
            if len(spec) > 5:
                low = C.S4_ITEMS[spec[5]]
                ly = lys[spec[5]] + tex(low[0]).height * low[3] * C.S4_PILE_KEEP.get(low[0], 0.92)
            else:
                ly = top.get(lx, 0.0)
            lys.append(ly)
            top[lx] = ly + tex(aid).height * sc * C.S4_PILE_KEEP.get(aid, 0.92)
        plates, pieces, owner = [], [], {}
        for i, spec in enumerate(C.S4_ITEMS):
            aid, lx, gy, sc, label = spec[:5]
            if aid == "plate":                                   # plates are already on the tray
                plates.append((lx, gy, lys[i], sc))
                owner[i] = None
            elif not label and len(spec) > 5:                    # extra slice of the heap below
                p = owner[spec[5]]
                p.layers.append((aid, lx - p.lx, lys[i] - p.ly, sc))
                owner[i] = p
            else:
                base = owner.get(spec[5]) if len(spec) > 5 else None
                p = Piece(aid, label, lx, gy, lys[i], [(aid, 0.0, 0.0, sc)], base)
                owner[i] = p
                pieces.append(p)
        for p, (hx, hy) in zip(pieces, C.S4_HOMES):
            p.home = (hx, hy)
            p.x, p.y = hx, hy
        return plates, pieces

    def _montage(self):
        """Xue Xian announces it, then the camera tilts down to the prep counter: nothing pops in."""
        self.state, self.state_t = "intro_montage", 0.0
        self.sean.pose = "idle"
        self.xue.pose = "idle"
        self.say_key("s4.montage", on_done=self._tilt_down)

    def _tilt_down(self):
        sx_x, sx_s = C.S4_SIDE_X
        # the cast steps aside, behind the counter, taking real steps (no sliding). In the idle pose the
        # Animator plays xuexian_walk_a..d once that art exists; until then the "run" pose plays his run
        # frames (xuexian_run_*, mirrored: he goes left) at walking pace. Sean uses his own walk frames.
        if len(clip_frames("xuexian_walk")) < 2:
            self.xue.pose = "run"
        self.tweens.to(self.xue, "x", sx_x, C.S4_STEP_ASIDE_S, "in_out_quad", on_done=self._xue_arrived)
        self.tweens.to(self.sean, "x", sx_s, C.S4_STEP_ASIDE_S, "in_out_quad")
        self.rig.pan_to(C.CX, C.CY - C.S4_TILT, C.S4_TILT_S)
        self.audio.sfx("whoosh", 0.6)
        self.tweens.after(C.S4_TILT_S, self._start_drag)

    def _xue_arrived(self):
        if self.xue.pose == "run":
            self.xue.pose = "idle"

    def _start_drag(self):
        self.state, self.state_t = "montage", 0.0                       # (name used by CONTROLS_STATES)
        self.window.set_mouse_visible(self.demo)                        # the cartoon hand is the cursor
        tx, ty, _ = self._tray_frame()
        self.floater(self.text_of("s4.drag_hint"), C.CX, ty + 330, (255, 255, 255), 34)

    # ---- drag & drop
    def _piece_at(self, wx, wy):
        """Topmost unplaced piece under the mouse (pieces drawn later are on top)."""
        for p in reversed(self._draw_order()):
            if p.placed:
                continue
            w, h = p.size()
            pad = C.S4_GRAB_PAD
            if abs(wx - p.x) <= w / 2 + pad and p.y - pad <= wy <= p.y + h + pad:
                return p
        return None

    def _draw_order(self):
        """Back of the counter first (higher foot y = further away)."""
        return sorted((p for p in self.pieces if not p.placed), key=lambda p: -p.home[1])

    def _grab(self, wx, wy):
        p = self._piece_at(wx, wy)
        if not p:
            return
        self.drag = p
        self.drag_off = (p.x - wx, p.y - wy)
        p.squash.kick(6)
        self.audio.sfx("thunk_grab", 0.6)

    def _over_tray(self, wx, wy):
        x, y, g = self._tray_frame()
        tt = tex("tray")
        ts = C.S4_TRAY[1] * g
        hw, h = tt.width * ts / 2 + C.S4_DROP_PAD, tt.height * ts
        return abs(wx - x) <= hw and y - h - C.S4_DROP_PAD <= wy <= y + C.S4_DROP_ABOVE

    def _release(self, wx, wy):
        p, self.drag = self.drag, None
        if p is None:
            return
        if self._over_tray(wx, wy):
            slot = self._free_slot(p)
            if slot is not None:
                if slot is not p:
                    # the two patties look the same: the dragged one takes its twin's free spot, and the
                    # twin (still on the counter) swaps places with it, so the counter shows the right picture
                    p.home, slot.home = slot.home, p.home
                    slot.x, slot.y = p.x, p.y
                    p.x, p.y = p.home
                self._place(slot, from_xy=(slot.x, slot.y))
                return
            need = p.base.label if p.base else ""
            self.floater(self.text_of("s4.need_first").format(item=need.title()), wx, wy + 160, (255, 230, 200), 32)
        self._send_home(p)

    def _free_slot(self, p):
        """The spot this piece goes to. Identical pieces (the two patties) share their spots: the lowest
        free one whose base is already on the tray. None = its base is missing (e.g. the middle bun first)."""
        for q in self.pieces:
            if q.kind == p.kind and q.label == p.label and not q.placed and (q.base is None or q.base.placed):
                return q
        return None

    def _send_home(self, p):
        """Missed the tray: no penalty, the piece just slides back to where it was."""
        self.tweens.to(p, "x", p.home[0], C.S4_HOME_S, "out_back")
        self.tweens.to(p, "y", p.home[1], C.S4_HOME_S, "out_back")
        self.audio.sfx("whoosh_flick", 0.4)

    def _place(self, p, from_xy=None):
        """Put piece p into its slot: glide in, then land (thunk, squash, dust, label)."""
        if p.placed:
            return
        p.placed = True
        p.snap_from = from_xy or (p.x, p.y)
        p.snap.v = 0.0
        self.tweens.to(p.snap, "v", 1.0, C.S4_SNAP_S, "out_cubic", on_done=lambda: self._land(p))

    def _land(self, p):
        p.squash.kick(-9)
        self.tray_bounce.kick(-6)
        x, y = self._slot_foot(p)
        self.audio.sfx("thunk_patty" if p.kind.startswith(("patty", "bun", "cheese")) else "thunk", 0.7)
        self.particles.burst("dust", x, y + 10, 8)
        self.particles.burst("spark", x, y + 40, 6)
        self.floater(p.label, x, y + p.size()[1] + 70, C.GOLD, 34)
        S.add_hype(0.5)
        self.placed_n += 1
        if self.placed_n == C.S4_GROWL_AT:
            self.tweens.after(0.3, self._growl)
        if all(q.placed for q in self.pieces):
            self.tweens.after(0.6, self._ready)

    def _growl(self):
        self.audio.sfx("stomach_growl", 0.9)
        self.rig.shake(0.35)
        gx, gy = C.S4_GROWL_AT_XY
        gy -= C.S4_TILT                                  # (the camera is tilted down right now)
        self.floater(self.text_of("s4.growl_word"), gx, gy, C.RED, 60)
        self.floater(self.text_of("s4.growl_from"), gx + 40, gy - 70, (255, 230, 200), 24)
        S.add_hype(3)

    def _bot(self, dt):
        """Demo / test player: drops one piece after another onto the tray."""
        self.bot_t += dt
        if self.bot_t < C.S4_BOT_EVERY:
            return
        self.bot_t = 0.0
        for p in self.pieces:
            if not p.placed and (p.base is None or p.base.placed) and p.snap.v >= 1.0:
                self._place(p)
                return

    # ---- the tray is one rigid group: everything on it is placed in TRAY space ----
    def _tray_frame(self):
        """(x, y, g): world position of the tray picture's TOP EDGE centre and the group scale g.
        On the counter g = 1; in Sean's hands the whole loaded tray is scaled down to the carry size.
        `tray_lift` blends the two, so the food can never be left behind or fall off."""
        cx, ts = C.S4_TRAY
        th = tex("tray").height * ts
        x0, y0 = cx, C.S4_TRAY_FOOT + th + self.tray_bounce.value * 2  # the tray stands on the counter
        hx, hy, g1 = self._hands()
        k = self.tray_lift.v
        arc = math.sin(k * math.pi) * C.S4_LIFT_ARC                    # a little hop on the way up
        if C.ANIM_ON:                                                   # in the hands: the spring's lag (catch dip)
            hx, hy = hx + self.tray_spring.off[0] * k, hy + self.tray_spring.off[1] * k
        return x0 + (hx - x0) * k, y0 + (hy - y0) * k + arc, 1.0 + (g1 - 1.0) * k

    def _hands(self):
        """Tray top edge when held: the tray's underside rests on Sean's palms (sean_carry pose)."""
        sc = self.sean.scale
        dx, dy = C.S4_CARRY_HANDS
        breathe = 1 + math.sin(self.sean.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        tray = tex("tray")
        g = C.S4_CARRY_TRAY_W / (tray.width * C.S4_TRAY[1])
        if C.ANIM_ON and self.sean.anim:            # revamp: the palms move with Sean's sway, nod and squash
            px, py = self.sean.body_point(dx, dy)
            return px, py + (tray.height * C.S4_TRAY[1] - C.S4_TRAY_SINK) * g, g
        top = self.sean.feet_y + dy * sc * breathe + (tray.height * C.S4_TRAY[1] - C.S4_TRAY_SINK) * g
        return self.sean.x + dx * sc, top, g

    def _slot_foot(self, p):
        """World position of a piece's foot in its slot on the tray (follows the tray, also in Sean's hands)."""
        x, y, g = self._tray_frame()
        return x + p.lx * g, y - p.gy * C.S4_TRAY[1] * g + p.ly * g

    # ================================================================ the tray goes to Sean, then S5
    def _ready(self):
        self.state, self.state_t = "ready", 0.0
        self.window.set_mouse_visible(True)
        self.rig.pan_to(C.CX, C.CY, C.S4_LIFT_S)                 # the camera tilts back up with the tray
        self.sean.pose = "carry"                     # palms up: the tray lands on them and stays there
        if C.ANIM_ON:
            self.sean.squash.kick(C.S4_CATCH_REACH)   # reaches up for it
        self.tweens.to(self.tray_lift, "v", 1.0, C.S4_LIFT_S, "in_out_cubic", on_done=self._ready_pop)
        self.audio.sfx("whoosh", 0.7)

    def _ready_pop(self):
        if C.ANIM_ON and not self.caught:            # revamp: first the CATCH - the weight lands in his hands
            self._catch_tray()
            self.tweens.after(C.S4_CATCH_POP_DELAY, self._ready_pop)
            return
        self.audio.sfx("ding_station", 0.9)
        self.sean.squash.kick(5)
        self.floater(self.text_of("s4.ready"), C.CX, C.CY + 200, C.GOLD, 84)
        self.particles.burst("confetti", self.sean.x, 700, 60)
        self.rig.shake(0.25)
        self.tweens.after(C.S4_HOLD_END, self._finish)

    def _catch_tray(self):
        """The loaded tray lands on Sean's palms: his knees give a little (squash), the tray keeps going
        down a few px on the spring and bounces back, the food on it squashes, a soft thump."""
        self.caught = True
        self.sean.squash.kick(-C.S4_CATCH_DIP)
        self.tray_spring.kick(-C.S4_CATCH_TRAY_KICK)
        for p in self.pieces:
            p.squash.kick(C.S4_CATCH_FOOD_SQUASH)
        self.audio.sfx(C.S4_CATCH_SFX, C.S4_CATCH_VOL, speed=0.8)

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
        if not C.ANIM_ON:           # with ANIM_ON Scene.on_update updates the speaking rigs once per frame
            self.xue.update(dt)     # (calling it again here ran their mouths at double speed)
            self.sean.update(dt)
        self.tray_bounce.update(dt)
        if C.ANIM_ON:
            self.tray_spring.update(0.0, 0.0, dt)    # only its offset is used (see _tray_frame)
        for p in self.pieces:
            p.squash.update(dt)
        if self.state == "montage" and self.demo:
            self._bot(dt)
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
        """The prep counter lives below the opening shot (the camera tilts down to it); it spans the whole width."""
        ct = tex("steel_counter")
        cs = C.S4_COUNTER_SCALE
        w, h = ct.width * cs, ct.height * cs
        for i in range(-1, 2):                                       # tiles horizontally
            arcade.draw_texture_rect(ct, arcade.LBWH(C.CX - w / 2 + i * w, C.S4_COUNTER_TOP - h, w, h))
        if self.state in ("montage", "intro_montage"):
            self._draw_waiting()
        self._draw_tray()
        self._draw_moving()

    def _draw_tray(self):
        """The orange tray + plates + ghosts + placed food, all drawn from one frame (see _tray_frame).
        Back row first, so small pieces at the front hide the foot of the tall ones behind."""
        x, y, g = self._tray_frame()
        tt = tex("tray")
        ts = C.S4_TRAY[1] * g
        arcade.draw_texture_rect(tt, arcade.XYWH(x, y - tt.height * ts / 2, tt.width * ts, tt.height * ts))
        rows = sorted({p.gy for p in self.pieces} | {pl[1] for pl in self.plates})
        for row in rows:
            for lx, gy, ly, sc in self.plates:
                if gy == row:
                    self._draw_layers([("plate", 0, 0, sc)], x + lx * g, y - gy * C.S4_TRAY[1] * g + ly * g, g)
            for p in self.pieces:
                if p.gy != row:
                    continue
                if p.placed and p.snap.v >= 1.0:
                    fx, fy = self._slot_foot(p)
                    self._draw_layers(p.layers, fx, fy, g, p.squash.value)
                elif not p.placed and self.state == "montage" and (p.base is None or p.base.placed):
                    self._draw_ghost(p)

    def _draw_ghost(self, p):
        """Faded picture of the ingredient where it belongs (a hint, it pulses gently)."""
        fx, fy = self._slot_foot(p)
        a = int(C.S4_GHOST_ALPHA * (0.75 + 0.25 * math.sin(self.time * 3 + p.lx * 0.01)))
        self._draw_layers(p.layers, fx, fy, 1.0, alpha=a)

    def _draw_waiting(self):
        """Unplaced pieces waiting on the counter (back row first)."""
        for p in self._draw_order():
            if p is not self.drag:
                self._draw_piece(p, glow=(p is self.hover))

    def _draw_moving(self):
        """Pieces gliding into their slot and the one in the player's hand (drawn over the tray)."""
        for p in self.pieces:                                        # gliding into the slot
            if p.placed and p.snap.v < 1.0:
                tx, ty = self._slot_foot(p)
                k = p.snap.v
                fx, fy = p.snap_from
                self._draw_layers(p.layers, fx + (tx - fx) * k, fy + (ty - fy) * k + math.sin(k * math.pi) * 60, 1.0)
        if self.drag:
            p = self.drag
            w, h = p.size()
            arcade.draw_ellipse_filled(p.x, p.y - 30, w * 0.8, 26, (0, 0, 0, 60))   # shadow: it is lifted
            self._draw_layers(p.layers, p.x, p.y, C.S4_DRAG_SCALE, p.squash.value)

    def _draw_piece(self, p, glow=False):
        if glow:
            w, h = p.size()
            arcade.draw_ellipse_filled(p.x, p.y + h / 2, w + 50, h + 50, (255, 240, 150, 70))
        self._draw_layers(p.layers, p.x, p.y, 1.0, p.squash.value)

    @staticmethod
    def _draw_layers(layers, fx, fy, g, squash=0.0, alpha=255):
        """Draw texture layers standing on foot point (fx, fy) at scale g; squash keeps the foot down."""
        sq = squash * 0.05
        for tid, dx, dy, sc in layers:
            t = tex(tid)
            w, h = t.width * sc * g * (1 + sq), t.height * sc * g * (1 - sq)
            bottom = fy + dy * g * (1 - sq)
            arcade.draw_texture_rect(t, arcade.XYWH(fx + dx * g, bottom + h / 2, w, h), alpha=alpha)

    def _hand_art(self, name):
        """The player's hand, seen from the BOTTOM of the screen: the (top-down) hand art turned 180 degrees so
        the arm reaches up from below with the fingers pointing up. A thin strip of the sleeve is stretched
        below it so the arm always runs down off the bottom edge. Cached per art id."""
        cache = self.__dict__.setdefault("_hand_cache", {})
        if name not in cache:
            from PIL import Image
            img = tex(name).image.convert("RGBA").transpose(Image.ROTATE_180)
            strip = img.crop((0, img.height - 3, img.width, img.height - 2))     # one row of sleeve, outlines included
            cache[name] = (arcade.Texture(img), arcade.Texture(strip.resize((img.width, 4))))
        return cache[name]

    def draw_ui(self):
        """The cartoon hand is the mouse cursor while the player fills the tray (open / gripping): it comes up
        from the bottom of the screen, fingertips at the mouse."""
        if self.state != "montage" or self.demo:
            return
        t, strip = self._hand_art("hand_grip" if self.drag else "hand_open")
        sc = C.S4_HAND_SCALE
        hx, hy = C.S4_HAND_HOTSPOT                    # fingertip in the TURNED image: x from left, y from top
        mx, my = self.mouse
        w, h = t.width * sc, t.height * sc
        left, top = mx - hx * w, my + hy * h
        arcade.draw_texture_rect(t, arcade.LBWH(left, top - h, w, h))
        arcade.draw_texture_rect(strip, arcade.LBWH(left, -20, w, top - h + 20 + 1))   # sleeve runs off the bottom

    # ================================================================ input (drag & drop)
    def on_mouse_press(self, x, y, button, modifiers):
        if self.state == "montage" and not self.dialogue.busy:
            self._grab(*self.world_mouse(x, y))
            return
        super().on_mouse_press(x, y, button, modifiers)

    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        self.mouse = self.to_game(x, y)
        if self.state == "montage":
            self.hover = self._piece_at(*self.world_mouse(x, y))

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self.mouse = self.to_game(x, y)
        if self.drag:
            wx, wy = self.world_mouse(x, y)
            self.drag.x, self.drag.y = wx + self.drag_off[0], wy + self.drag_off[1]

    def on_mouse_release(self, x, y, button, modifiers):
        if self.drag:
            self._release(*self.world_mouse(x, y))

    def on_hide_view(self):
        self.window.set_mouse_visible(True)
        super().on_hide_view()
