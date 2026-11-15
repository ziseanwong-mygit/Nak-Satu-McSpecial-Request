"""S5 - Tray Run (alpha). Sean carries the loaded tray across the dining hall to Jayvee's table.

State machine:  intro (Sean holds the tray loaded in S4 + dialogue) -> card (how to play) -> play -> win | slip | lost

What is simulated where:
  Sean      hand-written platformer physics: momentum, skid, jump (coyote time, jump buffer, short hop), brace
  Tray      Pymunk, in the tray's own frame of reference (see trayrun_tray.py)
  Hazards   simple boxes at floor level; touching one with the shoes = slip = Game Over (proposal rule)
  Camera    the world is 9600 px wide; we move the camera rig's base so shake/drift still work on top

Keyboard only (a platformer). The demo bot (`_bot_keys`) presses the same keys a player would.
"""
import json
import math
import random
import arcade
from .. import config as C
from ..state import S
from ..core.draw import outlined_rounded_rect, draw_star
from ..core.scene import Scene
from ..core.walkcycle import WalkCycle
from ..core.tween import Spring, Value, clamp, out_cubic, smoothstep
from .kitchen_stations import tex, draw_tex, rot
from .kitchen import script
from .trayrun_tray import Tray
from ..core.tray_spring import TraySpring
from ..core.animator import Animator
from ..core.assets import get_assets

K = arcade.key
KEYS_LEFT, KEYS_RIGHT = (K.LEFT, K.A), (K.RIGHT, K.D)
KEYS_JUMP, KEYS_BRACE = (K.SPACE, K.UP, K.W), (K.DOWN, K.S)

_meta = None
_mirrored = {}


def feet_to_centre(sprite_id):
    """Vector (px, unscaled) from a character's feet point to the centre of its image.
    prep_assets.py stored the feet / ground point of every pose in meta.json."""
    global _meta
    if _meta is None:
        _meta = json.loads((C.GEN_DIR / "characters" / "meta.json").read_text(encoding="utf-8"))["sprites"]
    m = _meta.get(sprite_id, {})
    w, h = m.get("size", (tex(sprite_id).width, tex(sprite_id).height))
    fx, fy = m.get("feet") or m.get("ground") or (w / 2, h)
    return w / 2 - fx, fy - h / 2


def mirrored(asset_id):
    """Left-facing copy of a PROP texture (never used for Sean: his polo is asymmetric)."""
    if asset_id not in _mirrored:
        _mirrored[asset_id] = tex(asset_id).flip_left_right()
    return _mirrored[asset_id]


class _Talker:
    """Jayvee at the S5 goal: just enough of an actor for the dialogue (talking flag) and the Animator."""

    def __init__(self, name, scale):
        self.name, self.talking = name, False
        self.anim = Animator(name, scale)

    def update(self, dt):
        self.anim.update(dt, 0.0, self.talking)


class Hazard:
    def __init__(self, index, kind, x):
        self.index, self.kind, self.x = index, kind, float(x)
        self.spec = C.S5_HAZARD_SPEC[kind]
        self.awake = False          # moving hazards start rolling when Sean gets close
        self.harmless = False       # set after a last-chance save: this one cannot trip Sean again
        self.spin = 0.0
        self.t = random.random() * 6

    @property
    def speed(self):
        return self.spec["speed"] if self.awake else 0.0


