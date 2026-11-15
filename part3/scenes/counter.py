"""Shared set for S1 Seat Hunt and S2 Recruitment: the McDonald's front counter (bg_counter_back).

CounterScene is the base class of both story scenes. It owns everything that keeps the counter ALIVE
(Quality Bar 1, "no still scenes"), so S1/S2 only have to write their story beats:
  - background art drawn slightly larger than the screen (camera drift never shows an edge)
  - a crowd of soft silhouettes walking past in the background (parallax depth)
  - the menu board flickers now and then, kiosk / TV screens glow and pulse
  - steam from the kitchen window, dust motes floating in the light
  - the cast (Actor from S3: breathing, talking, walking bob), Joshua the secret inspector sipping coffee
  - floating comic words ("GRRRUMBLE!", "BONK!") that pop up and drift away
  - ambience (crowd + machine hum, docs/08 levels) and one song per story phase (audio.play_track)
"""
import math
import random
import arcade
from .. import config as C
from ..core.scene import Scene
from ..core.tween import Spring, clamp
from ..core.assets import get_assets
from .kitchen_stations import tex
from .kitchen import Actor, script
from ..core.animator import Animator


class CastActor(Actor):
    """The S3 Actor plus two things the counter scenes need:
      - a missing pose (e.g. joshua_talk) falls back to the idle pose instead of the MISSING box
      - `mirror` draws a left-right flipped copy (Jayvee walking left). NEVER used for Sean:
        his polo is asymmetric (blue left / white / red right).
    The drawing maths is the same as Actor.draw (breathing, talk pulse, walking bob, lean)."""
    mirror = False
    width_k = 1.0       # < 1 squeezes the drawing sideways (a customer turning round, Sean's spin in S2)
    tilt = 0.0          # extra lean in degrees (Sean's dizzy wobble in S2)
    soft_bob = 0.0      # > 0: px (at ANIM_STRIDE_REF_SCALE) of smooth up-down bob per step INSTEAD of the hard contact dip
    soft_bob_phase = 0.25   # where in a step the body is lowest (0 = a foot lands): middle of the contact frame

    def _texture(self, pose):
        asset_id = f"{self.name}_{pose}" if get_assets().has(f"{self.name}_{pose}") else f"{self.name}_idle"
        if not self.mirror or self.name == "sean":
            return tex(asset_id)
        if asset_id not in _MIRRORED:
            _MIRRORED[asset_id] = tex(asset_id).flip_left_right()
        return _MIRRORED[asset_id]

    def _pose_scale(self, asset_id):
        return C.S12_POSE_SCALE.get(asset_id, 1.0)

    def _body_params(self):
        breathe, sq, bob, ang = super()._body_params()
        a = self.anim
        if self.soft_bob and a and a.frames_used:
            if a.contact:
                bob += C.ANIM_CONTACT_DROP               # drop the hard dip on contact frames ...
            step = (a.stride * 2.0) % 1.0               # ... for a smooth bob that follows the step
            amp = self.soft_bob * self.scale / C.ANIM_STRIDE_REF_SCALE
            bob -= amp * 0.5 * math.cos((step - self.soft_bob_phase) * math.tau)     # +-amp/2 around the standing height
        return breathe, sq, bob, ang

    def _layer_tex(self, asset_id, mirror):
        # the actor-wide `mirror` flag flips the standing poses; walk frames are flipped by the Animator,
        # which knows the walking direction (the base class never flips Sean either way)
        return super()._layer_tex(asset_id, mirror or (self.mirror and not self.anim.frames_used))

    def _is_flipped(self, asset_id, mirror):
        return super()._is_flipped(asset_id, mirror or (self.mirror and not self.anim.frames_used))

    def draw(self):
        if not self.visible:
            return
        if self.anim:                                    # revamp: Actor._draw_anim (+ the two hooks above)
            if self.width_k != 1.0 or self.tilt:
                self._draw_anim_w()                      # spin / turn / wobble
            else:
                self._draw_anim()
            return
        pose = self.pose
        if self.talking and pose == "idle" and math.sin(self.t * 8.5) > 0.1:
            pose = "talk"
        breathe = 1 + math.sin(self.t * C.RIG_BREATHE_SPEED) * C.RIG_BREATHE_AMOUNT
        pulse = self.talk_amt * math.sin(self.t * 8.5) * 0.035
        sq = self.squash.value * 0.06 + pulse
        t = self._texture(pose)
        k = self.scale * C.S12_POSE_SCALE.get(f"{self.name}_{pose}", 1.0)   # some poses are drawn bigger by ChatGPT
        w, h = t.width * k * (1 - sq) / breathe, t.height * k * (1 + sq) * breathe
        bob = abs(math.sin(self.phase)) * 22 * self.walk + self.talk_amt * math.sin(self.t * 8.5 * 0.5) * 5
        ang = math.sin(self.t * 1.3) * 0.7 + self.lean * self.walk + self.talk_amt * math.sin(self.t * 3.1) * 2.0
        cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
        arcade.draw_texture_rect(t, arcade.XYWH(self.x, cy, w, h), alpha=self.alpha, angle=ang)

    def _draw_anim_w(self):
        """Actor._draw_anim with two extras: width_k (the picture narrows to a sliver and opens again, so a
        turn reads as a spin) and tilt (extra lean). Same placement maths as Actor._draw_anim otherwise."""
        tw = max(0.1, self.width_k)
        layers = self.anim.layers(self.pose)
        breathe, sq, bob, ang = self._body_params()
        ang += self.tilt
        for aid, mirror, k in layers:
            t = self._layer_tex(aid, mirror)
            s = self.scale * self._pose_scale(aid)
            fs = s * C.ANIM_FRAME_SCALE.get(aid, 1.0)
            w, h = t.width * fs * (1 - sq) / breathe * tw, t.height * fs * (1 + sq) * breathe
            cy = self.feet_y - C.S3_ACTOR_FEET_PAD * self.scale + h / 2 + bob
            flipped = self._is_flipped(aid, mirror)
            cx = self.x + C.ANIM_FRAME_DX.get(aid, 0) * s * (-1 if flipped else 1) * tw
            alpha = int(clamp(self.alpha * k, 0, 255))
            if alpha > 0:
                arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, w, h), alpha=alpha, angle=ang)


