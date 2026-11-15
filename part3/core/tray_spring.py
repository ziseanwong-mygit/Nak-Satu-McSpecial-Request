"""TraySpring: a held tray follows the hands through a damped spring (S4 and S5, animation revamp).

The spring works on the tray's OFFSET from the palms (not on its world position), driven by the hands'
acceleration, like a real load on flexible arms:

    offset'' = -k * offset - d * offset' - hands_acceleration

So walking at a steady speed leaves the tray centred on the palms; speeding up, braking, jumping or a
step dip leave it a few px behind, then it catches up and overshoots slightly - that is what makes it
look heavy. The offset is clamped (max_lag) so the tray can never visibly leave the palms.
kick() is a vertical impulse (a footfall, a landing, catching the tray).
"""
from .tween import clamp


class TraySpring:
    def __init__(self, x, y, stiffness, damping, max_lag):
        self.k, self.d = stiffness, damping
        self.max_lag = max_lag                  # (x px, y px) the tray may trail the hands
        self.hands = (x, y)
        self.off = [0.0, 0.0]                   # tray - hands
        self.vel = [0.0, 0.0]

    def update(self, hx, hy, dt, ax=0.0, ay=0.0):
        """Follow the hands (hx, hy) for dt seconds; ax, ay = the hands' acceleration in px/s^2."""
        self.hands = (hx, hy)
        if dt <= 0:
            return
        steps = max(1, int(dt / 0.008))         # sub-steps: a big dt can't explode the spring
        h = dt / steps
        for _ in range(steps):
            for i, acc in ((0, ax), (1, ay)):
                self.vel[i] += (-self.k * self.off[i] - self.d * self.vel[i] - acc) * h
                self.off[i] += self.vel[i] * h
        for i in (0, 1):
            m = self.max_lag[i]
            if abs(self.off[i]) > m:
                self.off[i] = clamp(self.off[i], -m, m)
                self.vel[i] = 0.0

    def kick(self, vy):
        """Vertical impulse in px/s (negative = down)."""
        self.vel[1] += vy

    @property
    def pos(self):
        return self.hands[0] + self.off[0], self.hands[1] + self.off[1]
