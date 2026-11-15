"""S6 part 2 - pour the Coke (after the Big Mac is built). Sean pours Coca-Cola from the bottle into the
same paper cup as the S3 soda station, so the set meal in the finale really has its drink.

Controls: move the mouse to aim, HOLD the mouse button (or SPACE) to tip the bottle, let go to stop.

What is simulated:
  Bottle   tips over while you hold (S6_DRINK_TILT_SPEED deg/s) and rights itself when you let go.
           Past S6_DRINK_FLOW_FROM degrees the Coke comes out; the further it tips, the faster it flows.
  Stream   a projectile: it leaves the bottle mouth along the neck and falls with gravity,
           x(t) = mx + vx t,  y(t) = my + vy t - g t^2 / 2.  A fast pour shoots further out, so the
           player has to move the bottle back to keep the stream in the cup.
  Cup      liquid + foam like S3: a fast pour makes more foam; foam slowly settles into liquid.
  Spill    stream outside the cup mouth, or the cup running over = Coke on the table. More than
           S6_DRINK_SPILL_MAX of a cup on the table = game over (a couple of drops are forgiven).
"""
import math
import random
import arcade
from .. import config as C
from ..core.tween import Spring, Value, clamp, lerp
from .kitchen_stations import tex, rot, cup_profile, cup_edges