_MIRRORED: dict = {}


def counter_bg():
    """The kiosk-free background once it exists, else the original."""
    return C.S12_BG_V2 if get_assets().has(C.S12_BG_V2) else C.S12_BG


class _NpcAnimator(Animator):
    """The Animator for customers, fed by the walk itself instead of by x changes (smooth walk, Sean 15 Nov):
      - walking = "on the move along the path", so the walk never flickers to the standing pose and back
        (the old x-speed test sat right at its threshold on the diagonal walk to the counter)
      - the cycle advances by the full 2-D distance walked, so the steps keep up on the diagonal leg too"""
    moving = False
    dist = 0.0                         # px walked this frame (set by CounterScene._customer_step)
    heading_x = -1.0                   # sign = which way they walk (art faces left)

    def update(self, dt, dx, talking):
        self.started = self.stopped = self.stepped = False
        if dt <= 0:
            return
        was = self.walking
        self.walking = self.moving
        self.started, self.stopped = self.walking and not was, was and not self.walking
        sign = 1 if self.heading_x > 0 else -1
        self.speed = sign * self.dist / dt
        self.dir = sign if self.walking else 0
        if self.walking:
            before = int(self.stride * 2)
            self.stride += self.dist / self._stride_px()
            self.stepped = self.started or int(self.stride * 2) != before
        self.dist = 0.0
        self.talk_t = self.talk_t + dt if talking else 0.0
        self.talking = talking
        if talking:
            self.talked = True
        self._update_blink(dt)
        self.fade = min(1.0, self.fade + dt / C.ANIM_XFADE_S)


