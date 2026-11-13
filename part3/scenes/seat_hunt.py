"""S1 - The Seat Hunt (alpha). Storyboard panel 1: Jayvee and Sean at the counter after paying.

Beats (docs/03 + docs/04, text verbatim from dialogue.json):
  N1a narration -> Jayvee's stomach growls (comic shake) -> B1 "I will find seats for us"
  -> ONE choice: window seat / aircon / anywhere (Hype + stored in S.choices["seat"] for later gags)
  -> N1b narration + B2 "Alright, I will catch up with you" -> Jayvee walks off to the left, camera follows
  -> free look-around: click the menu board, the ice cream sign, the kiosk or Joshua for a one-liner
  -> SPACE (or time out) -> wipe to S2.

State machine:  intro -> walkoff -> explore -> done
"""
import math
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect
from .counter import CounterScene
from .counter import CastActor

K = arcade.key


class SeatHuntScene(CounterScene):
    index = 1

    def __init__(self, flow, n=1):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.setup_counter()
        self.jayvee = CastActor("jayvee", C.S12_JAYVEE_X, C.S12_FEET_Y, C.S12_CAST_SCALE)
        self.speaking_rigs = {"Sean": self.sean, "Jayvee": self.jayvee, "Joshua": self.joshua}
        self.found: set[str] = set()       # hotspots already clicked
        self.hover = None
        self.step_t = 0.0
        self.setup_customers()              # real customers queue at the counter and walk back (if their art exists)
        self.music(C.S1_MUSIC)
        self.tweens.after(0.5, lambda: self.say_key("s1.intro", on_done=self._growl))

    # ================================================================ story beats
    def _growl(self):
        """Extra comedy beat (docs/12): Jayvee's stomach growls, the whole screen shakes."""
        j = self.jayvee
        j.pose = "hungry"
        j.squash.kick(6)
        self.audio.sfx("stomach_growl", 0.9)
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
        self.rig.pan_to(C.CX - 140, C.CY, C.S1_WALK_OFF_S * 0.6)
        self.tweens.after(C.S1_WALK_OFF_S * 0.7, lambda: self.rig.pan_to(C.CX, C.CY, 1.2))

    def _explore(self):
        self.jayvee.visible = False
        self.state, self.state_t = "explore", 0.0
        self.audio.sfx("pop", 0.5)

    def _finish(self):
        if self.state == "done" or self.flow.transitions.active:
            return
        self.state = "done"
        self.audio.sfx("whoosh", 0.7)
        self.flow.complete(1, stars=0, hype=0)

    # ================================================================ per frame
    def update_scene(self, dt):
        self.update_counter(dt)
        self.update_customers(dt)
        # With ANIM_ON the Animator plays Jayvee's walk frames by distance and plays the footsteps itself.
        # The block below is only the kill-switch path (ANIM_ON = False = the old manual 2-frame toggle).
        if self.state == "walkoff" and not C.ANIM_ON:
            self.jayvee.pose = "walk_a" if int(self.jayvee.phase / math.pi) % 2 == 0 else "walk_b"
            self.step_t += dt
            if self.step_t >= C.S1_STEP_EVERY:
                self.step_t = 0.0
                self.audio.sfx("sprite_walking_sound", 0.45)
        if self.state == "explore" and not self.dialogue.busy:
            limit = 1.0 if self.demo else C.S1_EXPLORE_S
            if self.state_t > limit:
                self._finish()

    # ================================================================ hotspots
    def _hotspot_at(self, wx, wy):
        for hid, (cx, cy, w, h) in C.S1_HOTSPOTS.items():
            if abs(wx - cx) <= w / 2 and abs(wy - cy) <= h / 2:
                return hid
        return None

    def _click_hotspot(self, hid):
        if hid not in self.found:
            self.found.add(hid)
            S.add_hype(C.S1_HOTSPOT_HYPE)
        if hid == "joshua":
            S.joshua_noticed = True
            self.joshua.squash.kick(6)
        self.audio.sfx("pop", 0.7)
        self.state_t = min(self.state_t, C.S1_EXPLORE_S - 4.0)   # give time to read the joke
        self.say_key(f"s1.hot.{hid}")

    # ================================================================ draw
    def draw_world(self):
        self.draw_set()
        self.draw_customers()               # always behind Joshua
        if self.state == "explore":
            self._draw_hotspots()
        self.draw_joshua()
        self.jayvee.draw()
        self.sean.draw()
        self.draw_floaters()

    def _draw_hotspots(self):
        """Clickable things glow gold and carry a bouncing "?" badge until they have been clicked."""
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        for hid, (cx, cy, w, h) in C.S1_HOTSPOTS.items():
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

    def draw_ui(self):
        if self.state != "explore" or self.dialogue.busy:
            return
        left = max(0.0, C.S1_EXPLORE_S - self.state_t)
        if C.DIALOGUE_BAR:          # team look: the hint pill (Scene.controls) + a thin timer above it
            y = C.HINT_PILL_Y + 54
            arcade.draw_lbwh_rectangle_filled(C.CX - 300, y, 600, 6, (0, 0, 0, 120))
            arcade.draw_lbwh_rectangle_filled(C.CX - 300, y, 600 * left / C.S1_EXPLORE_S, 6, C.RED)
            return
        y = 70 + math.sin(self.time * 3) * 4
        outlined_rounded_rect(C.CX, y, 900, 70, 20, (255, 250, 235), C.BLACK, 5)
        self.text.draw("hint", self.text_of("s1.explore_hint"), C.CX, y - 12, 26, C.BLACK,
                       anchor_x="center", font_name=C.FONT_BOLD)
        arcade.draw_lbwh_rectangle_filled(C.CX - 400, y - 32, 800 * left / C.S1_EXPLORE_S, 6, C.RED)

    # ================================================================ input
    def on_mouse_motion(self, x, y, dx, dy):
        super().on_mouse_motion(x, y, dx, dy)
        self.hover = self._hotspot_at(*self.world_mouse(x, y)) if self.state == "explore" else None

    def on_mouse_press(self, x, y, button, modifiers):
        if self.state == "explore" and not self.dialogue.busy:
            hid = self._hotspot_at(*self.world_mouse(x, y))
            if hid:
                self._click_hotspot(hid)
                return
        super().on_mouse_press(x, y, button, modifiers)

    def on_key_scene(self, sym):
        if sym in (K.SPACE, K.ENTER, K.RETURN) and self.state == "explore" and not self.dialogue.busy:
            self._finish()