class TrayRunScene(Scene):
    index = 5
    bg_color = (40, 30, 26)
    music_intensity = 0.6

    def __init__(self, flow, n=5):
        super().__init__(flow)

    # ================================================================ setup
    def setup(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.real_t = 0.0                   # un-slowed clock (the slip runs in slow motion)
        self.keys = set()                   # keys held by the player
        self.held = set()                   # player keys + demo bot keys, refreshed every frame
        # --- Sean ---
        self.x, self.y = float(C.S5_START_X), 0.0       # y = height above the floor
        self.vx = self.vy = 0.0
        self.ax = 0.0                       # smoothed acceleration (drives the tray and the lean)
        self.on_ground = True
        self.air_t = 0.0                    # time since Sean left the ground (coyote time)
        self.jump_buf = 0.0                 # time left on a buffered jump press
        self.jump_cut = False
        self.brace = False
        self.pose = "carry"
        self.step_phase = 0.0                # counts footsteps (sound + bob)
        self.stride = 0.0                    # walk-cycle phase, 1.0 = two steps; runs backwards when walking left
        self.cycle = WalkCycle("sean", C.S5_WALK_BASE)
        self.squash = Spring(0.0, 0.0, 260, 11)
        self.spin = Value(0.0)              # slip rotation
        # --- world ---
        self.cam_x = 0.0
        self.tray = Tray()
        self.tilt = 0.0
        self.hazards = [Hazard(i, k, x) for i, (k, x) in enumerate(C.S5_HAZARDS)]
        self.slip_at, self.spill_origin = 0.0, (0.0, 0.0)
        self.catch_used = False             # the last-chance catch works once per run
        self.catch_t, self.catch_hz, self.catch_tick = 0.0, None, 0.0
        self.safe_t = 0.0                   # seconds of slip immunity after a save
        self.fallen = []                    # items that left the tray: simple falling sprites
        self.floaters = []
        self.lost = 0
        self.stars = 0
        self.win = False
        self.banner = dict(text="", t=99.0)
        self.card_pop = Value(0.0)
        self.flash = Value(0.0)
        self.hint_t = 0.0
        self.jayvee_pose = "idle"
        self.jayvee_hop = Spring(0.0, 0.0, 200, 8)
        self.jayvee_talk = _Talker("jayvee", C.S5_JAYVEE_SCALE) if C.ANIM_ON else None
        if self.jayvee_talk:
            self.speaking_rigs = {"Jayvee": self.jayvee_talk}   # the dialogue flaps his mouth during his lines
        self.bot_slips = (self.demo and C.S5_BOT_SLIPS_FIRST and S.retries.get(5, 0) == 0)

        full = tex("bg_dining1")
        self.bg = full.crop(C.S5_BG_CROP, 0, full.width - 2 * C.S5_BG_CROP, full.height)
        self.bg_flip = self.bg.flip_left_right()        # every second tile is mirrored: seamless scrolling
        self.particles.emitter("dust", C.CX, 300, 3, spread=(900, 250))
        self.audio.loop("crowd_background_noise", "amb", 0.40)      # required S5 bed (docs/08)
        self._music("intro")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT
        # revamp: the drawn tray follows Sean's hands through a damped spring (lag + bounce), see _update_tray_spring
        self.jump_t = 0.0                   # time since take-off (crouch frame for the push-off)
        self.land_t = 0.0                   # time left in the landing crouch
        self.was_walking = False
        self.shown = None                   # frame key drawn last frame: ("walk", i) or ("pose", sprite id)
        self.fade_from, self.fade = None, 1.0   # cross-fade between two frame keys (CARRY_XFADE_S)
        self.palm_d = [0.0, 0.0]            # palms of the frame on screen relative to sean_carry's (smoothed)
        hx, hy = self._hands_pos()
        self.tray_spring = TraySpring(hx, hy, *C.ANIM_TRAY_SPRING, C.ANIM_TRAY_MAX_LAG)
        self.step_side = 1                  # which foot lands next: the tray rolls a little to that side
        self._start_intro()

    # ================================================================ intro: the food drops onto the tray
    def _start_intro(self):
        if C.S5_INTRO_DROP:                 # optional: the food drops in again (off: the tray arrives loaded from S4)
            for i, it in enumerate(self.tray.items):
                it.fly = 900.0
                self.tweens.to(it, "fly", 0.0, 0.55, "out_bounce", delay=0.5 + i * 0.12,
                               on_done=lambda *_: self._thunk())
        self.tweens.after(0.4, lambda: self.dialogue.play_key(
            "s5.intro", {"Xue Xian": C.S5_XUEXIAN_BUBBLE}, on_done=self._show_card))

    def _thunk(self):
        self.audio.sfx("thunk_grab", 0.7, speed=random.uniform(0.9, 1.2))
        self.squash.kick(4)
        self.particles.burst("dust", self.x, self._tray_pos()[1], 5)

    def _show_card(self):
        self.state, self.state_t = "card", 0.0
        self.audio.sfx("pop", 0.6)
        self.tweens.to(self.card_pop, "v", 1.0, 0.5, "out_back")

    def _go(self):
        if self.state != "card":
            return
        self.state, self.state_t = "play", 0.0
        self._music("play")
        self.banner = dict(text=script()["s5.go"], t=0.0)
        self.audio.sfx("chime", 0.8)
        self.rig.shake(0.2)

    def _music(self, phase):
        """Each phase of the scene has its own song (intro/card -> run); endings get a jingle."""
        self.audio.play_track(C.S5_MUSIC[phase], C.S5_MUSIC_VOL[phase])

    def _jingle(self, kind):
        self.audio.stop_track()
        name, vol = C.S5_JINGLE[kind]
        self.audio.sfx(name, vol)

    # ================================================================ per frame
    def update_scene(self, dt):
        self.state_t += dt
        real = dt / max(self.time_scale, 1e-3)
        self.real_t += real
        self.banner["t"] += real
        self.squash.update(dt)
        if C.ANIM_ON:
            self._update_carry_anim(dt)
        self.jayvee_hop.update(dt)
        self.held = self.keys | (self._bot_keys() if self.demo else set())
        if self.state == "card" and self.demo and self.state_t > 0.9:
            self._go()
        if self.state == "play":
            self._move_sean(dt)
            self._update_hazards(dt)
            self._check_tray()
            self._check_goal()
            self.hint_t += dt
        elif self.state == "catch":
            self._update_catch(real)
        elif self.state in ("slip", "win", "lost"):
            self._coast(dt)
        self.tray.step(dt, self.ax if self.state == "play" else 0.0, not self.on_ground, self.brace)
        self._update_tray_spring(dt)
        self._update_tilt(dt)
        self._update_fallen(dt)
        self._update_camera(dt)
        for f in self.floaters:
            f["t"] += real
        self.floaters = [f for f in self.floaters if f["t"] < C.S5_FLOATER_SECONDS]
        self.audio.set_intensity(0.55 + 0.35 * clamp(self.x / C.S5_GOAL_X) if self.state == "play" else 0.3)
        if self.state == "slip" and self.real_t - self.slip_at > C.S5_SLIP_END_S and not self.flow.transitions.active:
            self.flow.fail(5, script()["s5.fail_slip"])
        if self.state == "lost" and self.state_t > 1.6 and not self.flow.transitions.active:
            self.flow.fail(5, script()["s5.fail_lost"])

    # ---------------------------------------------------------------- Sean's movement
    def _move_sean(self, dt):
        if dt <= 0:
            return
        h = self.held
        direction = (1 if any(k in h for k in KEYS_RIGHT) else 0) - (1 if any(k in h for k in KEYS_LEFT) else 0)
        self.brace = any(k in h for k in KEYS_BRACE)
        top = C.S5_BRACE_SPEED if (self.brace and self.on_ground) else C.S5_MAX_SPEED
        v0 = self.vx

        # momentum: accelerate towards the held direction, skid when the key opposes the motion
        if direction and abs(self.vx) <= top:
            rate = C.S5_SKID if direction * self.vx < 0 else C.S5_ACCEL
            self.vx = clamp(self.vx + direction * rate * dt, -top, top)
            if direction * v0 < -200 and self.on_ground:
                self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 8, 2)
        else:                                   # no key (or faster than the brace speed): friction
            drop = C.S5_FRICTION * dt
            self.vx = max(0.0, abs(self.vx) - drop) * (1 if self.vx > 0 else -1)

        self._jump_logic(dt)
        self.x = clamp(self.x + self.vx * dt, 120, C.S5_LEVEL_LEN - 200)
        raw_ax = (self.vx - v0) / dt
        self.ax += (raw_ax - self.ax) * min(1.0, dt * 14)       # smooth: single-frame spikes would launch the food
        self._footsteps(dt)

    def _jump_logic(self, dt):
        self.jump_buf = max(0.0, self.jump_buf - dt)
        self.air_t = 0.0 if self.on_ground else self.air_t + dt
        holding = any(k in self.held for k in KEYS_JUMP)
        # coyote time: a jump is still allowed a moment after leaving the ground;
        # jump buffer: a jump pressed just before landing fires on landing
        if self.jump_buf > 0 and self.air_t <= C.S5_COYOTE and self.vy <= 0 and not (self.brace and self.on_ground):
            self.vy, self.on_ground, self.jump_buf, self.jump_cut = C.S5_JUMP_V, False, 0.0, False
            self.air_t = C.S5_COYOTE + 1
            self.pose = "jump"
            self.jump_t = 0.0
            if C.ANIM_ON:                       # the arms push the tray up: it lags, then catches up
                self.tray_spring.kick(-C.JUMP_TRAY_KICK)
            self.squash.kick(-7)
            self.audio.sfx("sprite_jumping_sound", 0.7)
            self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 6, 6)
        if not self.on_ground:
            if not holding and self.vy > 0 and not self.jump_cut:       # short hop: released early
                self.vy *= C.S5_JUMP_CUT
                self.jump_cut = True
            self.vy -= C.S5_GRAVITY * dt
            self.y += self.vy * dt
            if self.y <= 0:
                self._land()

    def _land(self):
        self.tray.kick(self.vy, self.brace)
        self.y, self.vy, self.on_ground = 0.0, 0.0, True
        self.pose = "carry"
        self.squash.kick(9)
        if C.ANIM_ON:                           # knees take the landing (crouch frame), the tray keeps falling a bit
            self.land_t = C.JUMP_LAND_S
            self.squash.kick(C.JUMP_LAND_SQUASH)
            self.tray_spring.kick(-C.LAND_TRAY_KICK)
            self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 6, C.JUMP_LAND_DUST)
        self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 6, 10)
        self.audio.sfx("sprite_walking_sound", 0.7, speed=0.8)
        self.rig.shake(0.08)

    def _footsteps(self, dt):
        if not self.on_ground:
            return
        before = int(self.step_phase)
        step_len = C.CARRY_STEP_LEN if C.ANIM_ON else C.S5_STEP_LEN   # revamp: matched to the drawn stride
        self.step_phase += abs(self.vx) * dt / step_len
        self.stride += self.vx * dt / (2 * step_len)
        if int(self.step_phase) != before:
            self.audio.sfx("sprite_walking_sound", 0.5, speed=random.uniform(0.92, 1.1))
            if C.ANIM_ON:
                self._step_on_tray()

    def _step_on_tray(self):
        """Revamp: one footfall carrying a full tray. Dust at the shoe, the tray dips (spring kick) and
        rolls a little towards the foot that landed (left, right, left...), and the Pymunk food gets a tiny
        upward jiggle, so the load visibly reacts in time with his steps."""
        self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 6, C.ANIM_DUST_N)
        self.tray_spring.kick(-C.ANIM_TRAY_STEP_DIP)
        brace = C.ANIM_TRAY_BRACE_DAMP if self.brace else 1.0      # braced hands steady the tray
        self.tilt += self.step_side * C.ANIM_TRAY_STEP_ROLL_DEG * brace   # _update_tilt eases it back
        self.step_side = -self.step_side
        self.tray.jiggle(C.ANIM_TRAY_STEP_KICK * brace)

    def _coast(self, dt):
        """After the run ended (win / slip): Sean slides to a stop, gravity still applies."""
        self.brace = False
        drop = (900.0 if self.state == "slip" else C.S5_FRICTION) * dt
        self.vx = max(0.0, abs(self.vx) - drop) * (1 if self.vx > 0 else -1)
        self.x = clamp(self.x + self.vx * dt, 120, C.S5_LEVEL_LEN - 200)
        self.ax = 0.0
        if not self.on_ground:
            self.vy -= C.S5_GRAVITY * dt
            self.y += self.vy * dt
            if self.y <= 0:
                self.y, self.vy, self.on_ground = 0.0, 0.0, True
                if self.state == "slip":
                    self.rig.shake(0.5)
                    self.particles.burst("dust", self.x, C.S5_FLOOR_Y + 6, 16)
                    self.audio.sfx("tray_clatter", 0.9)
                else:
                    self.pose = "carry"

    # ---------------------------------------------------------------- hazards
    def _update_hazards(self, dt):
        for hz in self.hazards:
            hz.t += dt
            sp = hz.spec
            if sp["speed"] and not hz.awake and hz.x - self.x < sp["wake"]:
                hz.awake = True
                self.audio.sfx(C.S5_HAZARD_CUE.get(hz.kind, "whoosh"), 0.5)   # each moving hazard announces itself
            if hz.awake:
                hz.x -= sp["speed"] * dt
                hz.spin += sp["speed"] * dt * 1.6
            # Sean's hit box is only his shoes: |dx| small AND his feet lower than the hazard's top
            if abs(hz.x - self.x) < sp["w"] / 2 + C.S5_FEET_HALF_W and self.y < sp["h"] and not hz.harmless and self.safe_t <= 0:
                if C.S5_CATCH_ENABLED and not self.catch_used and not self.bot_slips:
                    self._catch_start(hz)
                else:
                    self._slip(hz)
                return
        self.safe_t = max(0.0, self.safe_t - dt)
        self.hazards = [hz for hz in self.hazards if hz.x > self.cam_x - 400]

    # ---------------------------------------------------------------- last-chance catch (Wow 2)
    def _catch_start(self, hz):
        """First slip of the run: time almost stops and a ring shrinks around the tray.
        Click (or SPACE) before it closes = Sean catches his balance; too late = the normal slip."""
        self.state, self.state_t = "catch", 0.0
        self.catch_used, self.catch_hz, self.catch_t, self.catch_tick = True, hz, 0.0, 0.0
        self.time_scale = C.S5_CATCH_SLOWMO
        self.audio.muffled = True
        self.flash.v = 0.6
        self.tweens.to(self.flash, "v", 0.0, 0.1)
        self.rig.shake(0.35)
        self.audio.sfx("sprite_slipping_sound", 0.5, speed=0.7)

    def _update_catch(self, real):
        self.catch_t += real
        u = clamp(self.catch_t / C.S5_CATCH_WINDOW)
        if self.catch_t >= self.catch_tick:              # ticks speed up as the ring closes
            self.audio.sfx("catch_tick", 0.8, speed=1.0 + 0.6 * u)
            self.catch_tick = self.catch_t + 0.16 - 0.10 * u
        if self.demo and u >= C.S5_CATCH_BOT_AT:
            self._catch_save()
        elif u >= 1.0:                                   # too late: the slip happens after all
            self._catch_end()
            self._slip(self.catch_hz)

    def _catch_end(self):
        self.time_scale = 1.0
        self.audio.muffled = False

    def _catch_save(self):
        if self.state != "catch":
            return
        self._catch_end()
        self.state, self.state_t = "play", 0.0
        self.catch_hz.harmless = True                    # this obstacle is behind him now
        self.safe_t = C.S5_CATCH_SAFE_S
        self.vx *= 0.45                                  # the stumble costs speed...
        if self.lost < C.S5_MAX_LOST - 1:                # ...and one item (never the one that would end the run)
            self.tray.toss_one(*C.S5_CATCH_TOSS)
        else:
            self.tray.kick(500, False)
        self.squash.kick(12)
        self.hit_stop(0.08)
        self.rig.shake(0.4)
        self.audio.sfx("sting_success", 0.9)
        ox, oy = self._tray_pos()
        self.particles.burst("star", ox, oy + 60, 30)
        self.floater(script()["s5.saved"], self.x, C.S5_FLOOR_Y + 620, C.GOLD, 64)
        self.postfx.pulse((255, 215, 90), 0.6, 0.6)      # gold flash round the screen edge: saved!
        S.add_hype(C.S5_CATCH_HYPE)

    def _slip(self, hz):
        """Proposal rule: touching an obstacle = slip = Game Over. Slow-mo, food flies (Pymunk), clatter."""
        self.state, self.state_t = "slip", 0.0
        self.slip_at = self.real_t
        self.postfx.pulse((255, 60, 50), 0.7, 0.9)       # red flash round the screen edge
        self.pose = "slip"
        self.on_ground = False
        self.vy = 620.0
        self.vx = max(self.vx, 260.0)
        ox, oy = self._tray_pos()
        self.spill_origin = (ox, oy)                    # the food keeps flying from where the tray was
        self.tray.spill(self.vx, C.S5_FLOOR_Y - oy + 6)
        self.hit_stop(C.S5_SLIP_HITSTOP)
        self.slow_mo(*C.S5_SLIP_SLOWMO)
        self.audio.meme("slip")
        self.rig.shake(C.S5_SLIP_SHAKE)
        self.rig.focus = (self.x, C.S5_FLOOR_Y + 260)
        self.rig.push_in(1.12, 0.5)
        self.tweens.to(self.spin, "v", 24.0, 0.25, "out_cubic")
        self.flash.v = 1.0
        self.tweens.to(self.flash, "v", 0.0, 0.5)
        self.audio.sfx("sprite_slipping_sound", 0.9)
        if hz.kind == "puddle":
            self.audio.sfx("splash", 0.9)
        self.tweens.after(0.35, lambda: self._jingle("fail"))
        self.particles.burst("star", self.x, C.S5_FLOOR_Y + 330, 26)
        self.particles.burst("water" if hz.kind in ("puddle", "ice_pile") else "spark", hz.x, C.S5_FLOOR_Y + 20, 22)
        self.floater(random.choice(script()["s5.slip_words"]), self.x, C.S5_FLOOR_Y + 600, C.RED, 56)
        S.add_hype(-3)

    # ---------------------------------------------------------------- tray bookkeeping
    def _check_tray(self):
        for it in self.tray.pop_lost():
            ox, oy = self._tray_pos()
            wx, wy = rot(it.body.position.x, it.body.position.y, ox, oy, self.tilt)
            self.fallen.append(dict(item=it, x=wx, y=wy, vx=self.vx + it.body.velocity.x, vy=it.body.velocity.y,
                                    ang=math.degrees(it.body.angle), spin=random.uniform(-500, 500), landed=False, t=0.0))
            if not it.counted:                          # a plate: it clatters but is not an ingredient
                self.audio.sfx("tray_clatter", 0.6)
                continue
            self.lost += 1
            self.rig.shake(0.3)
            self.audio.sfx("fail_soft", 0.8)
            self.floater(script()["s5.lost"].format(item=it.label), wx, wy + 120, C.RED, 40)
            S.add_hype(-2)
        if self.lost >= C.S5_MAX_LOST and self.state == "play":
            self.state, self.state_t = "lost", 0.0
            self._jingle("fail")
            self.rig.shake(0.6)

    def _update_fallen(self, dt):
        floor = C.S5_FLOOR_Y + 30
        for f in self.fallen:
            f["t"] += dt
            if f["landed"]:
                continue
            f["vy"] -= C.S5_GRAVITY * 0.7 * dt
            f["x"] += f["vx"] * dt
            f["y"] += f["vy"] * dt
            f["ang"] += f["spin"] * dt
            if f["y"] <= floor:
                f["y"], f["landed"] = floor, True
                f["ang"] = round(f["ang"] / 90) * 90            # it comes to rest flat or on its side
                wet = f["item"].id in C.S5_WET_ITEMS
                self.particles.burst("drop" if wet else "grease", f["x"], floor, 16)
                self.audio.sfx("thunk_patty", 0.8)

    def _check_goal(self):
        if self.x < C.S5_GOAL_X:
            return
        self.state, self.state_t = "win", 0.0
        self.win = True
        self.stars = C.S5_STARS_BY_LOST.get(self.lost, 1)
        self.banner = dict(text=script()["s5.win_banner"], t=0.0)
        n = len(self.tray.counted)                      # end check: how many ingredients made it
        self.floater(script()["s5.delivered"].format(left=self.tray.left, total=n), self.x - C.S5_DELIVERED_DX, C.S5_FLOOR_Y + C.S5_DELIVERED_DY,
                     C.GOLD if self.tray.left == n else (255, 160, 90), 48)
        self.jayvee_pose = "excited"
        self.jayvee_hop.kick(10)
        self._jingle("win")
        self.particles.burst("confetti", self.x + 150, C.S5_FLOOR_Y + 420, 80)
        self.slow_mo(0.5, 0.6)
        self.tweens.after(0.9, lambda: self.dialogue.play_key("s5.win", {"Jayvee": (C.W - 420, 760)}, on_done=self._leave))

    def _leave(self):
        self.flow.complete(5, stars=self.stars, hype=C.S5_HYPE_PER_STAR * self.stars)

    # ---------------------------------------------------------------- tray pose + camera
    def _walking(self):
        return self.pose == "carry" and self.on_ground and abs(self.vx) > C.S5_WALK_MIN_SPEED

    def _tray_pos(self):
        """Where the tray is drawn (its top-edge centre). With ANIM_ON it is the spring's position, which
        trails the hands a little; otherwise exactly the hands (the old behaviour)."""
        if not C.ANIM_ON:
            return self._hands_pos()
        return self.tray_spring.pos

    def _update_tray_spring(self, dt):
        """Damped spring (core/tray_spring.py): speeding up, jumping or a step dip leave the tray a few px
        behind, then it catches up and overshoots slightly. The lag is clamped to the palms."""
        ax = self.ax if self.state == "play" else 0.0      # the hands' acceleration drives the lag
        self.tray_spring.update(*self._hands_pos(), dt, ax=ax)

    def _hands_pos(self):
        """World position of the tray picture's TOP EDGE centre when it rests on Sean's palms."""
        if C.ANIM_ON:
            return self._palms_on_frame()
        return self._hands_pos_old()

    def _hands_pos_old(self):
        """Kill-switch path (ANIM_ON = False), worked out like S4's SpecialRequestScene._hands: the tray's
        underside rests on the sean_carry palms, whatever frame is shown."""
        bob = -self.cycle.drop(self.stride) * C.S5_SEAN_SCALE if self._walking() else 0.0   # the hands follow the body
        dx, dy = C.S4_CARRY_HANDS
        top = (dy - C.S5_FEET_PAD) * C.S5_SEAN_SCALE + self.tray.h - C.S4_TRAY_SINK * self.tray.g   # Sean's shoes are drawn S5_FEET_PAD lower
        return (self.x + dx * C.S5_SEAN_SCALE, C.S5_FLOOR_Y + self.y + top + bob)

    # ---------------------------------------------------------------- revamp: carry animation (ANIM_ON)
    def _update_carry_anim(self, dt):
        """Timers for the jump phases, the start/stop weight shifts and the frame cross-fade."""
        if not self.on_ground:
            self.jump_t += dt
        self.land_t = max(0.0, self.land_t - dt)
        self.fade = min(1.0, self.fade + dt / C.CARRY_XFADE_S)
        walking = self._walking()
        if self.state == "play" and walking != self.was_walking and self.on_ground:
            if walking:                                       # anticipation: dip before the first step
                self.squash.kick(-C.CARRY_START_SQUASH)
            else:                                             # settle: the load keeps going down a moment
                self.squash.kick(C.CARRY_STOP_SETTLE)
                self.tray_spring.kick(-C.CARRY_STOP_TRAY_KICK)
                self.tray.jiggle(C.ANIM_TRAY_STEP_KICK)
        self.was_walking = walking
        tx, ty = self._palm_delta(self._key_id(self._frame_key()))
        k = min(1.0, dt * C.CARRY_PALM_SMOOTH)            # frame swaps move the palms a few px: ease, don't snap
        self.palm_d[0] += (tx - self.palm_d[0]) * k
        self.palm_d[1] += (ty - self.palm_d[1]) * k

    def _palm_delta(self, aid):
        """(dx, dy) sprite px: where this frame's palms are compared with sean_carry's (after body alignment)."""
        ref = C.CARRY_ANCHORS[C.CARRY_BODY_REF]
        a = C.CARRY_ANCHORS.get(aid, ref)
        return a[0] + self._body_shift(aid) - ref[0], a[1] - ref[1]

    def _frame_key(self):
        """What Sean shows this frame: ("walk", frame index) or ("pose", sprite id).
        Jump phases: push-off crouch -> sean_jump_carry in the air -> landing crouch -> run / carry.
        Holding Down while standing still = the brace crouch. Missing art falls back to today's pose."""
        has = get_assets().has
        crouch = has("sean_carry_crouch")
        if self.pose == "jump":
            if crouch and self.jump_t < C.CARRY_TAKEOFF_S:
                return ("pose", "sean_carry_crouch")
            return ("pose", "sean_jump_carry" if has("sean_jump_carry") else "sean_jump")
        if self.pose == "carry" and crouch and self.on_ground:
            if self.land_t > 0 or (self.brace and self.state == "play" and abs(self.vx) < C.S5_WALK_MIN_SPEED):
                return ("pose", "sean_carry_crouch")
        if self._walking():
            return ("walk", self.cycle.index(self.stride))
        return ("pose", f"sean_{self.pose}")

    def _key_id(self, key):
        """Sprite id of a frame key (None for baked walk frames, which have no id)."""
        if key[0] == "walk":
            return self.cycle.ids[key[1]] if self.cycle.ids else None
        return key[1]

    def _body_shift(self, aid):
        """Sprite px to move this frame so Sean's head and chest stay where they are in sean_carry
        (the run frames were drawn with the body up to 85 px apart on the canvas)."""
        ref = C.CARRY_ANCHORS.get(C.CARRY_BODY_REF)
        a = C.CARRY_ANCHORS.get(aid)
        return (ref[2] - a[2]) if (ref and a) else 0.0

    def _sean_xform(self, key):
        """How one frame is placed: (texture, feet point fx/fy, centre offset in sprite px, squash, breathe, lean).
        Used both to draw Sean and to find his palms, so the tray always sits where the hands ARE."""
        sc = C.S5_SEAN_SCALE
        fx, fy = self.x, C.S5_FLOOR_Y + self.y
        if key[0] == "walk":
            t = self.cycle.textures[key[1]]
            px, py = self.cycle.feet()
            dx, dy = t.width / 2 - px, py - t.height / 2
            if not self.cycle.baked:                      # drawn frames sink a little on contact frames
                fy -= self.cycle.drops[key[1]] * sc
        else:
            t = tex(key[1])
            dx, dy = feet_to_centre(key[1])
            if key[1] == "sean_jump":                     # old jump art: arms out to the side, drawn higher
                fy += C.S5_JUMP_SPRITE_LIFT
        dx += self._body_shift(self._key_id(key))
        speed = clamp(abs(self.vx) / C.S5_MAX_SPEED)
        sq = self.squash.value * 0.05 + (0.06 if self.brace and self.on_ground else 0.0)
        breathe = 1 + math.sin(self.time * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        lean = -clamp(self.ax / C.S5_SKID, -1, 1) * C.S5_LEAN_DEG
        lean += math.sin(self.step_phase * math.pi) * 1.5 * speed
        if not self.on_ground and self.pose == "jump":     # a little rotation with the vertical speed
            lean += clamp(self.vy / C.S5_JUMP_V, -1, 1) * C.JUMP_AIR_TILT
        if self.pose == "slip":
            lean = self.spin.v
        if self.state == "catch":
            lean = 16 + math.sin(self.real_t * 22) * 7
        return t, fx, fy, dx, dy, sq, breathe, lean

    def _palms_on_frame(self):
        """Tray top-edge target: the palms of the frame on screen (CARRY_ANCHORS, measured from the art by
        tools/measure_hands.py), placed with the same scale / squash / breathing / lean as the sprite."""
        key = self._frame_key()
        _, fx, fy, _, _, sq, breathe, lean = self._sean_xform(key)
        hx, hy = C.S4_CARRY_HANDS                          # tuned palm point on sean_carry
        hx += self.palm_d[0]                               # + this frame's palms relative to sean_carry's
        hy += self.palm_d[1]
        sc = C.S5_SEAN_SCALE
        if self.state != "play":                           # windmilling / slipping: keep the old upright maths
            lean = 0.0
        px, py = rot(hx * sc * (1 + sq), (hy - C.S5_FEET_PAD) * sc * (1 - sq) * breathe, fx, fy, lean)
        return px, py + self.tray.h - C.S4_TRAY_SINK * self.tray.g

    def _draw_sean_anim(self):
        """Revamp draw: the frame from _frame_key(), body-aligned; a short cross-fade when the kind of
        frame changes (run <-> stand <-> crouch <-> jump), the old one solid underneath."""
        key = self._frame_key()
        family = "walk" if key[0] == "walk" else key[1]
        if self.shown is not None and family != ("walk" if self.shown[0] == "walk" else self.shown[1]):
            self.fade_from, self.fade = self.shown, 0.0
        self.shown = key
        shadow = clamp(1 - self.y / 500, 0.4, 1)
        arcade.draw_ellipse_filled(self.x, C.S5_FLOOR_Y - 2, 210 * shadow, 30 * shadow, (0, 0, 0, int(90 * shadow)))
        if self.fade < 1.0 and self.fade_from:
            self._draw_sean_layer(self.fade_from, 1.0 - self.fade)
            self._draw_sean_layer(key, min(1.0, 2.0 * self.fade))
        else:
            self._draw_sean_layer(key, 1.0)

    def _draw_sean_layer(self, key, alpha):
        t, fx, fy, dx, dy, sq, breathe, lean = self._sean_xform(key)
        sc = C.S5_SEAN_SCALE
        w, h = t.width * sc * (1 + sq), t.height * sc * (1 - sq) * breathe
        cx, cy = rot(dx * sc, (dy - C.S5_FEET_PAD) * sc * (1 - sq) * breathe, fx, fy, lean)
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), angle=-lean, alpha=int(255 * clamp(alpha)))

    def _update_tilt(self, dt):
        """Visual only: the tray tips back when Sean speeds up and forward when he brakes."""
        if self.tray.spilled:
            return
        target = clamp(self.ax * C.S5_TRAY_TILT, -C.S5_TRAY_TILT_MAX, C.S5_TRAY_TILT_MAX)
        target += math.sin(self.time * 9) * 1.2 * clamp(abs(self.vx) / C.S5_MAX_SPEED)
        self.tilt += (target * (0.4 if self.brace else 1.0) - self.tilt) * min(1.0, dt * 8)

    def _update_camera(self, dt):
        target = clamp(self.x - C.S5_CAM_LEAD, 0, C.S5_LEVEL_LEN - C.W)
        self.cam_x += (target - self.cam_x) * min(1.0, dt * C.S5_CAM_SMOOTH)
        self.rig.base = (C.CX + self.cam_x, C.CY)       # the rig adds drift + shake on top of this
        for e in self.particles.emitters:               # ambient dust follows the camera
            e.x = self.cam_x + C.CX

    # ---------------------------------------------------------------- demo bot
    def _bot_keys(self):
        """Run right, jump when the next hazard is S5_BOT_JUMP_TIME away, brace for the landing."""
        if self.state != "play":
            return set()
        keys = {K.RIGHT}
        if not self.on_ground:
            keys.add(K.SPACE if self.vy > 0 else K.DOWN)
            return keys
        for hz in self.hazards:
            if self.bot_slips and hz.index == C.S5_BOT_SLIP_AT:
                continue
            gap = hz.x - hz.spec["w"] / 2 - C.S5_FEET_HALF_W - self.x
            closing = self.vx + hz.speed
            if -40 < gap < closing * C.S5_BOT_JUMP_TIME:
                keys.add(K.SPACE)
                self.jump_buf = C.S5_JUMP_BUFFER
        return keys

    def floater(self, text, x, y, color, size=36):
        self.floaters.append(dict(text=text, x=x, y=y, t=0.0, color=color, size=size, k=len(self.floaters) % 6))

    # ================================================================ drawing (world space: scrolls with the camera)
    def draw_world(self):
        self._draw_background()
        self._draw_floor()
        self._draw_goal()
        for hz in self.hazards:
            self._draw_hazard(hz)
        self._draw_fallen()
        self._draw_sean()
        self._draw_tray()
        self._draw_catch_ring()
        self._draw_lamps()
        self._draw_speed_lines()
        self._draw_floaters()

    def _draw_background(self):
        first = int(self.cam_x // C.W) - 1
        for i in range(first, first + 4):               # only the tiles near the camera
            t = self.bg if i % 2 == 0 else self.bg_flip
            arcade.draw_texture_rect(t, arcade.LBWH(i * C.W, C.S5_BG_Y, C.W + 2, C.H + 80))
        # the secret inspector is in every scene: Joshua watches from a table in the back
        jt = tex("joshua_idle")
        sc = C.S5_JOSHUA_SCALE
        jy = C.S5_JOSHUA_Y + C.S5_BG_Y + 40              # his table is part of the background, so he moves with it
        arcade.draw_texture_rect(jt, arcade.XYWH(C.S5_JOSHUA_X, jy + jt.height * sc / 2 + math.sin(self.time * 1.7) * 3,
                                                 jt.width * sc, jt.height * sc), alpha=235)

    def _draw_floor(self):
        """The walkway Sean runs on, drawn in code below the (raised) background picture.
        It continues the picture's own floor: same colour, and tile lines in perspective whose vanishing
        point is the screen centre, so they fan out towards the viewer and slide past as the camera moves."""
        top, blend = C.S5_BG_Y, C.S5_FLOOR_BLEND
        x0, x1 = self.cam_x - 400, self.cam_x + C.W + 400
        r, g, b = C.S5_FLOOR_COLOR
        bands = C.S5_FLOOR_BANDS                        # a soft gradient: slightly darker towards the viewer
        for i in range(bands):
            y0, y1 = top * i / bands, top * (i + 1) / bands + 1
            k = 1.0 - C.S5_FLOOR_SHADE * (1 - (i + 0.5) / bands)
            arcade.draw_lrbt_rectangle_filled(x0, x1, y0, y1, (int(r * k), int(g * k), int(b * k)))
        for i in range(bands):                          # fade the floor colour over the picture's bottom edge (no seam)
            a = int(255 * (1 - (i + 1) / bands))
            arcade.draw_lrbt_rectangle_filled(x0, x1, top + blend * i / bands, top + blend * (i + 1) / bands + 1, (r, g, b, a))
        line = C.S5_FLOOR_LINE
        vx = self.cam_x + C.CX                          # vanishing point = middle of the screen
        n = C.S5_FLOOR_ROWS
        for j in range(1, n + 1):                       # rows: closer together near the back
            y = top - top * (j / n) ** C.S5_FLOOR_ROW_POW
            arcade.draw_line(x0, y, x1, y, line, 2)
        step, spread = C.S5_FLOOR_TILE, C.S5_FLOOR_SPREAD
        for m in range(int(x0 // step), int(x1 // step) + 2):   # columns fixed in the world, fanning out towards the viewer
            xt = m * step
            arcade.draw_line(xt, top + blend * 0.4, vx + (xt - vx) * spread, 0, line, 2)
        arcade.draw_lrbt_rectangle_filled(x0, x1, top - 3, top + 1, (*line[:3], 90))

    def _draw_goal(self):
        gx = C.S5_GOAL_X
        for i in range(8):                              # chequered finish strip on the floor
            col = (250, 250, 250, 210) if i % 2 == 0 else (30, 26, 30, 210)
            arcade.draw_lbwh_rectangle_filled(gx - 16, C.S5_FLOOR_Y - 60 + i * 22, 32, 22, col)
        # a simple table (code-drawn placeholder shape) with Jayvee waiting behind it
        jid = f"jayvee_{self.jayvee_pose}"
        if self.jayvee_talk:                             # revamp: mouth pair / blink / fade picked by the Animator
            jid = self.jayvee_talk.anim.layers(self.jayvee_pose)[-1][0]
        jt = tex(jid)
        sc = C.S5_JAYVEE_SCALE
        dx, dy = feet_to_centre(jid)
        hop = abs(self.jayvee_hop.value) * 6 + (abs(math.sin(self.time * 7)) * 26 if self.win else math.sin(self.time * 2) * 3)
        arcade.draw_ellipse_filled(C.S5_JAYVEE_X, C.S5_FLOOR_Y, 190, 30, (0, 0, 0, 70))
        arcade.draw_texture_rect(jt, arcade.XYWH(C.S5_JAYVEE_X + dx * sc, C.S5_FLOOR_Y - C.S5_FEET_PAD * sc + dy * sc + hop,
                                                 jt.width * sc, jt.height * sc))
        tx = gx + C.S5_TABLE_DX
        arcade.draw_lbwh_rectangle_filled(tx - 14, C.S5_FLOOR_Y - 10, 28, 190, (60, 44, 40))
        outlined_rounded_rect(tx, C.S5_FLOOR_Y + 190, 250, 26, 10, (236, 178, 96), C.BLACK, 5)
        bob = math.sin(self.time * 4) * 8
        outlined_rounded_rect(tx, C.S5_FLOOR_Y + 620 + bob, 300, 70, 26, (255, 214, 60), C.BLACK, 6)
        self.text.draw("goal", "JAYVEE'S TABLE", tx, C.S5_FLOOR_Y + 606 + bob, 26, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        arcade.draw_triangle_filled(tx - 22, C.S5_FLOOR_Y + 580 + bob, tx + 22, C.S5_FLOOR_Y + 580 + bob, tx, C.S5_FLOOR_Y + 548 + bob, C.BLACK)

    def _draw_hazard(self, hz):
        if not (self.cam_x - 300 < hz.x < self.cam_x + C.W + 300):
            return
        sp = hz.spec
        t = mirrored(sp["tex"]) if sp["mirror"] else tex(sp["tex"])
        w, h = t.width * sp["scale"], t.height * sp["scale"]
        floor = C.S5_FLOOR_Y
        if hz.kind == "puddle":
            shimmer = 1 + math.sin(hz.t * 3) * 0.03
            arcade.draw_texture_rect(t, arcade.XYWH(hz.x, floor, w * shimmer, h))
            gl = (math.sin(hz.t * 2.2) * 0.5 + 0.5)
            arcade.draw_ellipse_filled(hz.x - 30 + gl * 60, floor + 6, 46, 7, (255, 255, 255, int(70 + 80 * gl)))
            return
        arcade.draw_ellipse_filled(hz.x, floor - 2, sp["w"] * 1.25, 22, (0, 0, 0, 80))
        if sp["roll"]:                                  # the can tumbles end over end towards Sean
            arcade.draw_texture_rect(t, arcade.XYWH(hz.x, floor + h * 0.36 + abs(math.sin(math.radians(hz.spin))) * 10, w, h),
                                     angle=-hz.spin if hz.awake else 90)
            return
        bob = abs(math.sin(hz.t * 12)) * 5 if hz.awake else 0
        wob = math.sin(hz.t * 2.5) * (1.5 if hz.kind == "wet_sign" else 0)
        arcade.draw_texture_rect(t, arcade.XYWH(hz.x, floor + h / 2 - 6 + bob, w, h), angle=wob)

    def _draw_sean(self):
        """Sean = one texture: a walk-cycle frame while walking, otherwise the pose (carry / jump / slip).
        Never mirrored (asymmetric polo): walking left simply plays the cycle backwards."""
        if C.ANIM_ON:
            self._draw_sean_anim()
            return
        sc = C.S5_SEAN_SCALE
        if self._walking():
            t = self.cycle.frame(self.stride)
            px, py = self.cycle.feet()                       # shoe point inside the frame
            dx, dy = t.width / 2 - px, py - t.height / 2
        else:
            sid = f"sean_{self.pose}"
            t = tex(sid)
            dx, dy = feet_to_centre(sid)
        speed = clamp(abs(self.vx) / C.S5_MAX_SPEED)
        sq = self.squash.value * 0.05 + (0.06 if self.brace and self.on_ground else 0.0)
        breathe = 1 + math.sin(self.time * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        w, h = t.width * sc * (1 + sq), t.height * sc * (1 - sq) * breathe
        lean = -clamp(self.ax / C.S5_SKID, -1, 1) * C.S5_LEAN_DEG       # degrees, counter-clockwise positive
        lean += math.sin(self.step_phase * math.pi) * 1.5 * speed       # small waddle
        if self.pose == "slip":
            lean = self.spin.v
        if self.state == "catch":                        # arms-windmilling wobble while time is slow
            lean = 16 + math.sin(self.real_t * 22) * 7
        fx, fy = self.x, C.S5_FLOOR_Y + self.y + (C.S5_JUMP_SPRITE_LIFT if self.pose == "jump" else 0)
        if self._walking():
            fy -= self.cycle.body_offset(self.stride) * sc
        shadow = clamp(1 - self.y / 500, 0.4, 1)
        arcade.draw_ellipse_filled(fx, C.S5_FLOOR_Y - 2, 210 * shadow, 30 * shadow, (0, 0, 0, int(90 * shadow)))
        cx, cy = rot(dx * sc, (dy - C.S5_FEET_PAD) * sc * (1 - sq) * breathe, fx, fy, lean)
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), angle=-lean)

    def _draw_tray(self):
        """The orange tray from S4 + every piece still on it (back row first, like S4's _draw_tray)."""
        tt, tw, th = tex(C.S5_TRAY_TEX), self.tray.w, self.tray.h
        if self.tray.spilled:                           # the food flies from where the tray was; the tray itself tumbles away
            ox, oy = self.spill_origin
            u = self.real_t - self.slip_at
            arcade.draw_texture_rect(tt, arcade.XYWH(ox + 260 * u, max(C.S5_FLOOR_Y + 20, oy + 520 * u - 900 * u * u),
                                                     tw, th), angle=min(u, 1.2) * 300)
            for it in self.tray.draw_order():
                if it.on_tray:
                    it.draw(ox, oy, 0.0)
            return
        ox, oy = self._tray_pos()
        if self.brace and self.state == "play":         # bracing glow
            arcade.draw_ellipse_filled(ox, oy + 30, tw * 1.15, 190, (120, 220, 255, 46))
        cx, cy = rot(0, -th / 2, ox, oy, self.tilt)     # the origin is the picture's top edge
        arcade.draw_texture_rect(tt, arcade.XYWH(cx, cy, tw, th), angle=-self.tilt)
        for it in self.tray.draw_order():
            if it.on_tray:
                it.draw(ox, oy, self.tilt)

    def _draw_fallen(self):
        for f in self.fallen:
            it = f["item"]
            a = 255 if not f["landed"] else int(255 * clamp(1 - (f["t"] - 2.0)))
            if a <= 0:
                continue
            it.draw_at(f["x"], f["y"], f["ang"], a)

    def _draw_lamps(self):
        """Foreground hanging lamps scroll faster than the world (parallax = depth)."""
        shift = self.cam_x * (C.S5_LAMP_PARALLAX - 1)
        n0 = int((self.cam_x + shift) // C.S5_LAMP_EVERY) - 1
        for i in range(n0, n0 + 4):
            x = i * C.S5_LAMP_EVERY + 500 - shift
            sway = math.sin(self.time * 1.4 + i) * 10
            arcade.draw_line(x, C.H + 60, x + sway, C.H - 130, (20, 16, 24), 6)
            outlined_rounded_rect(x + sway, C.H - 160, 300, 60, 14, (214, 58, 44), C.BLACK, 6)
            arcade.draw_ellipse_filled(x + sway, C.H - 200, 330, 40, (255, 240, 200, 60))

    def _draw_speed_lines(self):
        k = clamp((abs(self.vx) - 420) / 200)
        if k <= 0 or self.state != "play":
            return
        rnd = random.Random(int(self.time * 20))
        for _ in range(7):
            y = rnd.uniform(160, 900)
            x = self.cam_x + rnd.uniform(0, C.W)
            arcade.draw_line(x, y, x - rnd.uniform(90, 240), y, (255, 255, 255, int(70 * k)), 3)

    def _draw_catch_ring(self):
        """Shrinking gold ring around the tray + a fixed target ring: click before they meet."""
        if self.state != "catch":
            return
        u = clamp(self.catch_t / C.S5_CATCH_WINDOW)
        r0, r1 = C.S5_CATCH_RING
        ox, oy = self._tray_pos()
        oy += 50
        arcade.draw_circle_outline(ox, oy, r1, (255, 255, 255, 230), 6, num_segments=48)
        arcade.draw_circle_outline(ox, oy, r0 + (r1 - r0) * u, (*C.GOLD[:3], 255), 12, num_segments=64)
        ty = oy + r0 * 0.75 + math.sin(self.real_t * 30) * 6
        for key, dx, col in (("catch_s", 4, C.BLACK), ("catch", 0, C.WHITE)):       # drop shadow, then the text
            self.text.draw(key, script()["s5.catch_prompt"], ox + dx, ty - dx, 52, col,
                           anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_floaters(self):
        for f in self.floaters:
            u = f["t"] / C.S5_FLOATER_SECONDS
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
            arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, (255, 255, 255, int(150 * self.flash.v)))
        if self.state in ("play", "catch", "win", "slip", "lost"):
            self._draw_progress()
            self._draw_hints()
            self._draw_banner()
        if self.state == "card":
            self._draw_card()

    def _draw_progress(self):
        """Distance bar: Sean's head marker travels to the flag; below it one icon per ingredient on the tray."""
        x0, x1, y = 640, 1280, C.H - 64
        frac = clamp((self.x - C.S5_START_X) / (C.S5_GOAL_X - C.S5_START_X))
        outlined_rounded_rect((x0 + x1) / 2, y, x1 - x0, 20, 10, (70, 50, 46), C.BLACK, 5)
        if frac > 0.02:
            outlined_rounded_rect(x0 + (x1 - x0) * frac / 2, y, (x1 - x0) * frac, 14, 7, (255, 200, 40), (255, 200, 40), 0)
        mx = x0 + (x1 - x0) * frac
        arcade.draw_circle_filled(mx, y, 20, C.BLACK)
        arcade.draw_circle_filled(mx, y, 15, (60, 110, 220))
        arcade.draw_lbwh_rectangle_filled(x1 + 14, y - 22, 5, 52, C.BLACK)
        arcade.draw_triangle_filled(x1 + 19, y + 30, x1 + 19, y + 4, x1 + 56, y + 17, C.RED)
        items = self.tray.counted                       # one icon per ingredient (plates are not counted)
        bw, gap = C.S5_HUD_ICON
        for i, it in enumerate(items):
            ix = (x0 + x1) / 2 + (i - (len(items) - 1) / 2) * gap
            ok = it.on_tray and self.state != "slip"
            outlined_rounded_rect(ix, y - 62, bw, 56, 12, (255, 250, 232) if ok else (120, 90, 90), C.BLACK, 4)
            t = tex(it.icon)
            s = (bw - 14) / max(t.width, t.height)
            arcade.draw_texture_rect(t, arcade.XYWH(ix, y - 62, t.width * s, t.height * s), alpha=255 if ok else 90)
            if not ok:
                q = bw / 2 - 8
                arcade.draw_line(ix - q, y - 62 - q, ix + q, y - 62 + q, C.RED, 6)
                arcade.draw_line(ix - q, y - 62 + q, ix + q, y - 62 - q, C.RED, 6)

    def _draw_hints(self):
        if C.DIALOGUE_BAR or self.state != "play" or self.hint_t > 7.0:   # team look: the bottom hint pill (Scene.controls)
            return
        a = clamp(7.0 - self.hint_t)
        for i, line in enumerate(script()["s5.hints"]):
            y = 330 - i * 70 + math.sin(self.time * 4 + i) * 4
            outlined_rounded_rect(C.CX + 520, y, 520, 54, 24, (255, 250, 232, int(235 * a)), (20, 16, 24, int(255 * a)), 5)
            self.text.draw(f"hint{i}", line, C.CX + 520, y - 12, 24, (20, 16, 24, int(255 * a)), anchor_x="center", font_name=C.FONT_BOLD)

    def _draw_banner(self):
        b = self.banner
        dur = 1.9
        if b["t"] < dur:
            u = b["t"] / dur
            slide = (1 - out_cubic(min(1.0, u * 3))) * -1300 + smoothstep((u - 0.75) / 0.25) * 1300
            outlined_rounded_rect(C.CX + slide, 640, 900, 130, 30, (255, 214, 60), C.BLACK, 7)
            self.text.draw("banner", b["text"], C.CX + slide, 614, 64, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        if self.win and b["t"] > 0.5:                    # stars earned in this run
            for i in range(3):
                pop = out_cubic(clamp((b["t"] - 0.5 - i * 0.18) * 4))
                if pop > 0:
                    draw_star(C.CX + (i - 1) * 120, 470, 44 * pop, C.GOLD if i < self.stars else (90, 80, 90))

    def _draw_card(self):
        sc = script()["s5.card"]
        k = max(0.01, self.card_pop.v)
        cx, cy, w, h = C.CX, C.CY + 70, 1160 * k, 650 * k
        outlined_rounded_rect(cx, cy, w, h, 34, (255, 250, 232), C.BLACK, 8)
        if k < 0.95:
            return
        arcade.draw_lbwh_rectangle_filled(cx - w / 2 + 8, cy + h / 2 - 96, w - 16, 90, C.RED)
        self.text.draw("c_title", sc["title"], cx, cy + h / 2 - 76, 48, (255, 255, 255), anchor_x="center", font_name=C.FONT_BOLD)
        self.text.draw("c_intro", sc["intro"], cx, cy + h / 2 - 150, 32, C.BLACK, anchor_x="center", font_name=C.FONT_BOLD)
        for i, (line, icon) in enumerate(zip(sc["controls"], ("toy_car", "wet_sign", "fries_box"))):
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
    def on_press(self, x, y):
        if self.state == "catch":
            self._catch_save()
        else:
            self._go()

    def on_key_scene(self, sym):
        if self.state == "card" and sym in (K.SPACE, K.ENTER, K.RETURN):
            self._go()
            return
        self.keys.add(sym)
        if self.state == "catch" and sym in KEYS_JUMP:   # a fresh press, a held key does not count
            self._catch_save()
            return
        if sym in KEYS_JUMP and self.state == "play":
            self.jump_buf = C.S5_JUMP_BUFFER            # remembered for a moment (jump buffer)

    def on_key_release(self, symbol, modifiers):
        self.keys.discard(symbol)