def _align_walk_frames(name):
    """ChatGPT drew each walk frame with the body at a slightly different x (up to ~50 px apart), so the body
    jumped back and forth as the frames changed. Measure where the upper body sits in every frame and shift
    each one onto the idle pose (ANIM_FRAME_DX). Measured from the art, so re-generated frames line up too."""
    if not getattr(C, "S1_NPC_ALIGN_FRAMES", False):
        return
    have = get_assets().has

    def body_x(aid):
        try:
            img = tex(aid).image.convert("RGBA")
        except Exception:
            return None
        a = img.getchannel("A")
        w, h = img.size
        a = a.crop((0, 0, w, int(h * C.S1_NPC_ALIGN_ROWS)))          # head + torso (legs swing, arms vary)
        hist = [0] * w
        px = a.load()
        for y in range(0, a.size[1], 3):
            for x in range(0, w, 2):
                if px[x, y] > 40:
                    hist[x] += 1
        tot = sum(hist)
        return sum(i * v for i, v in enumerate(hist)) / tot if tot else None

    ref = body_x(f"{name}_idle") if have(f"{name}_idle") else None
    if ref is None:
        return
    for f in C.S1_NPC_WALK_ORDER:
        aid = f"{name}_{f}"
        if have(aid) and aid not in C.ANIM_FRAME_DX:
            bx = body_x(aid)
            if bx is not None:
                C.ANIM_FRAME_DX[aid] = round(ref - bx)


class Customer(CastActor):
    """A background customer (S1): door -> along the far floor -> forward to a counter spot -> stands a while ->
    the same way back out -> waits off screen. Faces the counter (left) on the way in; turns round (mirror) to leave.
    With the Animator on, walk frames are picked by distance and mirrored for walking right.
    Smooth walk (Sean, 15 Nov): frames lined up on the body, a soft up-down bob instead of a hard dip, ease in/out,
    rounded corners, a steady lean, and a quick spin when they turn round at the counter (CastActor.width_k)."""

    def __init__(self, name, first_wait):
        x, y = C.S1_NPC_DOOR
        super().__init__(name, x, y, customer_scale(y))
        if self.anim:
            self.anim = _NpcAnimator(name, self.scale)
            self.anim.facing = C.S1_NPC_ART_FACING
        # walk clip order + stride for this customer (frames that don't exist yet are skipped by the Animator)
        C.ANIM_CLIPS.setdefault(f"{name}_walk", [f"{name}_{f}" for f in C.S1_NPC_WALK_ORDER])
        C.ANIM_STRIDE_PX.setdefault(name, C.S1_NPC_STRIDE_PX)
        _align_walk_frames(name)
        self.path, self.speed = [], 0.0
        self.heading = None              # smoothed unit direction of travel (rounds the corners)
        self.walk_t = 0.0                # seconds into the current walk (ease in)
        self.turn = 1.0                  # 0..1 turn-round spin at the counter (1 = not turning)
        self.soft_bob = C.S1_NPC_BOB     # smooth bob instead of the hard contact dip (CastActor._body_params)
        self.state, self.wait, self.spot = "away", first_wait, None
        self.visible = False

    def update(self, dt):
        if self.turn < 1.0:
            self.turn = min(1.0, self.turn + dt / C.S1_NPC_TURN_S)
            if self.turn >= 0.5:
                self.mirror = True       # facing flips at the thinnest moment of the spin
        self.width_k = abs(math.cos(math.pi * self.turn)) if self.turn < 1.0 else 1.0
        super().update(dt)
        moving = bool(self.anim and self.anim.walking)
        sign = 1 if (self.heading and self.heading[0] > 0) else -1
        k = min(1.0, dt * 6.0)          # steady lean + walk amount (no wobble from the step surge)
        self.lean += ((sign * C.S1_NPC_LEAN if moving else 0.0) - self.lean) * k
        self.walk += ((1.0 if moving else 0.0) - self.walk) * k

    def _step_weight(self):
        """Background people: only the footfall squash. No dust, no step sound (the crowd bed covers them)."""
        if self.anim.stepped:
            self.squash.kick(-C.ANIM_STEP_SQUASH * 0.4)


