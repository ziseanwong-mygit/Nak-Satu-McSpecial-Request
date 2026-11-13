"""The three S3 stations. Each is a small class: update(dt, mouse) / draw() / press / release.

The scene owns the mouse. Stations never read the OS mouse, they get a `Mouse` snapshot, so the
demo bot (kitchen_bot.py) can drive exactly the same code path a player does.

Skill mechanics (docs/12 section 4, S3):
  Fryer    drag the basket into the oil (it latches), SHAKE it (mouse wiggle) so the fries do not
           clump, lift it while the gauge is golden. Overcook = smoke, then a mistake.
  Griddle  four patties, each has TWO sides. FLICK a patty upward to flip it (a toss with a spin),
           CLICK it when both sides are done. Too weak = nudge, too hard = it leaves the griddle.
  Soda     HOLD to pour, move the mouse sideways to TILT the cup: the right tilt makes little
           foam; foam takes room in the cup. Stop at the line, overflow spills.
"""
import math
import random
import arcade
from .. import config as C
from ..core.assets import get_assets
from ..core.draw import outlined_rounded_rect, rounded_rect
from ..core.tween import Spring, Value, clamp, lerp, smoothstep


# ---------------------------------------------------------------- shared helpers
class Mouse:
    """What the stations know about the pointer (world coordinates, y up)."""
    def __init__(self):
        self.x = self.y = 0.0
        self.down = False
        self.hist = []          # (time, x, y) of the last ~0.2 s, one sample per frame

    def record(self, t):
        self.hist.append((t, self.x, self.y))
        while self.hist and t - self.hist[0][0] > 0.25:
            self.hist.pop(0)

    def flick(self, window, since=0.0):
        """Fastest frame-to-frame cursor speed (px/s) in the last `window` s (only samples after `since`,
        i.e. after the button went down) and its direction as a unit vector."""
        best, dirx, diry = 0.0, 0.0, 0.0
        pts = [h for h in self.hist if self.hist[-1][0] - h[0] <= window and h[0] >= since]
        for a, b in zip(pts, pts[1:]):
            dt = b[0] - a[0]
            if dt <= 0:
                continue
            dx, dy = b[1] - a[1], b[2] - a[2]
            sp = math.hypot(dx, dy) / dt
            if sp > best:
                best, dirx, diry = sp, dx / max(1e-6, math.hypot(dx, dy)), dy / max(1e-6, math.hypot(dx, dy))
        return best, dirx, diry


def tex(asset_id):
    return get_assets().texture(asset_id)


def draw_tex(asset_id, x, y, scale=1.0, angle=0.0, a=255, sx=1.0, sy=1.0, color=None):
    """Draw texture `asset_id` centred at (x, y); sx/sy squash it (used for flips and squash/stretch)."""
    t = tex(asset_id)
    kw = {"angle": angle, "alpha": int(max(0, min(255, a)))}
    if color is not None:
        kw["color"] = arcade.types.Color(*color[:3], 255)
    arcade.draw_texture_rect(t, arcade.XYWH(x, y, t.width * scale * sx, t.height * scale * sy), **kw)


def rot(px, py, cx, cy, deg):
    """Rotate local point (px, py) by deg about the origin, then move to (cx, cy)."""
    a = math.radians(deg)
    return cx + px * math.cos(a) - py * math.sin(a), cy + px * math.sin(a) + py * math.cos(a)


def draw_gauge(text, cx, cy, w, h, value, zones, active=True, label=None, label_size=16):
    """Horizontal gauge. zones = [(lo, hi, colour)]. A marker shows `value` (0..1)."""
    left = cx - w / 2
    outlined_rounded_rect(cx, cy, w, h, 8, (40, 36, 48), (20, 16, 24), 4)
    for lo, hi, col in zones:
        c = col if active else tuple(int(v * 0.45) for v in col)
        arcade.draw_lbwh_rectangle_filled(left + w * lo, cy - h / 2 + 2, w * (hi - lo), h - 4, c)
    mx = left + w * clamp(value)
    arcade.draw_triangle_filled(mx - 9, cy + h / 2 + 14, mx + 9, cy + h / 2 + 14, mx, cy + h / 2 + 1, (255, 255, 255))
    arcade.draw_triangle_filled(mx - 9, cy - h / 2 - 14, mx + 9, cy - h / 2 - 14, mx, cy - h / 2 - 1, (255, 255, 255))
    arcade.draw_line(mx, cy - h / 2, mx, cy + h / 2, (255, 255, 255), 3)
    if label:
        text.draw("g_" + label, label, left, cy + h / 2 + 18, label_size, (255, 255, 255), bold=True, font_name=C.FONT)


def hint(text, label, x, y, scene, size=22, color=(255, 255, 255)):
    """Bobbing hint text with a dark pill behind it (onboarding for the first use of a skill)."""
    bob = math.sin(scene.time * 6) * 5
    w = len(label) * size * 0.56 + 30
    x = clamp(x, w / 2 + 16, C.W - w / 2 - 16)
    rounded_rect(x, y + bob, w, size + 18, 14, (20, 14, 26, 215))
    text.draw("h_" + label, label, x, y + bob - size * 0.38, size, color, anchor_x="center", bold=True, font_name=C.FONT)


# ================================================================ FRYER
_raw_fries_tex = None


def raw_fries_texture():
    """Pale 'raw' fries: the golden pile blended toward cream in code, so raw -> golden -> burnt
    are three layers of the SAME layout that cross-fade by doneness."""
    global _raw_fries_tex
    if _raw_fries_tex is None:
        from PIL import Image
        path = get_assets()._index.get("fries_golden")
        if path is None:
            _raw_fries_tex = tex("fries_golden")
        else:
            img = Image.open(path).convert("RGBA")
            cream = Image.new("RGBA", img.size, (250, 238, 196, 255))
            raw = Image.blend(img, cream, 0.62)
            raw.putalpha(img.getchannel("A"))
            _raw_fries_tex = arcade.Texture(raw, hash="p3_fries_raw")
    return _raw_fries_tex


