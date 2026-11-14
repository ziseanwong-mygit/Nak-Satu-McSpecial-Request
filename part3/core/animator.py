"""Animator: decides WHICH approved image a character shows this frame (walk frame, mouth open or
closed, blink) and when to cross-fade between two images. Revamp phase 1 (docs/ANIMATION_REVAMP_PLAN.md).

The scenes don't change: they still set actor.pose, actor.talking and tween actor.x. The Actor
(scenes/kitchen.py) hands the Animator how far it moved this frame; the Animator answers with a list of
layers to draw. Missing frames fall back to the single pose PNG, so the game always runs.
Art is only CHOSEN, mirrored (never Sean, NO_FLIP) and faded here, never edited (hard rule).

Tiny state machine, checked in this order every frame:
  walking   x is changing faster than ANIM_WALK_MIN_SPEED and the character has >= 2 walk frames
            -> frame = clip[stride % 1 * n]; stride grows with DISTANCE (not time), so feet don't slide
  talking   the pose has a mouth pair (same body, mouth shut / open) -> flap with an irregular rhythm;
            Xue Xian (whose talk pose is a different body) holds her talk pose for the whole line instead
  idle      the pose itself (or <pose>_blink for 0.12 s now and then, if that art exists)
A change of "family" (walk -> idle, idle -> carry, ...) cross-fades over ANIM_XFADE_S.
"""
import math
import random
from .. import config as C
from .assets import get_assets


def clip_frames(clip_id):
    """Frame ids of a clip that exist, e.g. 'sean_walk' -> ['sean_walk_a', 'sean_walk_b', ...].
    ANIM_CLIPS may list the frames by hand (to reuse a name without a letter, or to change the order)."""
    have = get_assets().has
    alt = getattr(C, "ANIM_CLIP_ALTS", {}).get(clip_id)      # newer art for the same clip, used once it exists
    if alt:
        frames = clip_frames(alt)
        if len(frames) >= 2:
            return frames
    ids = C.ANIM_CLIPS.get(clip_id) or [f"{clip_id}_{c}" for c in "abcdefgh"]
    return [i for i in ids if have(i)]