def customer_scale(feet_y):
    """Perspective: further back on the floor (higher feet y) = smaller."""
    (y0, s0), (y1, s1) = C.S1_NPC_SCALE
    return s0 + (s1 - s0) * clamp((feet_y - y0) / (y1 - y0))


class CounterScene(Scene):
    bg_color = (40, 30, 26)
    music_intensity = 0.15

    # ================================================================ shared setup
    def setup_counter(self):
        self.demo = self.flow.demo
        self.state, self.state_t = "intro", 0.0
        self.floaters: list[dict] = []
        sc, fy = C.S12_CAST_SCALE, C.S12_FEET_Y
        self.sean = CastActor("sean", C.S12_SEAN_X, fy, sc)
        self.sean.soft_bob, self.sean.soft_bob_phase = C.S12_SEAN_SOFT_BOB, C.S12_SEAN_SOFT_BOB_PHASE
        jx, jy, js = C.S12_JOSHUA
        self.joshua = CastActor("joshua", jx, jy, js)
        self.joshua_sip = Spring(0.0, 0.0, 200, 9)
        self.crowd = [self._new_walker(random.uniform(*C.S12_CROWD["x_range"])) for _ in range(C.S12_CROWD["count"])]

        sx, sy = C.S12_STEAM
        self.particles.emitter("steam", sx, sy, 6, spread=(70, 6))
        self.particles.emitter("mote", C.CX, C.CY + 120, 5, spread=(900, 400))
        for name, vol in C.S12_AMB:                 # docs/03: crowd + machine beds in S1 and S2
            self.audio.loop(name, "amb", vol)
        if getattr(self, "static_camera", False):
            self.rig.drift_on = False                # locked camera: the background never shows an edge
        else:
            self.rig.push_in(C.S12_PUSH_IN[0], C.S12_PUSH_IN[1], focus=(C.CX, C.CY - 80), ease="linear")
        if self.demo:
            self.dialogue.auto = C.DEMO_AUTO_ADVANCE
            self.dialogue.cps_mult = C.DEMO_CPS_MULT

    # ================================================================ background customers (S1)
    def setup_customers(self):
        """Real customers walking to the counter and back. Only those whose art exists are created."""
        self.customers: list[Customer] = []
        self.npc_gap = 0.0
        if not C.S1_NPC_ON:
            return
        have = get_assets().has
        for i, name in enumerate(C.S1_NPCS):
            if have(f"{name}_idle"):
                first = C.S1_NPC_FIRST_S[min(i, len(C.S1_NPC_FIRST_S) - 1)]
                self.customers.append(Customer(name, random.uniform(*first)))

    def _spot_taken(self, i, me=None):
        return any(o is not me and o.spot == i and o.state != "away" for o in self.customers)

    def _free_spot(self):
        """The furthest free spot whose way in is clear: the walk to spot i passes every spot after it."""
        n = len(C.S1_NPC_SPOTS)
        for i in range(n):
            if not self._spot_taken(i) and not any(self._spot_taken(j) for j in range(i + 1, n)):
                return i
        return None

    def update_customers(self, dt):
        self.npc_gap -= dt
        moving = any(c.state in ("in", "out") for c in self.customers)
        for c in self.customers:
            if c.anim:
                c.anim.moving = False                        # set again by _customer_step while they walk
            if c.state in ("in", "out"):
                self._customer_step(c, dt)
            c.scale = customer_scale(c.feet_y)
            c.update(dt)
            if c.state in ("away", "order"):
                c.wait -= dt
            if not C.ANIM_ON:                                # kill-switch path: the old 2-frame toggle
                walking = c.state in ("in", "out") and get_assets().has(f"{c.name}_walk_a")
                c.pose = ("walk_a" if int(c.phase / math.pi) % 2 == 0 else "walk_b") if walking else "idle"
        if moving or self.npc_gap > 0:                       # one walker at a time: nobody crosses anybody
            return
        n = len(C.S1_NPC_SPOTS)
        for c in self.customers:
            if c.wait > 0:
                continue
            if c.state == "away":
                spot = self._free_spot()
                if spot is not None:
                    self._customer_go(c, spot, "in")
                    return
            elif c.state == "order" and not any(self._spot_taken(j, c) for j in range(c.spot + 1, n)):
                self._customer_go(c, c.spot, "out")          # leaves only when nobody stands in the way out
                return

    def _customer_go(self, c, spot, state):
        self.npc_gap = C.S1_NPC_GAP_S
        c.state = state
        if state == "in":
            sx, sy = C.S1_NPC_SPOTS[spot]
            c.spot = spot
            c.x, c.feet_y = self._npc_door()
            c._lastx = c.x                                   # appearing at the door is not a step
            c.mirror, c.visible, c.pose = False, True, "idle"
            if not self._npc_from_right():                   # old background: walks in out of the back of the restaurant
                c.alpha = 0
                self.tweens.to(c, "alpha", 255, C.S1_NPC_FADE_S, "linear")
            path = [C.S1_NPC_TURN, (sx + random.uniform(-12, 12), sy)]
        else:
            c.turn = 0.0                                     # spin round (mirror flips half way), then walk out
            path = [C.S1_NPC_TURN, self._npc_door()]
        self._customer_leg(c, path)

    def _customer_leg(self, c, path):
        c.path, c.speed = list(path), random.uniform(*C.S1_NPC_SPEED)
        c.heading, c.walk_t = None, 0.0

    def _customer_step(self, c, dt):
        """Walk along the path, smoothly (Sean, 15 Nov):
          - ease in over S1_NPC_ACCEL_S and slow down over the last S1_NPC_DECEL_PX (no instant start / stop)
          - a gentle speed surge within each step (S1_NPC_STEP_EASE) so the planted foot doesn't slide
          - the heading turns gradually, so the corner at S1_NPC_TURN is a curve, not a sharp zig-zag
        The walk cycle follows the distance walked, so slowing down slows the legs too (no sliding)."""
        if not c.path:
            self._customer_arrived(c)
            return
        if c.turn < 0.5:                                     # still spinning round at the counter
            return
        c.walk_t += dt
        tx, ty = c.path[0]
        dx, dy = tx - c.x, ty - c.feet_y
        dist = math.hypot(dx, dy)
        remaining, px, py = dist, tx, ty
        for nx, ny in c.path[1:]:
            remaining += math.hypot(nx - px, ny - py)
            px, py = nx, ny
        ease_in = min(1.0, 0.3 + 0.7 * c.walk_t / C.S1_NPC_ACCEL_S)
        ease_out = clamp(remaining / C.S1_NPC_DECEL_PX, 0.3, 1.0)
        surge = 1.0
        if c.anim and c.anim.walking:
            step = (c.anim.stride * 2.0) % 1.0               # 0 = a foot just landed, 0.5 = legs passing
            surge = 1.0 - C.S1_NPC_STEP_EASE * math.cos(step * math.tau)
        move = c.speed * min(ease_in, ease_out) * surge * dt
        final = len(c.path) == 1
        if dist > 1e-6:
            want = (dx / dist, dy / dist)
            if c.heading is None or (final and dist < C.S1_NPC_CORNER_PX):
                h = want                                     # first step / last metres: straight at the target
            else:
                k = min(1.0, dt * C.S1_NPC_STEER)
                hx, hy = c.heading[0] + (want[0] - c.heading[0]) * k, c.heading[1] + (want[1] - c.heading[1]) * k
                n = math.hypot(hx, hy) or 1.0
                h = (hx / n, hy / n)
            c.heading = h
        h = c.heading or (-1.0, 0.0)
        if final and dist <= move:
            c.x, c.feet_y = tx, ty
            c.path.pop(0)
            moved = dist
        else:
            if not final and dist < C.S1_NPC_CORNER_PX:     # cut the corner: head for the next point already
                c.path.pop(0)
            c.x += h[0] * move
            c.feet_y += h[1] * move
            moved = move
        if c.anim:
            c.anim.moving = True
            c.anim.dist += moved
            if abs(h[0]) > 0.05:
                c.anim.heading_x = h[0]

    @staticmethod
    def _npc_from_right():
        return C.S1_NPC_ENTER_RIGHT or counter_bg() == C.S12_BG_V2   # walk in from the right edge, never fade

    def _npc_door(self):
        return C.S1_NPC_DOOR_RIGHT if self._npc_from_right() else C.S1_NPC_DOOR

    def _customer_arrived(self, c):
        if c.state == "in":
            c.state, c.wait = "order", random.uniform(*C.S1_NPC_STAND_S)
            c.squash.kick(3)                                 # little "hello" bounce at the counter
        else:
            c.state, c.wait, c.spot = "away", random.uniform(*C.S1_NPC_AWAY_S), None
            c.visible = False
            c.alpha = 255

    def draw_customers(self):
        """Drawn before Joshua and the cast: customers are always further back than him on screen."""
        sw, sh, sa = getattr(C, "S1_NPC_SHADOW", (0, 0, 0))
        for c in sorted(self.customers, key=lambda k: -k.feet_y):
            if sa and c.visible:                 # contact shadow: grounds them on the floor (Sean, 14 Nov)
                arcade.draw_ellipse_filled(c.x, c.feet_y + 4, sw * c.scale, sh * c.scale, (40, 24, 14, int(sa * c.alpha / 255)))
            c.draw()

    def music(self, name):
        self.audio.play_track(name, C.S12_MUSIC_VOL)

    def say_key(self, key, on_done=None):
        """Play a dialogue.json key with every speaker's bubble anchored above their head."""
        self.dialogue.play_key(key, self.anchors(), on_done=on_done)

    def say_lines(self, lines, on_done=None):
        self.dialogue.play(lines, self.anchors(), on_done=on_done)

    def anchors(self):
        out = {}
        for name, actor in self.speaking_rigs.items():
            hx, hy = actor.head
            out[name] = (hx, min(hy, C.H - 330))       # keep tall bubbles on screen
        return out

    def floater(self, text, x, y, color=C.GOLD, size=54):
        self.floaters.append(dict(text=text, x=x, y=y, t=0.0, color=color, size=size))

    # ================================================================ shared update
    def update_counter(self, dt):
        self.state_t += dt
        self.joshua_sip.update(dt)
        if int(self.time / 4.0) != int((self.time - dt) / 4.0):     # every 4 s Joshua takes a sip
            self.joshua_sip.kick(5)
        for w in self.crowd:
            w["x"] += w["v"] * dt
            w["phase"] += abs(w["v"]) * dt * 0.05
            lo, hi = C.S12_CROWD["x_range"]
            if w["x"] < lo - 200 or w["x"] > hi + 200:
                w.update(self._new_walker(hi + 150 if w["v"] < 0 else lo - 150))
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.4]

    def _new_walker(self, x):
        cr = C.S12_CROWD
        v = random.uniform(*cr["speed"]) * random.choice((-1, 1))
        return dict(x=x, y=random.uniform(*cr["y"]), v=v, s=random.uniform(*cr["scale"]),
                    phase=random.random() * 6, shade=random.randint(30, 70))

    # ================================================================ shared drawing (world space)
    def draw_set(self):
        """Background + everything that lives in it (drawn before the cast)."""
        arcade.draw_texture_rect(tex(counter_bg()), arcade.XYWH(C.CX, C.CY, C.W * 1.05, C.H * 1.05))
        self._draw_screens()
        if C.S12_CROWD_ON:
            self._draw_crowd()

    def _draw_screens(self):
        t = self.time
        # menu board: a rare double flicker, like a real light box
        cx, cy, w, h = C.S12_MENU_RECT
        flick = math.sin(t * 13.0) * math.sin(t * 7.1 + 1.0)
        if flick > 0.93:
            arcade.draw_lbwh_rectangle_filled(cx - w / 2, cy - h / 2, w, h, (255, 255, 255, 60))
        # kiosk / TV screens: slow glow pulse, each on its own beat
        skip = C.S12_KIOSK_GLOW_V2_SKIP if counter_bg() == C.S12_BG_V2 else ()
        for i, (sx, sy, sw, sh) in enumerate(C.S12_KIOSK_SCREENS):
            if i in skip:                                    # that kiosk is not in the v2 background
                continue
            a = int(18 + 16 * (0.5 + 0.5 * math.sin(t * 1.7 + i * 1.9)))
            arcade.draw_ellipse_filled(sx, sy, sw * 1.6, sh * 1.3, (170, 225, 255, a))

    def _draw_crowd(self):
        """Background customers as soft silhouettes (no art needed, reads as depth)."""
        a = C.S12_CROWD["alpha"]
        for w in sorted(self.crowd, key=lambda k: -k["y"]):
            s = w["s"]
            bob = abs(math.sin(w["phase"])) * 6 * s
            col = (w["shade"], w["shade"] - 10, w["shade"] + 5, a)
            x, y = w["x"], w["y"] + bob
            arcade.draw_ellipse_filled(x, y + 95 * s, 70 * s, 150 * s, col)          # body
            arcade.draw_circle_filled(x, y + 200 * s, 30 * s, col)                    # head
            swing = math.sin(w["phase"]) * 14 * s
            arcade.draw_line(x - 12 * s, y + 25 * s, x - 12 * s + swing, y - 30 * s, col, 14 * s)   # legs
            arcade.draw_line(x + 12 * s, y + 25 * s, x + 12 * s - swing, y - 30 * s, col, 14 * s)

    def draw_joshua(self):
        """Joshua sips his coffee: a little lift + squash every few seconds (he is ALWAYS watching)."""
        j = self.joshua
        base = j.feet_y
        j.feet_y = base + max(0.0, self.joshua_sip.value) * 3
        j.draw()
        j.feet_y = base

    def draw_floaters(self):
        for f in self.floaters:
            k = f["t"] / 1.4
            pop = min(1.0, f["t"] * 8) * (1 + 0.25 * math.sin(min(1.0, f["t"] * 6) * math.pi))
            a = int(255 * clamp(1.6 - k * 1.6))
            # font size must stay > 0 (Windows DirectWrite rejects size 0) and is snapped to 4 px steps,
            # so the pop-in does not build a brand-new font for every frame
            size = max(12, int(f["size"] * pop / 4) * 4)
            y = f["y"] + 120 * k
            self._floater_text(f"fl{id(f)}s", f["text"], f["x"] + 4, y - 4, size, (20, 16, 24, a))   # shadow
            self._floater_text(f"fl{id(f)}", f["text"], f["x"], y, size, (*f["color"][:3], a))

    def _floater_text(self, key, text, x, y, size, rgba):
        """Pop-in size comes from the cache key; the fade-out alpha is set here every frame
        (TextCache only updates the colour when the RGB changes)."""
        # one cached Text per 4 px size step: changing font_size on a live Text crashes pyglet
        t = self.text.get(f"{key}@{size}", text, size, rgba, anchor_x="center", font_name=C.FONT_BOLD)
        if tuple(t.color) != tuple(rgba):
            t.color = rgba
        t.x, t.y = x, y
        t.draw()

    # ================================================================ helpers
    @property
    def iris_focus(self):
        """Where an iris transition closes / opens in this scene: on Sean's face (docs/03, S2 exit)."""
        hx, hy = self.sean.head
        return clamp(hx, 0, C.W), clamp(hy - C.W2_IRIS_HEAD_DROP, 0, C.H)

    def world_mouse(self, x, y):
        """Window pixels -> world coordinates (the camera zooms and drifts)."""
        p = self.camera.unproject((x, y))
        return p[0], p[1]

    @staticmethod
    def text_of(key):
        return script()[key]