class Fryer:
    """Front-view basket that really sits in the left vat.
    CLICK the basket: it drops into the oil / lifts out. HOLD + WIGGLE it: shakes the fries loose.
    Lift while the gauge is golden = done."""
    name = "fryer"

    def __init__(self, scene):
        self.s = scene
        sc = C.S3_STATION_SCALE["fryer"]
        t = tex("fryer_empty")
        self.cx, self.base = C.S3_STATION_X["fryer"], C.S3_STATION_BASE_Y
        self.w, self.h = t.width * sc, t.height * sc
        self.scale = sc
        self.vat_x = self.cx - self.w / 2 + C.S3_FRYER_VAT[0] * self.w
        self.oil_y = self.base + self.h * (1 - C.S3_FRYER_VAT[1])
        self.bw, self.bh = C.S3_BASKET_W, C.S3_BASKET_H
        self.y_rest = self.oil_y + C.S3_BASKET_LIFT
        self.y_oil = self.oil_y - self.bh / 2 + C.S3_BASKET_RIM_ABOVE
        self.bx, self.by = self.vat_x, self.y_rest
        self.state = "rest"             # rest | oil  (held is a flag on top)
        self.held = False
        self.was_in_oil = False
        self.moved = False
        self.loaded = False
        self.fill = Value(0.0)          # 0..1 how heaped the basket is (fries pour in on reload)
        self.done = 0.0
        self.stick = 0.0
        self.reload_t = C.S3_RELOAD_DELAY * 0.4
        self.grab_dy = self.grab_x = self.press_x = self.press_y = 0.0
        self.shake_sign = 0
        self.prev_mx = 0.0
        self.pop = Spring(0.0, 0.0, 260, 11)
        self.used_once = False
        self.drops = []                 # falling raw fries while the basket loads: [x, y, vy, rot]
        self.ripple = 0.0
        self.bubbles = scene.particles.emitter("bubble", self.vat_x, self.oil_y - 14, 2.5, spread=(self.bw * 0.5, 6))
        self.smoke = scene.particles.emitter("smoke", self.vat_x, self.oil_y + 40, 0.0, spread=(50, 5), colors=[(215, 215, 220)])
        self.sizzle = scene.particles.emitter("spark", self.vat_x, self.oil_y, 0.0, spread=(self.bw * 0.5, 3), speed=(60, 160), life=(0.15, 0.35))
        self.voice = scene.audio.loop("food_frying_sound", "sfx", 0.0)

    @property
    def in_oil(self):
        return self.by < self.oil_y + 24

    def basket_hit(self, x, y):
        return abs(x - self.bx) <= self.bw / 2 + 26 and self.by - self.bh / 2 - 12 <= y <= self.by + self.bh / 2 + C.S3_HANDLE_H + 10

    # ---- input ----
    def press(self, m):
        if self.loaded and self.basket_hit(m.x, m.y):
            self.held, self.was_in_oil, self.moved = True, self.state == "oil", False
            self.grab_dy, self.grab_x = self.by - m.y, m.x
            self.press_x, self.press_y = m.x, m.y
            self.prev_mx, self.shake_sign = m.x, 0
            self.pop.kick(-3)
            self.s.audio.sfx("thunk_grab", 0.5, speed=1.6)
            return True
        return False

    def release(self, m):
        if not self.held:
            return
        self.held = False
        if not self.moved:                       # a plain CLICK toggles: rest -> oil, oil -> lifted
            latch = self.state == "rest"
        else:                                    # a drag: wherever you let go decides
            latch = self.by < (self.y_rest + self.y_oil) / 2
        if latch:
            if self.state != "oil":
                self.s.audio.sfx("splash_oil", 0.8)
                self.s.particles.burst("grease", self.bx, self.oil_y, 12)
                self.s.rig.shake(0.18)
                self.pop.kick(-5)
                self.ripple = 1.0
            self.state = "oil"
            self.used_once = True
        else:
            self.state = "rest"
            if self.was_in_oil:
                self.lifted()

    # ---- cooking result ----
    def lifted(self):
        lo, hi = C.S3_FRY_GOLD
        d = self.done
        self.s.particles.burst("steam", self.bx, self.oil_y + 30, 8)
        if d < lo:
            self.s.floater("NOT GOLDEN YET!", self.bx, self.y_rest + 130, (140, 190, 255))
            self.s.audio.sfx("fail_soft", 0.5)
            self.pop.kick(5)
        elif d <= hi:
            mid = (lo + hi) / 2
            self.finish(abs(d - mid) <= C.S3_FRY_PERFECT_HALF and self.stick < 0.8)
        else:
            self.burn("Soggy, burnt fries!")

    def finish(self, perfect):
        for i in range(C.S3_FRY_PORTIONS):
            self.s.tweens.after(0.18 * i, lambda p=perfect: self.s.fly_item("fries", self.bx, self.y_rest + 20, p))
        self.s.station_success(self.bx, self.y_rest + 130, perfect, "GOLDEN!")
        self.loaded, self.done, self.stick, self.reload_t = False, 0.0, 0.0, 0.0
        self.fill.v = 0.0

    def burn(self, reason):
        self.s.particles.burst("smoke", self.bx, self.oil_y + 60, 22, colors=[(30, 30, 34)])
        self.s.particles.burst("flame", self.bx, self.oil_y + 30, 12)
        self.s.mistake(reason, self.bx, self.y_rest + 130)
        self.loaded, self.done, self.stick, self.reload_t, self.state, self.held = False, 0.0, 0.0, 0.0, "rest", False
        self.fill.v = 0.0

    def reload(self):
        """Fresh raw fries pour into the empty basket (visible, so the player sees where they come from)."""
        self.loaded, self.done, self.stick = True, 0.0, 0.0
        self.fill.v = 0.0
        self.s.tweens.to(self.fill, "v", 1.0, 0.8, "out_cubic")
        for i in range(14):
            self.drops.append([self.bx + random.uniform(-self.bw * 0.4, self.bw * 0.4), self.y_rest + 260 + i * 38,
                               0.0, random.uniform(0, 360)])
        self.s.audio.sfx("pop_basket", 0.6)

    # ---- per frame ----
    def update(self, dt, m):
        play = dt > 0
        rd = self.s.dt_real
        self.pop.update(rd)
        self.ripple = max(0.0, self.ripple - rd * 1.5)
        if self.held:
            if math.hypot(m.x - self.press_x, m.y - self.press_y) > C.S3_CLICK_DRAG_PX:
                self.moved = True
            if self.moved:                              # follow the hand only once it is a drag
                ty = clamp(m.y + self.grab_dy, self.y_oil, self.y_rest)
                tx = self.vat_x + clamp((m.x - self.grab_x) * 0.7, -48, 48)
                k = min(1.0, rd * 20)
                self.by += (ty - self.by) * k
                self.bx += (tx - self.bx) * k
        else:
            ty = self.y_oil if self.state == "oil" else self.y_rest
            k = min(1.0, rd * 9)
            self.by += (ty - self.by) * k
            self.bx += (self.vat_x - self.bx) * k
        for d in self.drops:                            # falling raw fries
            d[2] -= 1500 * rd
            d[1] += d[2] * rd
            d[3] += 300 * rd
        self.drops = [d for d in self.drops if d[1] > self.by + 8]
        if self.state == "rest" and not self.loaded and play:
            self.reload_t += dt
            if self.reload_t >= C.S3_RELOAD_DELAY and self.s.want("fries", 0):
                self.reload()

        cooking = self.loaded and self.in_oil
        if cooking and play:
            rate = 1.0 / C.S3_FRY_SECONDS * (C.S3_CLUMP_SLOWDOWN if self.stick >= 1.0 else 1.0)
            self.done += rate * dt
            self.stick = min(1.0, self.stick + dt / C.S3_STICK_SECONDS)
            if self.held and self.moved:                # SHAKE: sideways direction reversals
                vx = (m.x - self.prev_mx) / max(dt, 1e-3)
                if abs(vx) > C.S3_SHAKE_MIN_SPEED:
                    sgn = 1 if vx > 0 else -1
                    if sgn != self.shake_sign:
                        self.shake_sign = sgn
                        self.stick = max(0.0, self.stick - C.S3_SHAKE_POWER)
                        self.s.particles.burst("grease", self.bx, self.oil_y + 6, 3)
            if self.done >= 1.0:
                self.burn("Burnt fries!")
        self.prev_mx = m.x

        d = self.done if cooking else 0.0
        self.bubbles.rate = 2.5 + 38.0 * d if cooking else 2.5
        self.bubbles.x = self.bx
        self.sizzle.x = self.bx
        self.sizzle.rate = (6 + 30 * d) if cooking else 0.0      # oil spits while frying
        if d > C.S3_FRY_GOLD[1]:
            self.smoke.overrides["colors"] = [(34, 34, 38)]
            self.smoke.rate = 14 + (d - C.S3_FRY_GOLD[1]) * 120
        elif d > C.S3_FRY_GOLD[0]:
            self.smoke.overrides["colors"] = [(215, 215, 220)]
            self.smoke.rate = 5.0
        else:
            self.smoke.rate = 0.0
        if self.voice:
            self.voice.base = (0.2 + 0.6 * d) if cooking else 0.0

    # ---- draw ----
    def draw(self):
        s = self.s
        draw_tex("fryer_empty", self.cx, self.base + self.h / 2, self.scale)
        for i, vx in enumerate((self.vat_x, self.cx - self.w / 2 + 0.70 * self.w)):     # oil shimmer on both vats
            for k in range(3):
                ph = s.time * 1.3 + i * 2 + k * 1.7
                arcade.draw_ellipse_filled(vx - 30 + k * 30 + math.sin(ph) * 8, self.oil_y - 40 - k * 12, 26, 6,
                                           (255, 235, 150, int(55 + 40 * math.sin(ph * 1.4))))
        self._draw_basket()
        zones = [(0, C.S3_FRY_GOLD[0], C.S3_COL_RAW), (*C.S3_FRY_GOLD, C.S3_COL_GOOD), (C.S3_FRY_GOLD[1], 1.0, C.S3_COL_BURNT)]
        draw_gauge(s.text, self.cx, C.S3_GAUGE_Y, C.S3_GAUGE_W, C.S3_GAUGE_H, self.done, zones,
                   active=self.loaded and self.in_oil, label="FRYER")
        for lab, f in (("RAW", 0.3), ("GOLDEN", sum(C.S3_FRY_GOLD) / 2), ("BURNT", 0.93)):
            s.text.draw("fz_" + lab, lab, self.cx - C.S3_GAUGE_W / 2 + C.S3_GAUGE_W * f, C.S3_GAUGE_Y - 8, 11, (20, 16, 24),
                        anchor_x="center", bold=True, font_name=C.FONT)
        s.text.draw("fr_stock", f"ready x{s.stock['fries']}", self.cx + C.S3_GAUGE_W / 2, C.S3_GAUGE_Y + 36, 16,
                    (255, 255, 255), anchor_x="right", bold=True, font_name=C.FONT)
        self._draw_hints()

    def _draw_hints(self):
        s = self.s
        if not self.loaded or self.held:
            return
        hx, hy = self.bx, self.y_rest + C.S3_HANDLE_H + 70
        lo, hi = C.S3_FRY_GOLD
        if self.state == "rest":
            if not self.used_once or True:
                hint(s.text, "CLICK the basket to lower it into the oil", hx + 70, hy, s, 20)
        elif self.done < lo:
            txt = "SHAKE it: HOLD the basket + wiggle the mouse" if self.stick > 0.45 else "frying...  wait for GOLDEN"
            hint(s.text, txt, hx + 70, hy, s, 20, (255, 220, 120) if self.stick > 0.45 else (255, 255, 255))
        elif self.done <= hi:
            ax = self.bx
            ay = self.by + self.bh / 2 + C.S3_HANDLE_H + 36 + 10 * math.sin(s.time * 9)
            arcade.draw_triangle_filled(ax - 18, ay, ax + 18, ay, ax, ay + 28, (120, 255, 150))      # bouncing up arrow
            hint(s.text, "GOLDEN!  CLICK the basket to LIFT it out", hx + 70, hy, s, 22, (140, 255, 150))
        else:
            hint(s.text, "TOO LONG!  LIFT it now!", hx + 70, hy, s, 22, (255, 120, 110))

    def _draw_basket(self):
        """Front view: pile of fries (raw/golden/burnt cross-fade), wire-mesh front, rim, bail handle.
        When sunk the oil tints everything below the surface and a ripple rings the rim."""
        s = self.s
        sq = self.pop.value * 0.05
        shaking = self.loaded and self.in_oil and self.stick > 0.7
        x = self.bx + (math.sin(s.time * 60) * 3 if shaking else 0)
        y = self.by
        bw, bh = self.bw * (1 - sq), self.bh * (1 + sq)
        tilt = clamp((self.bx - self.vat_x) / 48, -1, 1) * 5 if self.held else 0
        top = y + bh / 2

        def P(px, py):
            return rot(px, py, x, y, tilt)

        if self.loaded:                                    # the pile first, mesh in front of it
            fill = clamp(self.fill.v)
            d = self.done
            pw = bw * 1.08
            gold = smoothstep((d - 0.25) / 0.40)
            burnt = smoothstep((d - C.S3_FRY_GOLD[1] + 0.02) / 0.14)
            px, py = P(0, bh * 0.28 * fill)
            sc = pw / tex("fries_golden").width * (0.35 + 0.65 * fill)
            raw_t = raw_fries_texture()
            arcade.draw_texture_rect(raw_t, arcade.XYWH(px, py, raw_t.width * sc, raw_t.height * sc), angle=tilt, alpha=255)
            draw_tex("fries_golden", px, py, sc, tilt, 255 * gold)
            draw_tex("fries_burnt", px, py, sc, tilt, 255 * burnt)
        # mesh body: dark translucent box + silver grid
        body = [P(-bw / 2, bh / 2), P(bw / 2, bh / 2), P(bw * 0.42, -bh / 2), P(-bw * 0.42, -bh / 2)]
        arcade.draw_polygon_filled(body, (50, 52, 60, 120 if self.loaded else 170))
        for k in range(1, 8):
            f = k / 8
            a, b = P(-bw / 2 + bw * f, bh / 2), P(-bw * 0.42 + bw * 0.84 * f, -bh / 2)
            arcade.draw_line(a[0], a[1], b[0], b[1], (190, 196, 208, 190), 2)
        for k in range(1, 4):
            f = k / 4
            a, b = P(-bw / 2 + bw * 0.08 * f, bh / 2 - bh * f), P(bw / 2 - bw * 0.08 * f, bh / 2 - bh * f)
            arcade.draw_line(a[0], a[1], b[0], b[1], (190, 196, 208, 190), 2)
        arcade.draw_polygon_outline(body, (20, 16, 24), 4)
        rim = [P(-bw / 2 - 6, top), P(bw / 2 + 6, top), P(bw / 2 + 6, top - 12), P(-bw / 2 - 6, top - 12)]
        arcade.draw_polygon_filled(rim, (165, 170, 182))
        arcade.draw_polygon_outline(rim, (20, 16, 24), 3)
        # bail handle: an arch over the basket with a grip on top (this is what you grab / what pokes out of the oil)
        hh = C.S3_HANDLE_H
        arch = [P(-bw / 2, top - 6)] + [P(math.cos(math.pi * (1 - i / 12)) * bw / 2, top - 6 + math.sin(math.pi * (1 - i / 12)) * hh)
                                          for i in range(1, 12)] + [P(bw / 2, top - 6)]
        arcade.draw_line_strip(arch, (20, 16, 24), 9)
        arcade.draw_line_strip(arch, (80, 84, 96), 4)
        gx, gy = P(0, top - 6 + hh)
        arcade.draw_lbwh_rectangle_filled(gx - 26, gy - 8, 52, 16, (30, 26, 36))
        arcade.draw_lbwh_rectangle_filled(gx - 22, gy - 4, 44, 5, (120, 126, 140))
        if self.loaded and self.state == "oil" and C.S3_FRY_GOLD[0] <= self.done <= C.S3_FRY_GOLD[1] and not self.held:
            glow = 0.5 + 0.5 * math.sin(s.time * 9)
            arcade.draw_circle_outline(gx, gy, 34 + 5 * glow, (120, 255, 150, int(160 + 90 * glow)), 5)
        # oil over the submerged part of the basket + a ripple ring at the surface
        if self.in_oil:
            sub_top = self.oil_y
            lowest = y - bh / 2
            if sub_top > lowest:
                arcade.draw_lbwh_rectangle_filled(x - bw * 0.5, lowest, bw, sub_top - lowest, (225, 140, 20, 110))
            rp = self.ripple
            arcade.draw_ellipse_outline(x, self.oil_y, bw * (1.0 + 0.7 * (1 - rp)), 16 + 10 * (1 - rp),
                                        (255, 235, 160, int(70 + 140 * rp)), 3)
            for k in range(7):   # foamy bubbles hugging the basket at the surface
                bx = x - bw / 2 + bw * (k + 0.5) / 7 + math.sin(s.time * 5 + k) * 3
                r = 3 + 2.5 * abs(math.sin(s.time * 6 + k * 1.7)) * (0.4 + self.done)
                arcade.draw_circle_filled(bx, self.oil_y + 2, r, (255, 245, 200, 200))
        for d in self.drops:                               # fries pouring in on reload
            draw_tex("fry_single", d[0], d[1], 0.13, d[3])


