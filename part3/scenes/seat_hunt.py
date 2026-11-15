"""S1 - The Seat Hunt. Storyboard panel 1: Jayvee and Sean at the counter after paying.

Beats (docs/03 + docs/04, text verbatim from dialogue.json):
  N1a narration -> Jayvee's stomach growls (comic shake) -> B1 "I will find seats for us"
  -> ONE choice: window seat / aircon / anywhere (Hype + stored in S.choices["seat"] for later gags)
  -> N1b narration + B2 "Alright, I will catch up with you" -> Jayvee walks off to the left, out of the frame
  -> EXPLORE ("S1 explore area plan", 14 Nov): the player walks Sean around while the order is being made.
       counter: menu board, kiosk, Joshua, the customers
       walk out of the right edge -> the camera slides over to the LOBBY (scenes/lobby.py): sauce station,
       napkin dispenser, window, Employee of the Month board, claw machine mini-game (scenes/claw.py),
       Joshua behind a plant, the cleaning robot
  -> the kitchen bell rings (enough things found / time / SPACE) -> S2, which opens with that bell.

Controls while exploring: click a thing = Sean walks there and looks at it; click the floor = walk there;
A / D or the arrow keys = walk; SPACE = skip ahead to the bell.

State machine:  intro -> walkoff -> explore (area "counter" / "lobby", claw game on top) -> bell -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect
from .counter import CounterScene, counter_bg
from .counter import CastActor
from .lobby import Lobby
from .claw import ClawGame

K = arcade.key
LEFT_KEYS = (K.A, K.LEFT)
RIGHT_KEYS = (K.D, K.RIGHT)


class SeatHuntScene(CounterScene):
    index = 1
    static_camera = C.S1_STATIC_CAMERA     # the camera only moves to slide between the two areas

    def __init__(self, flow, n=1):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.setup_counter()
        self.jayvee = CastActor("jayvee", C.S12_JAYVEE_X, C.S12_FEET_Y, C.S12_CAST_SCALE)
        self.speaking_rigs = {"Sean": self.sean, "Jayvee": self.jayvee, "Joshua": self.joshua}
        self.found: set[str] = set()       # things already looked at (both areas)
        self.hover = None
        self.step_t = 0.0
        self.setup_customers()              # real customers queue at the counter and walk back (if their art exists)
        self.lobby = Lobby(self)
        self.area, self.sliding = "counter", False
        self.sip_wait = 0                    # >0 while Joshua is sipping before his line (counts as talking)
        self.claw = None                    # ClawGame while the close-up is open
        self.walk_to = None                 # world x Sean is walking to (click to walk)
        self.roam_v = 0.0                   # Sean's walking velocity, px/s (eased: no instant start / stop / turn)
        self.pending = None                 # thing to look at once he gets there
        self.keys: set[int] = set()
        self.roam_t = 0.0
        self.bell_rung = False
        self.bell_in = None                 # seconds until the bell (after the last find)
        self.arch_said = False
        self.all_found_paid = False
        self.bot_route = ["lobby"] + list(C.S1_BOT_ROUTE) if self.demo else []
        self.music(C.S1_MUSIC)
        self.tweens.after(0.5, lambda: self.say_key("s1.intro", on_done=self._growl))

    # ================================================================ story beats
    def _growl(self):
        """Extra comedy beat (docs/12): Jayvee's stomach growls, the whole screen shakes."""
        j = self.jayvee
        j.pose = "hungry"
        j.squash.kick(6)
        self.audio.sfx("stomach_growl", 0.9)
        self.audio.meme("growl")
        self.rig.shake(C.S1_GROWL_SHAKE)
        hx, hy = j.head
        self.floater(self.text_of("s1.growl_word"), hx, hy - 260, (255, 140, 60))
        self.tweens.after(1.0, lambda: self.say_key("s1.growl", on_done=self._seats))

    def _seats(self):
        self.jayvee.pose = "idle"
        self.say_key("s1.seats", on_done=self._ask_seat)

    def _ask_seat(self):
        self.dialogue.ask(self.text_of("s1.seat_prompt"), self.text_of("s1.seat_options"), self._picked_seat)
        if self.demo:
            self.tweens.after(0.5, lambda: self.dialogue._pick(C.S1_BOT_SEAT))

    def _picked_seat(self, i, label):
        S.choices["seat"] = C.S1_SEAT_CHOICES[i]
        self.hud.hype_from(C.CX, C.CY)                   # the "+N HYPE" number flies from the choice to the meter
        S.add_hype(C.S1_SEAT_HYPE[i])
        self.jayvee.pose = "excited"
        self.jayvee.squash.kick(5)
        self.say_lines(self.text_of("s1.seat_reply")[i], on_done=self._agree)

    def _agree(self):
        self.jayvee.pose = "idle"
        self.say_key("s1.agree", on_done=self._walk_off)

    def _walk_off(self):
        """Jayvee leaves the counter (docs/03: 2.5 s, to the left). The Actor turns x-speed into a walking bob."""
        self.state, self.state_t = "walkoff", 0.0
        self.tweens.to(self.jayvee, "x", C.S1_WALK_OFF_X, C.S1_WALK_OFF_S, "in_out_quad", on_done=self._explore)
        if not self.static_camera:          # static camera: Jayvee simply walks out of the frame
            self.rig.pan_to(C.CX - 140, C.CY, C.S1_WALK_OFF_S * 0.6)
            self.tweens.after(C.S1_WALK_OFF_S * 0.7, lambda: self.rig.pan_to(C.CX, C.CY, 1.2))

    def _explore(self):
        self.jayvee.visible = False
        self.state, self.state_t = "explore", 0.0
        self.audio.sfx("pop", 0.5)

    def _ring_bell(self):
        """The kitchen bell: the order is (almost) ready -> back to the counter -> S2 starts with this bell."""
        if self.bell_rung:
            return
        self.bell_rung = True
        self.walk_to, self.pending, self.bell_in = None, None, None
        self.keys.clear()
        if self.claw:
            self.claw.close()
        self.audio.sfx("ding_station", 0.9)
        wx, wy = self.screen_to_world(C.CX, C.H - 260)
        self.floater(self.text_of("s1.lobby.bell_word"), wx, wy, C.GOLD, 64)
        self.tweens.after(0.7, lambda: self.say_key("s1.lobby.bell", on_done=self._finish))

    def _finish(self):
        if self.state == "done" or self.flow.transitions.active:
            return
        self.state = "done"
        self.audio.sfx("whoosh", 0.7)
        self.flow.complete(1, stars=0, hype=0)

    # ================================================================ per frame
    def update_scene(self, dt):
        self.update_counter(dt)
        if self.area == "lobby" and not self.sliding:
            self.npc_gap = max(self.npc_gap, 0.5)        # nobody new walks in while Sean is away from the counter
        self.update_customers(dt)
        self.lobby.update(dt)
        if self.claw:
            self.claw.update(dt)
        # With ANIM_ON the Animator plays Jayvee's walk frames by distance and plays the footsteps itself.
        # The block below is only the kill-switch path (ANIM_ON = False = the old manual 2-frame toggle).
        if self.state == "walkoff" and not C.ANIM_ON:
            self.jayvee.pose = "walk_a" if int(self.jayvee.phase / math.pi) % 2 == 0 else "walk_b"
            self.step_t += dt
            if self.step_t >= C.S1_STEP_EVERY:
                self.step_t = 0.0
                self.audio.sfx("sprite_walking_sound", 0.45)
        if self.state == "explore":
            self._roam(dt)

    def _roam(self, dt):
        if self.bell_rung or self.claw:
            return
        busy = self._busy()
        s = self.sean
        d = (1 if self.keys & set(RIGHT_KEYS) else 0) - (1 if self.keys & set(LEFT_KEYS) else 0)
        # Smooth walk (Sean, 15 Nov): the velocity eases towards what is wanted, so he speeds up, slows down
        # and turns round (through a short stop) instead of snapping to full speed. Walk frames follow distance.
        want = 0.0
        if busy:
            pass                                          # slow to a stop while someone is talking
        elif d:
            self.walk_to = self.pending = None
            want = d * C.S1_ROAM_SPEED
        elif self.walk_to is not None:
            dx = self.walk_to - s.x
            if abs(dx) <= max(2.0, abs(self.roam_v) * dt):
                s.x, self.walk_to, self.roam_v = self.walk_to, None, 0.0
                self._arrived()
                if self.claw:                             # the claw machine opened: everything else waits
                    return
            else:                                         # slow down on the last stretch
                speed = min(C.S1_ROAM_SPEED, max(C.S1_ROAM_ARRIVE_MIN, abs(dx) * C.S1_ROAM_ARRIVE_K))
                want = speed if dx > 0 else -speed
        rate = C.S1_ROAM_ACCEL if abs(want) > abs(self.roam_v) and want * self.roam_v >= 0 else C.S1_ROAM_DECEL
        dv = want - self.roam_v
        self.roam_v += max(-rate * dt, min(rate * dt, dv))
        s.x += self.roam_v * dt
        # the two areas and their edges
        if self.area == "counter":
            s.x = max(C.S1_ROAM_MIN_X, s.x)
            if s.x > C.S1_EXIT_RIGHT_X and not self.sliding:
                self._go_area("lobby")
        else:
            lo, hi = self.lobby.w(C.S1_LOBBY_EXIT_LEFT_X), self.lobby.w(C.S1_LOBBY_MAX_X)
            if s.x < lo and not self.sliding:
                self._go_area("counter")
            elif s.x > hi:
                s.x = hi
                if self.walk_to is not None and self.walk_to > hi:
                    self.walk_to = None
                if not self.arch_said and not busy:
                    self.arch_said = True
                    self.say_key("s1.lobby.arch")
            if s.x < hi - 200:
                self.arch_said = False
        # the bell: enough found, or out of time (the clock only runs while nobody is talking)
        if not busy:
            self.roam_t += dt
        if self.bell_in is not None and not busy:
            self.bell_in -= dt
            if self.bell_in <= 0:
                self._ring_bell()
                return
        if self.bell_in is None and not busy and (len(self.found) >= C.S1_FINDS_TO_END or self.roam_t > C.S1_ROAM_S):
            self.bell_in = C.S1_BELL_DELAY
        if self.demo and not busy and self.walk_to is None and self.bell_in is None:
            self._bot_step()

    def _bot_step(self):
        """Demo / recording: walk to the lobby, then visit the route's things, then the bell."""
        if not self.bot_route:
            self.bell_in = 0.4
            return
        nxt = self.bot_route.pop(0)
        if nxt == "lobby":
            self.walk_to = self.lobby.w(C.S1_LOBBY_ENTER_X) if self.area == "lobby" else C.S1_EXIT_RIGHT_X + 60
        else:
            self._walk_to_thing(nxt)

    def _go_area(self, area):
        """Slide the camera to the other area; Sean keeps walking into it."""
        self.area, self.sliding = area, True
        tx = self.lobby.w(C.W / 2) if area == "lobby" else C.CX
        self.rig.pan_to(tx, C.CY, C.S1_AREA_SLIDE_S, "in_out_cubic")
        self.audio.sfx("whoosh", 0.35)
        self.tweens.after(C.S1_AREA_SLIDE_S, self._slide_done)
        self.speaking_rigs["Joshua"] = self.lobby.joshua if area == "lobby" else self.joshua
        keep = self.pending and self.pending in self._things()
        if not keep:
            self.pending = None
            if not (self.keys & set(LEFT_KEYS + RIGHT_KEYS)):
                self.walk_to = self.lobby.w(C.S1_LOBBY_ENTER_X) if area == "lobby" else C.S1_COUNTER_ENTER_X

    def _slide_done(self):
        self.sliding = False

    # ================================================================ things to look at
    def _things(self):
        """{id: ((cx, cy, w, h) world rect, world x where Sean stands)} for the CURRENT area."""
        if self.area == "lobby":
            return self.lobby.hotspots()
        spots = dict(C.S1_HOTSPOTS)
        if counter_bg() == C.S12_BG_V2:     # the front kiosk is gone: point at the one that is left
            spots["kiosk"] = C.S1_KIOSK_HOTSPOT_V2
        out = {hid: (r, C.S1_COUNTER_STAND.get(hid, r[0])) for hid, r in spots.items()}
        for c in self.customers:            # a customer standing at the counter can be looked at too
            if c.state == "order" and c.visible:
                h = 875 * c.scale
                out["customer"] = ((c.x, c.feet_y + h * 0.5, 150, h * 0.95), c.x + 260)
                break
        return out

    @property
    def total_things(self):
        return len(C.S1_HOTSPOTS) + 1 + len(C.S1_LOBBY_HOTSPOTS)   # counter (+ customer) + lobby

    def _thing_at(self, wx, wy):
        for hid, ((cx, cy, w, h), _) in self._things().items():
            if abs(wx - cx) <= w / 2 and abs(wy - cy) <= h / 2:
                return hid
        return None

    def _walk_to_thing(self, hid):
        things = self._things()
        if hid not in things:
            return
        stand = things[hid][1]
        if abs(self.sean.x - stand) < 24:
            self._look(hid)
        else:
            self.walk_to, self.pending = stand, hid

    def _arrived(self):
        if self.pending:
            hid, self.pending = self.pending, None
            if hid in self._things():
                self._look(hid)

    def _look(self, hid):
        """Sean is next to it: count the find, then the joke / gag / mini-game."""
        if hid not in self.found:
            self.found.add(hid)
            sx, sy = self.world_to_screen(self.sean.x, self.sean.feet_y + 500)
            self.hud.hype_from(sx, sy)
            S.add_hype(C.S1_HOTSPOT_HYPE)
            if len(self.found) >= self.total_things and not self.all_found_paid:
                self.all_found_paid = True
                S.add_hype(C.S1_ALL_FOUND_HYPE)
                self.floater(self.text_of("s1.lobby.all_found"), self.sean.x, 760, C.GOLD, 54)
        if hid not in ("joshua", "joshua2"):         # Joshua's own sound is the sip
            self.audio.sfx("pop", 0.7)
        if hid == "claw":
            self.walk_to = None
            self.claw = ClawGame(self, self._claw_closed, bot=self.demo)
        elif self.area == "lobby":
            self.lobby.act(hid)
        elif hid == "joshua":
            S.joshua_noticed = True
            self.sip_then_say(self.joshua, "s1.hot.joshua")
        else:
            self.say_key(f"s1.hot.{hid}")

    def _busy(self):
        return self.dialogue.busy or self.sip_wait > 0

    def sip_then_say(self, actor, key, on_done=None, lead=0.0):
        """Joshua takes a slurp of his drink first (sip sound + a little squash), THEN says his line (Sean, 14 Nov).
        The gap counts as talking, so no other line, walk or the bell cuts in between."""
        self.sip_wait += 1

        def sip():
            actor.squash.kick(4)
            if actor is self.joshua:
                self.joshua_sip.kick(8)              # the counter Joshua's sip bob (CounterScene)
            self.audio.sfx(C.S1_SIP_SFX, C.S1_SIP_VOL)

        def say():
            self.sip_wait -= 1
            self.say_key(key, on_done=on_done)
        self.tweens.after(lead, sip) if lead > 0 else sip()
        self.tweens.after(lead + C.S1_SIP_LINE_DELAY, say)

    def _claw_closed(self, won):
        self.claw = None
        if self.bell_rung:
            return
        if won:
            self.hud.hype_from(C.CX, C.CY)
            S.add_hype(C.S1_CLAW_WIN_HYPE)
            self.sean.squash.kick(6)
        self.say_key("s1.lobby.claw_won" if won else "s1.lobby.claw_lost")

    # ================================================================ coordinates (camera slides between areas)
    def screen_to_world(self, x, y):
        cx, cy = self.camera.position
        return x + cx - C.W / 2, y + cy - C.H / 2

    def world_to_screen(self, x, y):
        cx, cy = self.camera.position
        return x - cx + C.W / 2, y - cy + C.H / 2

    # ================================================================ draw
    def draw_world(self):
        self.draw_set()
        self.lobby.draw_back()
        if self.area == "counter" or self.sliding:
            self.draw_customers()           # always behind Joshua
        if self.state == "explore" and not self.claw and not self.bell_rung:
            self._draw_hotspots()
            self._draw_signs()
        self.draw_joshua()
        self.jayvee.draw()
        self.sean.draw()
        self.lobby.draw_front()
        self.draw_floaters()

    def _draw_hotspots(self):
        """Clickable things glow gold and carry a bouncing "?" badge until they have been looked at."""
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        for hid, ((cx, cy, w, h), _) in self._things().items():
            hov = hid == self.hover
            done = hid in self.found
            a = int((230 if hov else 110 + 110 * pulse) * (0.45 if done else 1))
            grow = 1.06 if hov else 1.0
            arcade.draw_lbwh_rectangle_outline(cx - w * grow / 2, cy - h * grow / 2, w * grow, h * grow,
                                               (*C.GOLD, a), 8 if hov else 6)
            if not done:
                bx, by = cx + w / 2 - 4, cy + h / 2 + 6 + math.sin(self.time * 5 + cx) * 6
                arcade.draw_circle_filled(bx, by, 24, C.BLACK)
                arcade.draw_circle_filled(bx, by, 19, C.GOLD)
                self.text.draw(f"q{hid}", "?", bx, by - 12, 26, C.BLACK,
                               anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_signs(self):
        """A pulsing sign at the edge Sean can leave by: 'Lobby ->' at the counter, '<- Counter' in the lobby."""
        bob = math.sin(self.time * 4) * 10
        if self.area == "counter":
            x, key = C.W - 150 + bob, "s1.lobby.sign_lobby"
        else:
            x, key = self.lobby.w(150) - bob, "s1.lobby.sign_counter"
        y = C.S1_SIGN_Y
        outlined_rounded_rect(x, y, 230, 64, 18, (255, 250, 235), C.BLACK, 5)
        self.text.draw(f"sign{self.area}", self.text_of(key), x, y - 11, 26, C.BLACK, anchor_x="center",
                       font_name=C.FONT_BOLD)

    def draw_ui(self):
        if self.claw:
            self.claw.draw()
            return
        if self.state != "explore" or self._busy() or self.bell_rung:
            return
        left = max(0.0, C.S1_ROAM_S - self.roam_t)
        found = self.text_of("s1.lobby.found").format(n=len(self.found), m=self.total_things)
        y = C.HINT_PILL_Y + 54
        arcade.draw_lbwh_rectangle_filled(C.CX - 300, y, 600, 6, (0, 0, 0, 120))
        arcade.draw_lbwh_rectangle_filled(C.CX - 300, y, 600 * left / C.S1_ROAM_S, 6, C.RED)
        outlined_rounded_rect(C.CX, y + 40, 220, 44, 14, (255, 250, 235), C.BLACK, 4)
        self.text.draw("found", found, C.CX, y + 31, 20, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)

    def controls(self):
        if self.claw:
            return self.text_of("s1.lobby.claw_controls")
        return super().controls()

    # ================================================================ input
    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        ok = self.state == "explore" and not self.claw and not self.bell_rung
        self.hover = self._thing_at(*self.world_mouse(x, y)) if ok else None

    def on_mouse_press(self, x, y, button, modifiers):
        if self.claw and not self.dialogue.busy:
            self.claw.drop()
            return
        if self.state == "explore" and not self._busy() and not self.bell_rung:
            wx, wy = self.world_mouse(x, y)
            hid = self._thing_at(wx, wy)
            if hid:
                self._walk_to_thing(hid)
            else:                                         # click on the floor: walk there
                self.walk_to, self.pending = wx, None
            return
        super().on_mouse_press(x, y, button, modifiers)

    def on_key_scene(self, sym):
        if self.claw:
            if sym in (K.SPACE, K.ENTER, K.RETURN):
                self.claw.drop()
            elif sym == K.ESCAPE:
                self.claw.close()
            return
        if self.state != "explore" or self.bell_rung:
            return
        if sym in LEFT_KEYS + RIGHT_KEYS:
            self.keys.add(sym)
        elif sym in (K.SPACE, K.ENTER, K.RETURN) and not self._busy():
            self._ring_bell()

    def on_key_release(self, symbol, modifiers):
        self.keys.discard(symbol)
