"""CameraRig: shake, push-in, pan and idle drift on top of an arcade Camera2D.

The scene owns `self.camera` (required by the group's GameWindow, docs/15). The rig
only writes camera.position / zoom / angle each frame.
"""
import math
import random
from .. import config as C
from .tween import TweenManager, Value


class CameraRig:
    def __init__(self, camera, base=(C.CX, C.CY)):
        self.camera = camera
        self.base = base
        self.tw = TweenManager()
        self.pan = _XY()                # extra offset from `base` (world units)
        self.zoom = Value(1.0)
        self.focus = (C.CX, C.CY)       # point that stays fixed while zooming
        self.drama_zoom = Value(1.0)    # a second zoom layer for dramatic lines: multiplies on top of `zoom`,
        self.drama_focus = (C.CX, C.CY)  # so it never cancels a scene's own slow push-in
        self.trauma = 0.0               # 0..1, shake strength = trauma^2
        self.drift_on = True
        self.drift_scale = 1.0
        self._t = random.random() * 100
        self._phase = [random.random() * 6.28 for _ in range(6)]

    # ---- commands (all eased, never instant) ----
    def shake(self, amount=0.6):
        """Add trauma (0..1). Several hits stack, then decay. Hit-stop pairs well with this."""
        self.trauma = min(1.0, self.trauma + amount)

    def push_in(self, zoom=1.15, dur=0.8, focus=None, ease="in_out_cubic"):
        if focus:
            self.focus = focus
        self.tw.to(self.zoom, "v", zoom, dur, ease)

    def pull_out(self, dur=0.6): self.push_in(1.0, dur)

    def drama(self, zoom=1.1, focus=None, dur=0.5):
        """Extra push-in for a dramatic line (stacks with push_in). drama_end() eases it back."""
        if focus:
            self.drama_focus = focus
        self.tw.to(self.drama_zoom, "v", zoom, dur, "in_out_cubic")

    def drama_end(self, dur=0.45):
        self.tw.to(self.drama_zoom, "v", 1.0, dur, "in_out_cubic")

    def pan_to(self, x, y, dur=1.0, ease="in_out_cubic"):
        """Pan so that world point (x, y) is screen centre."""
        self.tw.to(self.pan, "x", x - self.base[0], dur, ease)
        self.tw.to(self.pan, "y", y - self.base[1], dur, ease)

    def snap_reset(self):
        self.pan.x = self.pan.y = 0.0
        self.zoom.v = 1.0
        self.drama_zoom.v = 1.0
        self.trauma = 0.0

    # ---- per frame ----
    def update(self, dt):
        self.tw.update(dt)
        self._t += dt
        self.trauma = max(0.0, self.trauma - C.CAM_SHAKE_DECAY * dt)

        x = self.base[0] + self.pan.x
        y = self.base[1] + self.pan.y
        angle = 0.0

        if self.drift_on:   # slow figure-8 sway: "no still scenes" (Quality Bar 1)
            x += math.sin(self._t * C.CAM_DRIFT_SPEED[0]) * C.CAM_DRIFT_AMPLITUDE[0] * self.drift_scale
            y += math.sin(self._t * C.CAM_DRIFT_SPEED[1] + 1.3) * C.CAM_DRIFT_AMPLITUDE[1] * self.drift_scale

        if self.trauma > 0:  # smooth pseudo-noise from summed sines (no per-frame random jitter)
            s = self.trauma ** 2
            f = C.CAM_SHAKE_FREQ
            p = self._phase
            x += s * C.CAM_SHAKE_MAX_OFFSET * math.sin(self._t * f + p[0]) * math.sin(self._t * f * 0.37 + p[1])
            y += s * C.CAM_SHAKE_MAX_OFFSET * math.sin(self._t * f * 1.13 + p[2]) * math.sin(self._t * f * 0.41 + p[3])
            angle = s * C.CAM_SHAKE_MAX_ROLL * math.sin(self._t * f * 0.9 + p[4])

        z = self.zoom.v
        if z != 1.0:   # keep the focus point fixed on screen while zooming
            fx, fy = self.focus
            x = fx + (x - fx) / z
            y = fy + (y - fy) / z

        dz = self.drama_zoom.v
        if dz != 1.0:  # same idea, second layer: the speaker's face stays put
            fx, fy = self.drama_focus
            x = fx + (x - fx) / dz
            y = fy + (y - fy) / dz
            z *= dz

        self.camera.position = (x, y)
        self.camera.zoom = z
        self.camera.angle = angle


class _XY:
    def __init__(self): self.x = 0.0; self.y = 0.0