# ================================================================ GRIDDLE
class Patty:
    def __init__(self, slot, drop_in=True):
        self.slot = slot
        self.s = [0.0, 0.0]         # cooked amount of each side
        self.down = 0               # which side touches the griddle
        self.flips = 0
        self.mode = "cook"          # cook | toss | fall | charred
        self.t = 0.0
        self.dy = 140.0 if drop_in else 0.0     # drops in from above
        self.vy = 0.0
        self.wob = Spring(0.0, 0.0, 300, 10)
        self.vx = 0.0
        self.spin = 0.0
        self.x_off = 0.0
        self.y_fall = 0.0

    @property
    def lo(self): return min(self.s)
    @property
    def hi(self): return max(self.s)

    @property
    def verdict(self):
        if self.hi >= C.S3_GRILL_BURNT:
            return "burnt"
        return "cooked" if self.lo >= C.S3_GRILL_COOKED_MIN else "raw"

    @property
    def vis(self):          # what the patty looks like: blend of both sides, the hotter side counts more
        return 0.6 * self.hi + 0.4 * self.lo


class Griddle:
    name = "griddle"

    def __init__(self, scene):
        self.s = scene
        sc = C.S3_STATION_SCALE["griddle"]
        t = tex("griddle")
        self.cx, self.base = C.S3_STATION_X["griddle"], C.S3_STATION_BASE_Y
        self.w, self.h, self.scale = t.width * sc, t.height * sc, sc
        row_y = self.base + self.h * (1 - C.S3_GRIDDLE_ROW_Y)
        left = self.cx - self.w / 2
        self.slots = [(left + f * self.w, row_y) for f in C.S3_GRIDDLE_SLOT_X]
        self.patties = [None] * 4
        self.refill = [C.S3_PATTY_REFILL_DELAY * 0.3 + 0.25 * i for i in range(4)]
        self.drag = None                    # {patty, x0, y0}
        self.swing = None                   # spatula swing animation
        self.smokes = [scene.particles.emitter("smoke", x, y + 20, 0.0, spread=(30, 4), colors=[(205, 205, 210)])
                       for x, y in self.slots]
        self.steam = scene.particles.emitter("steam", self.cx, self.base + self.h * 0.7, 3.0, spread=(self.w * 0.4, 6))
        self.voice = scene.audio.loop("food_sizzling_sound", "sfx", 0.0)
        self.used_flip = False
        self.has_spatula = False                  # the player must PICK UP the spatula to work the patties
        self.nag = 0.0
        self.sp_rest = (self.cx + self.w / 2 + 62, self.base + 130)

    def in_progress(self):
        return sum(1 for p in self.patties if p and p.mode in ("cook", "toss"))

    def patty_pos(self, i):
        p = self.patties[i]
        x, y = self.slots[i]
        return x + (p.x_off if p else 0), y + (p.dy if p else 0)

    # ---- input ----
    def press(self, m):
        near_spatula = math.hypot(m.x - self.sp_rest[0], m.y - self.sp_rest[1]) <= C.S3_SPATULA_PICK_R
        if near_spatula:                                  # click the spatula: pick it up / hang it back
            self.has_spatula = not self.has_spatula
            self.drag = None
            self.s.audio.sfx("thunk_grab", 0.6, speed=1.3)
            self.s.floater("spatula in hand" if self.has_spatula else "spatula back", *self.sp_rest, (255, 255, 255))
            return True
        for i, p in enumerate(self.patties):
            if p and p.mode == "cook":
                x, y = self.slots[i]
                if math.hypot(m.x - x, m.y - y) <= C.S3_PATTY_PICK_R:
                    if not self.has_spatula:              # bare hands: the spatula nags you instead
                        self.nag = 1.0
                        self.s.floater("pick up the SPATULA first!", x, y + 90, (255, 220, 120))
                        self.s.audio.sfx("fail_soft", 0.4)
                        return True
                    self.drag = dict(i=i, x0=m.x, y0=m.y, t0=self.s.time)
                    return True
        return False

    def drop_spatula(self):
        """Hands are needed at another station: the spatula goes back on its hook."""
        if self.has_spatula:
            self.has_spatula, self.drag = False, None
            self.s.floater("spatula back", *self.sp_rest, (255, 255, 255))

    def release(self, m):
        d, self.drag = self.drag, None
        if not d:
            return
        p = self.patties[d["i"]]
        if p is None or p.mode != "cook":
            return
        dist = math.hypot(m.x - d["x0"], m.y - d["y0"])
        speed, ux, uy = m.flick(C.S3_FLICK_WINDOW, d["t0"])
        x, y = self.slots[d["i"]]
        if dist < C.S3_CLICK_DRAG_PX and speed < C.S3_FLICK_MIN:
            self.collect(d["i"])
        elif speed >= C.S3_FLICK_MIN and uy > 0.5:
            if speed <= C.S3_FLICK_MAX:
                self.flip(p, x, y, speed)
            else:
                self.launch(p, x, y, ux)
        else:                                   # a lazy nudge: the patty wobbles but nothing happens
            p.wob.kick(6)
            self.s.floater("flick UP, quickly!", x, y + 80, (255, 255, 255))

    # ---- actions ----
    def flip(self, p, x, y, speed):
        p.mode, p.t = "toss", 0.0
        p.down = 1 - p.down
        p.flips += 1
        self.used_flip = True
        self.swing = dict(t=0.0, x=x, y=y)
        self.s.audio.sfx("whoosh_flick", 0.8, speed=1.2)
        self.s.particles.burst("spark", x, y, 8)

    def launch(self, p, x, y, ux):
        """Flicked far too hard: the patty flies off the griddle and hits the floor."""
        p.mode = "fall"
        p.vx, p.vy = ux * 300 + random.uniform(-160, 160), 820
        p.y_fall = 0.0
        self.swing = dict(t=0.0, x=x, y=y)
        self.s.audio.sfx("whoosh_flick", 1.0, speed=0.8)

    def collect(self, i):
        p = self.patties[i]
        x, y = self.slots[i]
        v = p.verdict
        if v == "raw":
            p.wob.kick(8)
            self.s.floater("too raw!", x, y + 80, (140, 190, 255))
            self.s.audio.sfx("fail_soft", 0.5)
            return
        self.patties[i] = None
        self.refill[i] = 0.0
        self.swing = dict(t=0.0, x=x, y=y)
        if v == "burnt":
            self.s.particles.burst("smoke", x, y + 20, 14, colors=[(30, 30, 34)])
            self.s.mistake("Burnt patty!", x, y + 90)
        else:
            perfect = (C.S3_GRILL_PERFECT[0] <= p.lo and p.hi <= C.S3_GRILL_PERFECT[1])
            self.s.fly_item("patty", x, y + 10, perfect)
            self.s.station_success(x, y + 70, perfect, "SIZZLING!")

    # ---- per frame ----
    def update(self, dt, m):
        play = dt > 0
        self.nag = max(0.0, self.nag - self.s.dt_real * 1.2)
        down_vis = []
        for i, p in enumerate(self.patties):
            x, y = self.slots[i]
            sm = self.smokes[i]
            sm.x = x
            if p is None:
                sm.rate = 0.0
                if play:
                    self.refill[i] += dt
                    if self.refill[i] >= C.S3_PATTY_REFILL_DELAY and self.s.want("patty", self.in_progress()):
                        self.patties[i] = Patty(i)
                        self.refill[i] = 0.0
                continue
            p.wob.update(self.s.dt_real)
            if p.mode == "cook":
                p.dy = max(0.0, p.dy - 900 * self.s.dt_real) if p.dy > 0 else 0.0
                if p.dy == 0.0 and p.vy < 0:     # landed
                    pass
                if play and p.dy == 0.0:
                    p.s[p.down] += dt / C.S3_GRILL_SECONDS
                    if p.hi >= 1.0:
                        self.char(i)
                        continue
                down_vis.append(p.vis)
            elif p.mode == "toss":
                p.t += dt
                u = clamp(p.t / C.S3_TOSS_TIME)
                p.dy = 4 * C.S3_TOSS_HEIGHT * u * (1 - u)
                if u >= 1.0:                     # landed flat: squash + sizzle burst
                    p.mode, p.dy = "cook", 0.0
                    p.wob.kick(-9)
                    self.s.particles.burst("spark", x, y, 6)
                    self.s.particles.burst("steam", x, y + 10, 5)
                    self.s.audio.sfx("thunk_patty", 0.7)
                    self.s.hit_stop(C.S3_HITSTOP_PERFECT)
            elif p.mode == "fall":
                p.vy -= 1500 * dt
                p.x_off += p.vx * dt
                p.dy += p.vy * dt
                p.spin += 540 * dt
                if y + p.dy < -60:               # hit the floor
                    self.patties[i] = None
                    self.refill[i] = 0.0
                    self.s.particles.burst("dust", min(max(x + p.x_off, 60), C.W - 60), 20, 14)
                    self.s.audio.sfx("thunk_patty", 0.8, speed=0.7)
                    self.s.mistake("Dropped the patty!", x, 140)
                    continue
            elif p.mode == "charred":
                p.t += dt
                if p.t > 1.4:
                    self.patties[i] = None
                    self.refill[i] = 0.0
                    continue
            # smoke follows doneness: light grey while cooking, dark + dense when overdone
            if p.mode in ("cook", "toss"):
                if p.hi >= C.S3_GRILL_BURNT:
                    sm.overrides["colors"] = [(34, 34, 38)]
                    sm.rate = 12 + (p.hi - C.S3_GRILL_BURNT) * 140
                elif p.hi > 0.5:
                    sm.overrides["colors"] = [(205, 205, 210)]
                    sm.rate = 4.0
                else:
                    sm.rate = 0.0
            elif p.mode == "charred":
                sm.rate = 30
        if self.swing:
            self.swing["t"] += self.s.dt_real
            if self.swing["t"] > 0.3:
                self.swing = None
        v = max(down_vis) if down_vis else 0.0
        if self.voice:
            self.voice.base = (0.15 + 0.65 * v) if down_vis else 0.0

    def char(self, i):
        """A side reached 1.0: flare-up, the patty is charred and counts as a mistake."""
        p = self.patties[i]
        x, y = self.slots[i]
        p.mode, p.t = "charred", 0.0
        self.s.particles.burst("flame", x, y + 10, 16)
        self.s.particles.burst("smoke", x, y + 30, 14, colors=[(30, 30, 34)])
        self.s.mistake("Charred patty!", x, y + 90)

    # ---- draw ----
    def draw(self):
        s = self.s
        draw_tex("griddle", self.cx, self.base + self.h / 2, self.scale)
        for i, p in enumerate(self.patties):
            if p:
                self._draw_patty(i, p)
        # resting spatula, always swaying a hair (idle motion)
        sx, sy = self.sp_rest
        wig = math.sin(s.time * 30) * 12 * self.nag
        if not self.has_spatula:
            draw_tex("spatula", sx, sy, C.S3_SPATULA_SCALE, 14 + math.sin(s.time * 1.5) * 1.5 + wig)
            if any(p and p.mode == "cook" for p in self.patties) and not self.used_flip:
                arcade.draw_circle_outline(sx, sy, 62 + 5 * math.sin(s.time * 6), (255, 235, 120, 200), 4)
                hint(s.text, "CLICK the spatula to pick it up", sx - 150, sy + 120, s, 20)
        if self.swing:
            self._draw_swing()
        s.text.draw("gr_stock", f"ready x{s.stock['patty']}", self.cx + self.w / 2 - 20, C.S3_GAUGE_Y + 36, 16,
                    (255, 255, 255), anchor_x="right", bold=True, font_name=C.FONT)
        s.text.draw("gr_label", "GRIDDLE", self.cx - self.w / 2 + 20, C.S3_GAUGE_Y + 18, 16, (255, 255, 255),
                    bold=True, font_name=C.FONT)
        if self.has_spatula and self.used_flip is False and any(p and p.mode == "cook" and p.s[p.down] > C.S3_FLIP_HINT_FROM for p in self.patties):
            i = next(i for i, p in enumerate(self.patties) if p and p.mode == "cook" and p.s[p.down] > C.S3_FLIP_HINT_FROM)
            x, y = self.slots[i]
            hint(s.text, "FLICK UP to flip!", x, y + 135, s, 22)

    def _draw_patty(self, i, p):
        s = self.s
        x, y = self.slots[i]
        x += p.x_off
        sq = p.wob.value * 0.04
        angle = p.spin
        sx, sy = 1 - sq, 1 + sq
        if p.mode == "toss":                       # fake the 3D flip: squash on the vertical axis like a coin turn
            u = clamp(p.t / C.S3_TOSS_TIME)
            sy *= max(0.12, abs(math.cos(u * math.pi * 2)))
            angle = u * 180
        y += p.dy
        # shadow stays on the plate while the patty is airborne
        if p.dy > 4:
            arcade.draw_ellipse_filled(x, self.slots[p.slot][1] - 18, 76 * (1 - p.dy / 600), 14, (0, 0, 0, 70))
        sc = C.S3_PATTY_SCALE
        cooked = smoothstep((p.vis - 0.22) / 0.36)             # raw -> cooked cross-fade (patty_cooked is already the right brown)
        burnt = smoothstep((p.hi - 0.80) / 0.18)               # -> burnt
        draw_tex("patty_raw", x, y, sc, angle, 255, sx, sy)
        if cooked > 0:
            draw_tex("patty_cooked", x, y, sc, angle, 255 * cooked, sx, sy)
        if burnt > 0:
            draw_tex("patty_burnt", x, y, sc, angle, 255 * burnt, sx, sy)
        if p.mode != "cook":
            return
        # mini gauge over the patty: the side that is cooking right now
        gx, gy = x, self.slots[p.slot][1] + 70
        zones = [(0, C.S3_GRILL_COOKED_MIN, C.S3_COL_RAW), (C.S3_GRILL_COOKED_MIN, C.S3_GRILL_BURNT, C.S3_COL_GOOD),
                 (C.S3_GRILL_BURNT, 1.0, C.S3_COL_BURNT)]
        draw_gauge(s.text, gx, gy, 84, 12, p.s[p.down], zones)
        for k in range(2):      # side pips: which sides have been cooked
            col = C.S3_COL_OK if p.s[k] >= C.S3_GRILL_COOKED_MIN else (70, 60, 70)
            arcade.draw_circle_filled(gx - 9 + k * 18, gy - 22, 6, col)
            arcade.draw_circle_outline(gx - 9 + k * 18, gy - 22, 6, (20, 16, 24), 2)
        if p.verdict == "cooked":
            glow = 0.5 + 0.5 * math.sin(s.time * 9)
            arcade.draw_circle_outline(x, y, 50 + 4 * glow, (120, 255, 150, int(150 + 90 * glow)), 4)

    def _draw_swing(self):
        sw = self.swing
        u = clamp(sw["t"] / 0.22)
        for k in range(4):                           # motion trail: ghosts at earlier angles
            uu = max(0.0, u - k * 0.1)
            ang = lerp(70, -35, uu)
            draw_tex("spatula", sw["x"] + 52, sw["y"] + 10, C.S3_SPATULA_SCALE * 1.1, ang, 210 - k * 55)