class DrinkPour:
    def __init__(self, scene):
        self.s = scene
        self.cup_x, self.cup_bottom, self.k = C.S6_DRINK_CUP
        ct = tex("cup_cola")
        self.cup_w, self.cup_h = ct.width * self.k, ct.height * self.k
        self.prof = cup_profile("cup_cola")             # inner outline of the cup art (shared with S3)
        full = tex("coke_bottle")                       # the bottle art has its cap on: crop the cap off
        self.bottle = full.crop(0, C.S6_DRINK_CAP_ROWS, full.width, full.height - C.S6_DRINK_CAP_ROWS)
        self.bw, self.bh = self.bottle.width * C.S6_DRINK_BOTTLE_SCALE, self.bottle.height * C.S6_DRINK_BOTTLE_SCALE
        self.bx = C.S6_DRINK_X_RANGE[1]                 # bottle centre (follows the mouse x)
        self.tilt = 0.0                                 # degrees, 0 = upright, + = tipped to the left
        self.holding = False
        self.liquid = self.foam = 0.0                   # cup fill, 1.0 = brim
        self.spilled = 0.0                              # cups of Coke on the table
        self.flow = 0.0                                 # 0..1 how hard it is pouring right now
        self.state = "enter"                            # enter -> pour -> done | spilled
        self.settle = 0.0
        self.enter = Value(0.0)                         # 0..1 cup and bottle slide in
        self.pop = Spring(0.0, 0.0, 260, 10)
        self.puddles = []                               # [x, radius] on the table
        self.stream = []                                # world points of the current stream (for drawing)
        self.land_in = True
        self.drip_t = 0.0
        self.seed = [(random.uniform(-1, 1), random.random(), random.uniform(0.7, 1.2)) for _ in range(14)]
        self.voice = scene.audio.loop("drink_flowing_sound", "sfx", 0.0)
        scene.tweens.to(self.enter, "v", 1.0, 0.7, "out_back", on_done=lambda *_: self._ready())

    def _ready(self):
        self.state = "pour"
        self.s.audio.sfx("thunk_grab", 0.6)

    # ---------------------------------------------------------------- geometry
    @property
    def total(self):
        return self.liquid + self.foam

    @property
    def cup_cy(self):
        return self.cup_bottom + self.cup_h / 2 + (1 - self.enter.v) * -400

    def mouth(self):
        """Cup opening: centre x, y and half width (world)."""
        mx, my, ma, _ = self.prof["mouth"]
        return self.cup_x + mx * self.k, self.cup_cy + my * self.k, ma * self.k

    def level_y(self, level):
        return self.cup_cy + lerp(self.prof["y_bot"], self.prof["y_top"], level) * self.k

    def pivot(self):
        """The bottle turns about a point near its neck (S6_DRINK_PIVOT up from the centre), the way you
        tip a bottle with your wrist: the mouth stays near the mouse, so aiming feels direct."""
        return self.bx, C.S6_DRINK_HOLD_Y + (1 - self.enter.v) * 500

    def bottle_c(self, tilt=None):
        """Bottle centre: the pivot minus the rotated pivot offset (at the current tilt unless given)."""
        tilt = self.tilt if tilt is None else tilt
        px, py = self.pivot()
        ox, oy = rot(0, self.bh * C.S6_DRINK_PIVOT, 0, 0, tilt)
        return px - ox, py - oy

    def bottle_mouth(self, tilt=None):
        """The open neck of the bottle, rotated with the tilt (left = positive)."""
        tilt = self.tilt if tilt is None else tilt
        bx, by = self.bottle_c(tilt)
        return rot(0, self.bh / 2, bx, by, tilt)

    def _flow_at(self, tilt):
        return clamp((tilt - C.S6_DRINK_FLOW_FROM) / (C.S6_DRINK_TILT_MAX - C.S6_DRINK_FLOW_FROM))

    def _launch(self, tilt=None, flow=None):
        """Stream start velocity: along the neck, faster when tipped further."""
        tilt = self.tilt if tilt is None else tilt
        flow = self.flow if flow is None else flow
        a = math.radians(tilt)
        v = C.S6_DRINK_STREAM_V * (0.35 + 0.65 * flow)
        return -math.sin(a) * v, math.cos(a) * v

    def landing(self, tilt=None):
        """Where the stream reaches the cup's rim height (solve y(t) = rim for t > 0). Returns x, t."""
        tilt = self.tilt if tilt is None else tilt
        mx, my = self.bottle_mouth(tilt)
        vx, vy = self._launch(tilt, self._flow_at(tilt))
        _, rim, _ = self.mouth()
        g = C.S6_DRINK_GRAVITY
        dy = my - rim                                   # we need my + vy t - g t^2/2 = rim
        t = (vy + math.sqrt(max(0.0, vy * vy + 2 * g * dy))) / g
        return mx + vx * t, t

    # ---------------------------------------------------------------- input
    def press(self):
        if self.state == "pour":
            self.holding = True

    def release(self):
        self.holding = False

    # ---------------------------------------------------------------- per frame
    def update(self, dt, mouse_x):
        self.pop.update(dt)
        if self.state in ("enter", "pour"):             # the bottle follows the mouse (a little lag = weight)
            lo, hi = C.S6_DRINK_X_RANGE
            self.bx += (clamp(mouse_x, lo, hi) - self.bx) * min(1.0, dt * C.S6_DRINK_FOLLOW)
        hold = self.holding and self.state == "pour"
        speed = C.S6_DRINK_TILT_SPEED if hold else -C.S6_DRINK_TILT_BACK
        self.tilt = clamp(self.tilt + speed * dt, 0.0, C.S6_DRINK_TILT_MAX)
        self.flow = clamp((self.tilt - C.S6_DRINK_FLOW_FROM) / (C.S6_DRINK_TILT_MAX - C.S6_DRINK_FLOW_FROM))
        self._pour(dt)
        self._settle_foam(dt)
        if self.voice:
            self.voice.base = 0.65 * min(1.0, self.flow * 2)
        if self.state == "pour":
            self._check(dt)

    def _pour(self, dt):
        self.stream = []
        if self.flow <= 0:
            return
        vol = self.flow * C.S6_DRINK_FLOW_RATE * dt
        x, t_land = self.landing()
        cx, _, half = self.mouth()
        self.land_in = abs(x - cx) < half * C.S6_DRINK_MOUTH_SLACK
        if self.land_in:                                # into the cup: fast pours foam more (like S3)
            share = lerp(C.S6_DRINK_FOAM_SHARE[0], C.S6_DRINK_FOAM_SHARE[1], self.flow)
            self.liquid += vol * (1 - share)
            self.foam += vol * share
            if random.random() < 0.5:
                self.s.particles.burst("fizz", x, self.level_y(min(1.0, self.total)) + 4, 1)
        else:                                           # onto the table: a puddle grows where it lands
            self._spill(vol, self._table_x())
        self.stream = self._stream_points(self.land_in)

    def _table_x(self):
        """Where an off-target stream hits the table top."""
        mx, my = self.bottle_mouth()
        vx, vy = self._launch()
        g = C.S6_DRINK_GRAVITY
        t = (vy + math.sqrt(max(0.0, vy * vy + 2 * g * (my - C.S6_SURFACE_Y)))) / g
        return mx + vx * t

    def _stream_points(self, into_cup):
        """Points along the falling stream; it vanishes into the cup mouth (or ends on the table)."""
        mx, my = self.bottle_mouth()
        vx, vy = self._launch()
        g = C.S6_DRINK_GRAVITY
        pts = []
        stop_y = self.mouth()[1] if into_cup else C.S6_SURFACE_Y
        for i in range(40):
            t = i * 0.012
            x, y = mx + vx * t, my + vy * t - g * t * t / 2
            if y < stop_y:
                break
            pts.append((x, y))
        return pts

    def _spill(self, vol, x):
        self.spilled += vol
        for p in self.puddles:
            if abs(p[0] - x) < 40:
                p[1] = min(C.S6_DRINK_PUDDLE_MAX, p[1] + vol * 900)
                break
        else:
            self.puddles.append([x, 14.0])
        self.drip_t -= 1
        if self.drip_t <= 0:
            self.drip_t = 4
            self.s.particles.burst("drop", x, C.S6_SURFACE_Y + 6, 3, colors=[C.S3_LIQUID_COL["cola"][:3]])

    def _settle_foam(self, dt):
        col = min(self.foam, C.S6_DRINK_FOAM_COLLAPSE * dt)
        self.foam -= col
        self.liquid += col * C.S6_DRINK_FOAM_TO_LIQUID

    def _check(self, dt):
        if self.total > 1.0:                            # it runs over the rim
            cx, cy, _ = self.mouth()
            self._spill(self.total - 1.0, cx)
            self.s.particles.burst("fizz", cx, cy, 10)
            self.foam = max(0.0, 1.0 - self.liquid)
            self.liquid = min(self.liquid, 1.0)
            self.spilled = max(self.spilled, C.S6_DRINK_SPILL_MAX + 0.01)
        if self.spilled > C.S6_DRINK_SPILL_MAX:
            self.state, self.holding = "spilled", False
            return
        if self.flow > 0 or self.holding:
            self.settle = 0.0
            return
        if self.total >= C.S6_DRINK_OK[0]:              # stopped inside the zone: wait for the foam to settle
            self.settle += dt
            if self.settle >= C.S6_DRINK_SETTLE:
                self.state = "done"
                self.pop.kick(12)

    @property
    def perfect(self):
        return self.spilled < 1e-3 and C.S6_DRINK_OK[0] <= self.total <= C.S6_DRINK_PERFECT_HI

    def stop(self):
        if self.voice:
            self.voice.base = 0.0

    # ---------------------------------------------------------------- demo bot
    def bot(self, dt, mouse):
        """Aim so the predicted landing point is the cup centre, pour to ~90%, let the foam settle."""
        if self.state != "pour":
            return
        cx, _, _ = self.mouth()
        x, _ = self.landing()                           # where the stream would land right now
        mouse[0] = self.bx + (cx - x)                   # move the bottle so that is the cup centre
        aimed = abs(x - cx) < C.S6_DRINK_BOT_AIM
        want = self.total < C.S6_DRINK_BOT_FILL and (aimed or self.flow > 0)
        if want and not self.holding:
            self.press()
        elif not want and self.holding:
            self.release()

    # ---------------------------------------------------------------- drawing
    def draw_back(self):
        """Puddles on the table (under the cup)."""
        for x, r in self.puddles:
            arcade.draw_ellipse_filled(x, C.S6_SURFACE_Y - 6, r * 2, r * 0.5, (62, 28, 18, 200))
            arcade.draw_ellipse_filled(x - r * 0.3, C.S6_SURFACE_Y - 4, r * 0.6, r * 0.12, (255, 255, 255, 70))

    def draw(self):
        self._draw_cup()
        self._draw_guide()
        self._draw_stream()
        self._draw_bottle()

    # ---------------------------------------------------------------- aiming guide
    def guide_tilt(self):
        """Which tilt the guide previews: the current one while Coke flows, otherwise the tilt where the
        Coke WILL start to come out (so you can line it up before you tip)."""
        return self.tilt if self.flow > 0 else C.S6_DRINK_FLOW_FROM + 1.0

    def predict(self, tilt):
        """Points of the stream's path for a tilt (same projectile maths as the real stream), down to the
        cup rim height; plus the landing x and whether it would go into the cup."""
        mx, my = self.bottle_mouth(tilt)
        vx, vy = self._launch(tilt, self._flow_at(tilt))
        g = C.S6_DRINK_GRAVITY
        _, rim, half = self.mouth()
        pts, t = [], 0.0
        while t < 2.0:
            y = my + vy * t - g * t * t / 2
            if y < rim:
                break
            pts.append((mx + vx * t, y))
            t += C.S6_DRINK_GUIDE_STEP
        x, _ = self.landing(tilt)
        pts.append((x, rim))
        return pts, x, abs(x - self.mouth()[0]) < half * C.S6_DRINK_MOUTH_SLACK

    def _draw_guide(self):
        """Dotted curve = where the Coke will go. Faint second curve = full tilt (it shoots further out).
        The landing marker is a green ring over the cup, or a red cross when it would spill."""
        if self.state != "pour" or self.total >= C.S6_DRINK_OK[0] + 0.02:
            return
        pulse = 0.75 + 0.25 * math.sin(self.s.time * 6)
        far, _, _ = self.predict(C.S6_DRINK_TILT_MAX)
        self._dots(far, (255, 255, 255, int(70 * pulse)), 3, phase=0.0)
        pts, x, ok = self.predict(self.guide_tilt())
        col = C.S6_DRINK_GUIDE_OK if ok else C.S6_DRINK_GUIDE_BAD
        self._dots(pts, (*col, int(230 * pulse)), 5, phase=self.s.time * 3)
        _, rim, half = self.mouth()
        if ok:
            arcade.draw_ellipse_outline(x, rim, 34, 14, (20, 16, 24), 7)
            arcade.draw_ellipse_outline(x, rim, 34, 14, col, 4)
        else:
            for dx in (-1, 1):
                arcade.draw_line(x - 14, rim - 14 * dx, x + 14, rim + 14 * dx, (20, 16, 24), 8)
                arcade.draw_line(x - 14, rim - 14 * dx, x + 14, rim + 14 * dx, col, 4)

    @staticmethod
    def _dots(pts, color, r, phase=0.0):
        """Evenly spaced dots along a polyline; `phase` slides them along so the guide 'flows'."""
        gap = C.S6_DRINK_GUIDE_GAP
        d = -(phase * gap) % gap
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            while d <= seg:
                u = d / seg if seg else 0
                arcade.draw_circle_filled(ax + (bx - ax) * u, ay + (by - ay) * u, r + 2, (20, 16, 24, color[3]))
                arcade.draw_circle_filled(ax + (bx - ax) * u, ay + (by - ay) * u, r, color)
                d += gap
            d -= seg

    def _P(self, lx, ly):
        sq = self.pop.value * 0.01
        return self.cup_x + lx * self.k * (1 - sq), self.cup_cy + ly * self.k * (1 + sq)

    def _draw_cup(self):
        """The S3 cup with the Coke showing through the paper: liquid + foam polygons that hug the cup
        outline, a sloshing surface and bubbles; the printed full opening is covered until it is full."""
        P, prof = self._P, self.prof
        sq = self.pop.value * 0.01
        arcade.draw_ellipse_filled(self.cup_x, self.cup_bottom + 4, self.cup_w * 1.1, 22, (0, 0, 0, 60))
        arcade.draw_texture_rect(tex("cup_cola"), arcade.XYWH(self.cup_x, self.cup_cy, self.cup_w * (1 - sq), self.cup_h * (1 + sq)))
        self._draw_mouth()
        for lv, mark in ((C.S6_DRINK_OK[0], (90, 215, 120)), (C.S6_DRINK_PERFECT_HI, (255, 205, 60))):
            ly = lerp(prof["y_bot"], prof["y_top"], lv)             # fill lines on both rims (the target zone)
            l, r = cup_edges(prof, ly)
            for x0, x1 in ((l - 18, l - 2), (r + 2, r + 18)):
                a, b = P(x0, ly), P(x1, ly)
                arcade.draw_line(*a, *b, (20, 16, 24), 8)
                arcade.draw_line(*a, *b, mark, 5)
        liq, tot = min(1.0, self.liquid), min(1.0, self.total)
        wob = 4.0 * (1.0 if self.flow > 0 else 0.25)
        if self.foam > 0.004:
            self._fill(liq, tot, (*C.S3_FOAM_COL["cola"], 225), wob)
        if liq > 0.004:
            self._fill(0.0, liq, (*C.S3_LIQUID_COL["cola"][:3], C.S3_CUP_LIQUID_ALPHA["cola"]), wob)
            yl = lerp(prof["y_bot"], prof["y_top"], liq)
            for fx, fy, fs in self.seed[:8]:                        # bubbles rising through the Coke
                u = (self.s.time * (0.35 + 0.25 * fs) + fy) % 1.0
                by = lerp(prof["y_bot"] + 8, yl - 6, u)
                l, r = cup_edges(prof, by)
                arcade.draw_circle_outline(*P(lerp(l + 8, r - 8, (fx + 1) / 2), by), 2 + 2 * fs, (255, 255, 255, 150), 2, num_segments=8)
            l, r = cup_edges(prof, yl)
            pts = [P(lerp(l, r, j / 8), yl + math.sin(self.s.time * 9 + j) * wob * (1 if 0 < j < 8 else 0)) for j in range(9)]
            arcade.draw_line_strip(pts, (255, 255, 255, 210), 3)

    def _fill(self, lo, hi, color, wob):
        prof, P = self.prof, self._P
        y0, y1 = lerp(prof["y_bot"], prof["y_top"], lo), lerp(prof["y_bot"], prof["y_top"], hi)
        ys = [y0] + [y for (y, _, _) in prof["edges"] if y0 < y < y1] + [y1]
        left = [P(cup_edges(prof, y)[0], y) for y in ys]
        right = [P(cup_edges(prof, y)[1], y) for y in reversed(ys)]
        l1, r1 = cup_edges(prof, y1)
        top = [P(lerp(l1, r1, j / 6), y1 + math.sin(self.s.time * 9 + j) * wob) for j in range(1, 6)]
        arcade.draw_polygon_filled(left + top + right, color)

    def _draw_mouth(self):
        """Empty inner wall over the printed (full) opening; the Coke's own surface shows when nearly full."""
        mx, my, ma, mb = self.prof["mouth"]
        cx, cy = self._P(mx, my)
        k = self.k
        arcade.draw_ellipse_filled(cx, cy, ma * 2 * k, mb * 2 * k, (226, 228, 234))
        arcade.draw_ellipse_filled(cx, cy + mb * 0.35 * k, ma * 1.7 * k, mb * k, (196, 198, 208))
        full = clamp((self.total - 0.86) / 0.12)
        if full > 0:
            fc = C.S3_FOAM_COL["cola"] if self.foam > 0.05 else C.S3_LIQUID_COL["cola"][:3]
            arcade.draw_ellipse_filled(cx, cy, ma * 2 * k * (0.75 + 0.25 * full), mb * 2 * k * (0.75 + 0.25 * full), (*fc, int(255 * full)))

    def _draw_stream(self):
        if len(self.stream) < 2:
            return
        w = 5 + 7 * self.flow
        jig = [(x + math.sin(self.s.time * 40 + i) * 1.2, y) for i, (x, y) in enumerate(self.stream)]
        arcade.draw_line_strip(jig, (62, 28, 18, 240), w)
        arcade.draw_line_strip([(x - w * 0.2, y) for x, y in jig], (150, 80, 50, 160), max(2, w * 0.3))   # shine

    def _draw_bottle(self):
        """The bottle tips about its neck; Sean's arm comes down from above and holds it by the middle."""
        bx, by = self.bottle_c()
        arcade.draw_texture_rect(self.bottle, arcade.XYWH(bx, by, self.bw, self.bh), angle=-self.tilt)
        ht = tex("hand_bottle")
        s = C.S6_HAND_SCALE
        arcade.draw_texture_rect(ht, arcade.XYWH(bx, by + ht.height * s / 2 - C.S6_DRINK_GRIP_DY, ht.width * s, ht.height * s))