class Animator:
    def __init__(self, name, scale):
        self.name = name
        self.scale = scale             # the actor's draw scale (bigger actor = longer steps); kept up to date by Actor
        self.facing = C.ANIM_FACING.get(name, "front")   # which way the walk ART faces
        self.speed = 0.0               # smoothed signed speed, px/s (smoothing ignores tiny trembles)
        self.stride = 0.0              # walk cycle position: +1.0 = one full cycle = two steps
        self.dir = 0                   # -1 left, 0 standing, +1 right
        self.walking = False
        self.started = self.stopped = False   # True on the one frame a walk starts / stops
        self.stepped = False           # True on the one frame a new step starts (sound, dust, squash)
        self.talk_t = 0.0              # time since this line started (drives the mouth)
        self.talking = False
        self.flapping = False          # a real mouth pair is used (the actor then drops its talk squash)
        self.blink_in = random.uniform(*C.ANIM_BLINK_EVERY)
        self.blink_t = 0.0
        self.family = None             # what is on screen: "walk" or a pose id (cross-fade when it changes)
        self.shown = None              # (asset id, mirror) drawn last frame
        self.fade_from, self.fade = None, 1.0
        self.contact = False           # True on frames where a foot is planted (frames a, c)
        self.frames_used = False       # True while real walk frames are shown (the actor then skips its bob)
        self.rest_pose, self.talked = None, False   # pose shown + "has it talked since?" (mouth rests shut after a line)

    # ---------------------------------------------------------------- per frame
    def update(self, dt, dx, talking):
        self.started = self.stopped = self.stepped = False
        if dt <= 0:                     # hit-stop frame: freeze, so a pause never reads as "stopped"
            return
        if abs(dx) > C.ANIM_TELEPORT_PX:
            dx = 0.0                    # a jump in x (scene reset) is not a walk
        # low-pass filter on the speed: a walk is a steady drift, a tremble averages out to ~0
        self.speed += (dx / dt - self.speed) * min(1.0, dt * C.ANIM_SPEED_SMOOTH)
        was = self.walking
        self.walking = abs(self.speed) > C.ANIM_WALK_MIN_SPEED
        self.started, self.stopped = self.walking and not was, was and not self.walking
        self.dir = (1 if self.speed > 0 else -1) if self.walking else 0
        if self.walking:
            before = int(self.stride * 2)                   # two steps per cycle
            self.stride += abs(dx) / self._stride_px()
            self.stepped = self.started or int(self.stride * 2) != before
        self.talk_t = self.talk_t + dt if talking else 0.0
        self.talking = talking
        if talking:
            self.talked = True             # this pose has spoken: when the line ends its mouth rests SHUT
        self._update_blink(dt)
        self.fade = min(1.0, self.fade + dt / C.ANIM_XFADE_S)

    def _stride_px(self):
        """px travelled per full cycle; ANIM_STRIDE_PX is measured at the S1/S2 cast scale."""
        return C.ANIM_STRIDE_PX.get(self.name, C.ANIM_STRIDE_PX_DEFAULT) * self.scale / C.ANIM_STRIDE_REF_SCALE

    def _update_blink(self, dt):
        self.blink_in -= dt
        if self.blink_in <= 0:
            self.blink_t, self.blink_in = C.ANIM_BLINK_S, random.uniform(*C.ANIM_BLINK_EVERY)
        self.blink_t = max(0.0, self.blink_t - dt)

    # ---------------------------------------------------------------- which image
    def _mirror_for_walk(self):
        """False = draw as is, True = mirror, None = this character can't walk this way with frames."""
        if self.facing == "front" or self.dir == 0:
            return False
        if ("right" if self.dir > 0 else "left") == self.facing:
            return False
        return None if self.name in C.NO_FLIP else True      # Sean is never mirrored: no frames, keep the shuffle

    def _mouth(self, pose_id):
        """(asset id, family) while talking.
        1. a mouth pair for this pose (same body, mouth shut / open): flap between them
        2. idle pose + a talk-hold pose (Xue Xian): show the hold pose for the whole line, flapping
           the hold pose's own mouth pair if it has one (xuexian_talk_shut / xuexian_talk)
        3. idle pose + a <name>_talk image: flap like before the revamp
        4. any other pose: keep it (a nod comes from the actor)
        The flap mixes two sine waves of different speeds, so the rhythm is irregular, like speech."""
        have = get_assets().has
        idle = pose_id == f"{self.name}_idle"
        pair = C.ANIM_MOUTH.get(pose_id)
        if not (pair and have(pair[0]) and have(pair[1])):
            hold = C.ANIM_TALK_HOLD.get(self.name)
            if idle and hold and have(hold):
                pair = C.ANIM_MOUTH.get(hold)           # the hold pose may have its own mouth pair (xuexian_talk)
                if not (pair and have(pair[0]) and have(pair[1])):
                    return hold, hold
                pose_id = hold                           # family = hold pose: cross-fade in once, then flap
            else:
                pair = (pose_id, f"{self.name}_talk") if idle and have(f"{self.name}_talk") else None
        if not pair:
            return pose_id, pose_id
        self.flapping = True
        t = self.talk_t * C.ANIM_MOUTH_HZ * math.tau
        k = math.sin(t) + 0.6 * math.sin(t * 0.37 + 1.3)
        return (pair[1] if k > C.ANIM_MOUTH_OPEN_AT else pair[0]), pose_id

    def _pose_id(self, pose):
        """<name>_<pose>, or <name>_idle when that pose was never drawn (e.g. joshua_talk)."""
        pid = f"{self.name}_{pose}"
        return pid if get_assets().has(pid) else f"{self.name}_idle"

    def _walk_clip(self, pose):
        """Clip played while this pose moves: an explicit ANIM_WALK_CLIP entry (xuexian_run / _panic),
        else <name>_walk for the plain standing poses only. A carry / slip / cheer pose that moves keeps
        its own image (walk frames would drop the tray or undo the gag)."""
        explicit = C.ANIM_WALK_CLIP.get(f"{self.name}_{pose}")
        if explicit:
            return explicit
        return f"{self.name}_walk" if pose in C.ANIM_WALK_POSES else None

    def pick(self, pose):
        """(asset id, mirror, family) for this frame."""
        self.contact = self.frames_used = self.flapping = False
        clip = self._walk_clip(pose) if self.walking else None
        if clip:
            frames = clip_frames(clip)
            mirror = self._mirror_for_walk()
            if mirror is None:                          # never-mirrored character walking against its art (Sean left):
                left = getattr(C, "ANIM_LEFT_CLIPS", {}).get(clip)       # its own left-walk frames, if drawn
                left_frames = clip_frames(left) if left else []
                if len(left_frames) >= 2:
                    frames, mirror = left_frames, False
            if len(frames) >= 2 and mirror is not None:
                n = len(frames)
                i = int((self.stride % 1.0) * n) % n
                self.contact = i % max(1, n // 2) == 0        # first frame of each step = a foot planted
                self.frames_used = True
                return frames[i], mirror, "walk"
        pose_id = self._pose_id(pose)
        if pose_id != self.rest_pose:      # a new pose starts with its own drawn mouth (a gasp, a grin)
            self.rest_pose, self.talked = pose_id, self.talking
        if self.talking:
            aid, family = self._mouth(pose_id)
            return aid, False, family
        pair = C.ANIM_MOUTH.get(pose_id)
        if self.talked and pair and pair[1] == pose_id and get_assets().has(pair[0]):
            return pair[0], False, pose_id   # art drawn mouth-open (cheer, excited, panic...): close it after talking
        if self.blink_t > 0 and get_assets().has(pose_id + "_blink") and pose_id + "_blink" not in C.ANIM_BLINK_SKIP:
            return pose_id + "_blink", False, pose_id
        return pose_id, False, pose_id

    def layers(self, pose):
        """What to draw, bottom first: [(asset id, mirror, alpha 0..1)]. Two layers while cross-fading:
        the old image stays solid underneath (1 - fade), the new one fades in on top twice as fast,
        so the body never turns see-through in the middle of the fade."""
        aid, mirror, family = self.pick(pose)
        if self.family is not None and family != self.family and self.shown is not None:
            self.fade_from, self.fade = self.shown, 0.0       # family changed: fade from what was on screen
        self.family, self.shown = family, (aid, mirror)
        if self.fade < 1.0 and self.fade_from and self.fade_from != self.shown:
            return [(*self.fade_from, 1.0 - self.fade), (aid, mirror, min(1.0, 2.0 * self.fade))]
        return [(aid, mirror, 1.0)]