# ================================================================ SODA
class Soda:
    """HOLD to pour, move the mouse right of the nozzle to tilt the cup (less foam), stop in the green zone.
    The cup is drawn in code (empty at first, it really fills); a tube gauge beside it shows the level."""
    name = "soda"

    def __init__(self, scene):
        self.s = scene
        sc = C.S3_STATION_SCALE["soda"]
        t = tex("soda_dispenser")
        self.cx, self.base = C.S3_STATION_X["soda"], C.S3_STATION_BASE_Y
        self.w, self.h, self.scale = t.width * sc, t.height * sc, sc
        self.left = self.cx - self.w / 2
        self.tip_y = self.base + self.h * (1 - C.S3_NOZZLE_TIP_FRAC)
        self.cup_w, self.cup_h = C.S3_CUP_W, C.S3_CUP_H
        self.cup_y_rest = self.tip_y - self.cup_h / 2 - 6
        self.flavor = None
        self.cup_x = self.left + C.S3_NOZZLE_FRAC["cola"] * self.w
        self.cup_y = -200.0
        self.cup_ready = False
        self.liquid = self.foam = 0.0
        self.pouring = False
        self.tilt = 0.0
        self.settle = 0.0
        self.judged = True
        self.pop = Spring(0.0, 0.0, 260, 10)
        self.new_cup_t = 0.3
        self.used_once = False
        self.foam_seed = [(random.uniform(-1, 1), random.uniform(0, 1), random.uniform(0.7, 1.2)) for _ in range(18)]
        self.fizz = scene.particles.emitter("fizz", self.cx, self.tip_y - 40, 0.0, spread=(18, 4))
        self.voice = scene.audio.loop("drink_flowing_sound", "sfx", 0.0)

    def nozzle_x(self, flavor=None):
        return self.left + C.S3_NOZZLE_FRAC[flavor or self.flavor or "cola"] * self.w

    def hit(self, x, y):
        return abs(x - self.cx) <= self.w / 2 + 40 and self.base - 40 <= y <= self.base + self.h + 10

    @property
    def total(self):
        return self.liquid + self.foam

    def level_y(self, level):
        """Local y (relative to the cup centre) of a fill level 0..1 inside the cup."""
        y_b, y_t = C.S3_CUP_INNER[2], C.S3_CUP_INNER[3]
        return lerp(y_b, y_t, level) * self.cup_h

    # ---- input ----
    def press(self, m):
        if self.cup_ready and self.flavor and self.hit(m.x, m.y):
            self.pouring, self.judged, self.settle = True, False, 0.0
            self.used_once = True
            self.s.audio.sfx("soda_dispenser_activate_sound", 0.7)
            self.pop.kick(-3)
            return True
        return False

    def release(self, m):
        self.pouring = False

    # ---- per frame ----
    def update(self, dt, m):
        play = dt > 0
        rd = self.s.dt_real
        self.pop.update(rd)
        want = self.s.drink_wanted() if play else self.flavor
        if self.flavor is None:                          # fetch a fresh EMPTY cup when a drink is wanted
            self.cup_ready = False
            self.cup_y = -200
            if play:
                self.new_cup_t -= dt
                if want and self.new_cup_t <= 0:
                    self.flavor, self.liquid, self.foam, self.judged = want, 0.0, 0.0, True
                    self.cup_x = self.nozzle_x()
        if self.flavor:
            target_x = self.nozzle_x()
            self.cup_x += (target_x - self.cup_x) * min(1.0, rd * 9)
            self.cup_y += (self.cup_y_rest - self.cup_y) * min(1.0, rd * 8)
            self.cup_ready = abs(self.cup_y - self.cup_y_rest) < 6 and abs(self.cup_x - target_x) < 6
            if self.pouring:
                raw = clamp((m.x - self.nozzle_x()) / C.S3_TILT_RANGE_PX, -1, 1)
                self.tilt += (raw - self.tilt) * min(1.0, rd * 12)
            else:
                self.tilt += (0.0 - self.tilt) * min(1.0, rd * 6)
        if self.pouring and self.flavor and play:
            closeness = 1.0 - clamp(abs(self.tilt - C.S3_TILT_IDEAL) / C.S3_TILT_WIDTH)
            share = lerp(C.S3_FOAM_SHARE[1], C.S3_FOAM_SHARE[0], closeness)
            vol = dt / C.S3_POUR_SECONDS
            self.liquid += vol * (1 - share)
            self.foam += vol * share
            self.fizz.rate = 22 + 40 * share
        else:
            self.fizz.rate = 0.0
        if self.flavor and play:
            col = min(self.foam, C.S3_FOAM_COLLAPSE * dt)
            self.foam -= col
            self.liquid += col * C.S3_FOAM_TO_LIQUID
            if self.total > 1.0:
                self.overflow()
            elif not self.pouring and not self.judged:
                self.settle += dt
                if self.settle >= C.S3_SODA_SETTLE:
                    self.judge()
        self.fizz.x = self.cup_x
        self.fizz.y = self.cup_y + self.level_y(self.liquid) + 6
        if self.voice:
            self.voice.base = 0.6 if (self.pouring and self.flavor) else 0.0

    def judge(self):
        self.judged = True
        t = self.total
        if t < C.S3_SODA_OK[0]:
            self.s.floater("top it up!", self.cup_x, self.cup_y + 150, (140, 190, 255))
            self.s.audio.sfx("fail_soft", 0.4)
            return
        perfect = t <= C.S3_SODA_PERFECT_HI
        self.s.fly_item(self.flavor, self.cup_x, self.cup_y + 20, perfect)
        self.s.station_success(self.cup_x, self.cup_y + 130, perfect, "FIZZY!")
        self.flavor, self.cup_ready, self.pouring = None, False, False
        self.liquid = self.foam = 0.0
        self.new_cup_t = 0.45

    def overflow(self):
        x, y = self.cup_x, self.cup_y + self.cup_h / 2
        col = C.S3_LIQUID_COL[self.flavor]
        self.s.particles.burst("drop", x, y, 26, colors=[col[:3]])
        self.s.particles.burst("fizz", x, y, 12)
        self.s.add_puddle(x, C.S3_STATION_BASE_Y + 8)
        self.s.mistake("OVERFLOW!", x, y + 80)
        self.flavor, self.cup_ready, self.pouring = None, False, False
        self.liquid = self.foam = 0.0
        self.new_cup_t = 0.9

    # ---- draw ----
    def draw(self):
        s = self.s
        draw_tex("soda_dispenser", self.cx, self.base + self.h / 2, self.scale)
        for i in range(6):                              # blinking LEDs: the machine is alive
            on = math.sin(s.time * 3 + i * 1.1) > 0.2
            arcade.draw_circle_filled(self.left + self.w * (0.18 + 0.13 * i), self.base + self.h * 0.27, 4,
                                      (110, 255, 140) if on else (40, 90, 50))
        if self.flavor:
            self._draw_cup()
            self._draw_level_tube()
        s.text.draw("sd_label", "SODA", self.cx - C.S3_GAUGE_W / 2, C.S3_GAUGE_Y + 18, 16, (255, 255, 255), bold=True, font_name=C.FONT)
        s.text.draw("sd_stock", f"ready x{s.stock['cola'] + s.stock['sprite']}", self.cx + C.S3_GAUGE_W / 2,
                    C.S3_GAUGE_Y + 36, 16, (255, 255, 255), anchor_x="right", bold=True, font_name=C.FONT)
        if self.cup_ready and not self.used_once:
            hint(s.text, "HOLD the mouse on the machine to pour", self.cx, self.base + self.h + 40, s, 22)
        elif self.pouring:
            hint(s.text, "tilt the cup: move the mouse RIGHT", self.cx, self.base + self.h + 40, s, 20, (255, 235, 160))

    def _draw_level_tube(self):
        """Vertical gauge beside the cup (nothing is drawn outside the cup to show the level)."""
        s = self.s
        tx = self.cup_x + self.cup_w * 0.5 + 44
        y_b, y_t = self.cup_y + C.S3_CUP_INNER[2] * self.cup_h, self.cup_y + C.S3_CUP_INNER[3] * self.cup_h
        th = y_t - y_b
        outlined_rounded_rect(tx, (y_b + y_t) / 2, 22, th + 8, 10, (40, 36, 48), (20, 16, 24), 4)
        z0, z1 = C.S3_SODA_OK[0], C.S3_SODA_PERFECT_HI
        arcade.draw_lbwh_rectangle_filled(tx - 9, y_b + th * z0, 18, th * (z1 - z0), (*C.S3_COL_OK, 235))
        arcade.draw_lbwh_rectangle_filled(tx - 9, y_b + th * z1, 18, th * (1 - z1), (*C.S3_COL_GOOD, 200))
        fillh = th * clamp(self.total, 0, 1.0)
        col = C.S3_LIQUID_COL[self.flavor]
        arcade.draw_lbwh_rectangle_filled(tx - 5, y_b, 10, fillh, (*col[:3], 255))
        my = y_b + th * clamp(self.total, 0, 1.05)
        arcade.draw_triangle_filled(tx + 12, my, tx + 28, my + 9, tx + 28, my - 9, (255, 255, 255))
        s.text.draw("tube_l", "STOP", tx, y_t + 14, 12, (255, 255, 255), anchor_x="center", bold=True, font_name=C.FONT)

    def _draw_cup(self):
        """A see-through plastic cup built from polygons: starts EMPTY, liquid + foam fill it for real."""
        s = self.s
        cx, cy = self.cup_x, self.cup_y
        ang = -self.tilt * C.S3_TILT_MAX_DEG
        cw, ch = self.cup_w, self.cup_h
        sq = self.pop.value * 0.05

        def P(px, py):          # local fractions of the cup size -> world, rotated about the centre
            return rot(px * cw * (1 - sq), py * ch * (1 + sq), cx, cy, ang)

        hw_t, hw_b, y_b, y_t = C.S3_CUP_INNER
        if self.pouring and self.cup_ready:             # stream from the nozzle tip into the cup
            col = C.S3_LIQUID_COL[self.flavor]
            top = self.tip_y + 4
            bot = cy + self.level_y(max(self.liquid, 0.02)) + 4
            arcade.draw_lbwh_rectangle_filled(self.nozzle_x() - 6 + math.sin(s.time * 40) * 1.5, bot, 12, top - bot, (*col[:3], 235))
        outer = [P(-0.50, 0.5), P(0.50, 0.5), P(0.34, -0.5), P(-0.34, -0.5)]
        arcade.draw_polygon_filled(outer, (235, 245, 255, 70))                  # clear plastic
        if self.liquid > 0.004:                                                 # liquid follows the walls
            yl = lerp(y_b, y_t, min(1.0, self.liquid))
            hwl = lerp(hw_b, hw_t, (yl - y_b) / (y_t - y_b))
            arcade.draw_polygon_filled([P(-hw_b, y_b), P(hw_b, y_b), P(hwl, yl), P(-hwl, yl)], C.S3_LIQUID_COL[self.flavor])
            lx0, ly0 = P(-hwl * 0.85, yl - 0.02)
            lx1, ly1 = P(-hw_b * 0.85, y_b + 0.04)
            arcade.draw_line(lx0, ly0, lx1, ly1, (255, 255, 255, 90), 4)        # glossy highlight
        if self.foam > 0.004:                                                   # foam bubbles sit on the liquid
            yl = lerp(y_b, y_t, min(1.0, self.liquid))
            fh = self.foam * (y_t - y_b)
            fc = C.S3_FOAM_COL[self.flavor]
            for k, (fx, fy, fs) in enumerate(self.foam_seed):
                yy = yl + fh * fy * 0.9 + 0.01 + math.sin(s.time * 3 + k) * 0.004
                hwy = lerp(hw_b, hw_t, clamp((yy - y_b) / (y_t - y_b)))
                px, py = P(fx * hwy * 0.85, yy)
                r = 8 * fs * (0.7 + min(1.0, self.foam * 2))
                arcade.draw_circle_filled(px, py, r, (*fc, 245), num_segments=10)
                arcade.draw_circle_outline(px, py, r, (150, 130, 110, 150), 1, num_segments=10)
        band = C.S3_COL_BURNT if self.flavor == "cola" else (60, 170, 80)         # printed label band
        arcade.draw_polygon_filled([P(-0.45, 0.02), P(0.45, 0.02), P(0.42, -0.2), P(-0.42, -0.2)], (*band, 215))
        arcade.draw_arc_filled(*P(0, -0.09), cw * 0.34, ch * 0.1, (255, 214, 60), 200, 340, tilt_angle=ang)
        arcade.draw_polygon_outline(outer, (20, 16, 24), 4)
        rx, ry = P(0, 0.5)
        arcade.draw_ellipse_outline(rx, ry, cw * 1.0, 14, (20, 16, 24), 3, tilt_angle=ang)
        arcade.draw_ellipse_filled(rx, ry, cw * 0.96, 10, (255, 255, 255, 60), tilt_angle=ang)
