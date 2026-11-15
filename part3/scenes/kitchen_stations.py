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
        text.draw("g_" + label, label, left, cy + h / 2 + 18, label_size, (255, 255, 255), font_name=C.FONT_BOLD)


def hint(text, label, x, y, scene, size=22, color=(255, 255, 255)):
    """Bobbing hint text with a dark pill behind it (onboarding for the first use of a skill)."""
    bob = math.sin(scene.time * 6) * 5
    w = len(label) * size * 0.56 + 30
    x = clamp(x, w / 2 + 16, C.W - w / 2 - 16)
    rounded_rect(x, y + bob, w, size + 18, 14, (20, 14, 26, 215))
    text.draw("h_" + label, label, x, y + bob - size * 0.38, size, color, anchor_x="center", font_name=C.FONT_BOLD)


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
    CLICK the basket HANDLE: it drops into the oil / lifts out. HOLD + WIGGLE it: shakes the fries loose.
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
        self.bubbles = scene.particles.emitter("bubble", self.vat_x, self.oil_y - 14, 2.5, spread=(self.bw * 0.5, 6),
                                               colors=[(255, 225, 140), (255, 240, 190)])     # hot-oil bubbles, not water
        self.smoke = scene.particles.emitter("smoke", self.vat_x, self.oil_y + 40, 0.0, spread=(50, 5), colors=[(215, 215, 220)])
        self.sizzle = scene.particles.emitter("spark", self.vat_x, self.oil_y, 0.0, spread=(self.bw * 0.5, 3), speed=(60, 160), life=(0.15, 0.35))
        self.voice = scene.audio.loop("food_frying_sound", "sfx", 0.0)
        self.crackle = scene.audio.loop("oil_crackle", "sfx", 0.0)        # popping bubbles, louder as it cooks
        # the left vat's oil area (from the fryer_empty image), used to keep oil effects inside the vat
        x0, x1, yt, yb = C.S3_FRYER_VAT_BOX
        self.vat_l, self.vat_r = self.cx - self.w / 2 + x0 * self.w, self.cx - self.w / 2 + x1 * self.w
        self.vat_top, self.vat_bot = self.base + self.h * (1 - yt), self.base + self.h * (1 - yb)
        self.surf = []                  # bubbles growing + popping on the oil surface: [x, y, t, life, r]
        self.surf_acc = 0.0
        self.drips = []                 # oil drops falling from a lifted basket: [x, y, vy, land_y]
        self.rings = []                 # little ripples where a drop lands: [x, y, t]
        self.drip_t = 0.0
        self.drip_acc = 0.0
        self.zone = "raw"               # raw | golden | burnt, to beep once when the zone changes
        self.steam = scene.particles.emitter("steam", self.vat_x, self.oil_y + 20, 0.0, spread=(self.bw * 0.45, 6))

    @property
    def in_oil(self):
        return self.by < self.oil_y + 24

    def handle_pts(self, x, y, bw, bh, tilt=0.0):
        """Front-view handle: a chrome rod rises from the right front corner of the rim and ends in a black
        rubber grip, like a real fryer basket held from the side. Returns (root, elbow, grip_end) in world px."""
        top = y + bh / 2
        a = math.radians(C.S3_HANDLE_ANGLE)
        r0 = (bw / 2 - 10, top - 10)
        r1 = (r0[0] + math.cos(a) * C.S3_HANDLE_ROD, r0[1] + math.sin(a) * C.S3_HANDLE_ROD)
        r2 = (r1[0] + math.cos(a) * C.S3_HANDLE_GRIP, r1[1] + math.sin(a) * C.S3_HANDLE_GRIP)
        return tuple(rot(px, py - y, x, y, tilt) for px, py in (r0, r1, r2))

    def basket_hit(self, x, y):
        # only the HANDLE can be grabbed, not the mesh body (Sean, 14 Nov): distance to the handle segment
        _, a, b = self.handle_pts(self.bx, self.by, self.bw, self.bh)     # the handle: distance to the grip segment
        dx, dy = b[0] - a[0], b[1] - a[1]
        u = clamp(((x - a[0]) * dx + (y - a[1]) * dy) / max(1.0, dx * dx + dy * dy))
        return math.hypot(x - (a[0] + u * dx), y - (a[1] + u * dy)) <= C.S3_HANDLE_GRAB

    def hit_test(self, m):
        """Would a click here use the fryer? (used by the spatula rule, has no side effects)"""
        return self.basket_hit(m.x, m.y)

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
                self.s.audio.sfx("fry_drop_sizzle", 0.9)          # the hot oil hisses when the cold fries go in
                self.s.particles.burst("grease", self.bx, self.oil_y, 12)
                self.s.rig.shake(0.18)
                self.pop.kick(-5)
                self.ripple = 1.0
            self.state = "oil"
            self.used_once = True
        else:
            self.state = "rest"
            if self.was_in_oil:
                self.start_drips()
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

    def start_drips(self):
        """Basket out of the oil: the hiss dies away and oil drips back into the vat for a moment."""
        self.drip_t, self.drip_acc = C.S3_DRIP_SECONDS, 0.0
        self.s.audio.sfx("fry_lift", 0.7)
        self.s.audio.sfx("oil_drip", 0.6)

    def burn(self, reason):
        if self.state == "oil":
            self.start_drips()
        self.s.audio.sfx("fryer_alarm", 0.6)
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

        self._update_oil_fx(dt, cooking)
        self._update_zone(cooking and play)

        d = self.done if cooking else 0.0
        self.steam.x = self.bx
        self.steam.rate = (5 + 14 * d) if cooking else 0.0        # frying throws up white steam
        if self.crackle:
            self.crackle.base = (0.15 + 0.55 * d) if cooking else 0.0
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

    def _update_zone(self, active):
        """Fryer timer sounds: beep-beep-beep when the fries turn golden, an alarm when they start to burn."""
        lo, hi = C.S3_FRY_GOLD
        z = "raw" if self.done < lo else ("golden" if self.done <= hi else "burnt")
        if active and z != self.zone:
            if z == "golden":
                self.s.audio.sfx("fryer_beep", 0.6)
            elif z == "burnt":
                self.s.audio.sfx("fryer_alarm", 0.6)
        self.zone = z if active else "raw"

    def _update_oil_fx(self, dt, cooking):
        """Surface bubbles (more and bigger as the fries cook) and oil dripping off a lifted basket."""
        rd = self.s.dt_real
        lo_rate, hi_rate = C.S3_SURFACE_BUBBLES
        rate = lo_rate + (hi_rate - lo_rate) * self.done if cooking else lo_rate * 0.5
        self.surf_acc += rate * rd
        while self.surf_acc >= 1.0:
            self.surf_acc -= 1.0
            near = cooking and random.random() < 0.75            # most bubbles hug the basket while frying
            if near:
                x = self.bx + random.uniform(-self.bw * 0.55, self.bw * 0.55)
            else:
                x = random.uniform(self.vat_l + 10, self.vat_r - 10)
            y = random.uniform(self.vat_bot + 10, self.oil_y + 4)
            r = random.uniform(3, 6 + 7 * (self.done if cooking else 0))
            self.surf.append([clamp(x, self.vat_l + 8, self.vat_r - 8), y, 0.0, random.uniform(0.25, 0.6), r])
        for b in self.surf:
            b[2] += rd
        for b in [b for b in self.surf if b[2] >= b[3]]:          # pop: a tiny spit of oil
            if cooking and random.random() < 0.25:
                self.s.particles.burst("grease", b[0], b[1] + 4, 1)
        self.surf = [b for b in self.surf if b[2] < b[3]]
        # drips: many right after the lift, fewer as the basket drains
        if self.drip_t > 0:
            self.drip_t -= rd
            k = max(0.0, self.drip_t / C.S3_DRIP_SECONDS)
            self.drip_acc += C.S3_DRIP_RATE * k * rd
            while self.drip_acc >= 1.0:
                self.drip_acc -= 1.0
                x = self.bx + random.uniform(-self.bw * 0.4, self.bw * 0.4)
                self.drips.append([x, self.by - self.bh / 2 - 2, -random.uniform(0, 60),
                                   random.uniform(self.vat_bot + 12, self.oil_y - 4)])
        for d in self.drips:
            d[2] -= 1400 * rd
            d[1] += d[2] * rd
        for d in [d for d in self.drips if d[1] <= d[3]]:
            self.rings.append([d[0], d[3], 0.0])
        self.drips = [d for d in self.drips if d[1] > d[3]]
        for r in self.rings:
            r[2] += rd
        self.rings = [r for r in self.rings if r[2] < 0.45]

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
        self._draw_drips()
        self._draw_meter()
        self._draw_hints()

    def _draw_drips(self):
        for x, y, t in self.rings:                                  # ripples where drops hit the oil
            u = t / 0.45
            arcade.draw_ellipse_outline(x, y, 8 + 26 * u, 3 + 7 * u, (255, 236, 160, int(200 * (1 - u))), 2)
        for x, y, vy, _ in self.drips:                              # golden teardrops, stretched by speed
            stretch = min(14.0, 4 + abs(vy) * 0.012)
            arcade.draw_ellipse_filled(x, y, 6, stretch, (236, 168, 40, 235))
            arcade.draw_circle_filled(x - 1, y + 1, 1.5, (255, 245, 200, 230))
        if self.drip_t > 0 and not self.in_oil:                     # beads hanging under the basket
            k = self.drip_t / C.S3_DRIP_SECONDS
            for i in range(6):
                bx = self.bx - self.bw * 0.36 + i * self.bw * 0.144
                grow = (self.s.time * 3 + i * 0.37) % 1.0
                arcade.draw_ellipse_filled(bx, self.by - self.bh / 2 - 3 - 4 * grow, 5 + 2 * grow, 6 + 8 * grow * k,
                                           (236, 168, 40, int(230 * k)))

    def _draw_meter(self):
        """Big vertical doneness meter next to the fryer: RAW (blue) -> GOLDEN (yellow) -> BURNT (red).
        The fill rises while the fries cook; it glows when it is time to lift and shakes when burning."""
        s = self.s
        lo, hi = C.S3_FRY_GOLD
        active = self.loaded and self.in_oil
        w, hgt = C.S3_FRY_METER_W, C.S3_FRY_METER_H
        x = self.cx + self.w / 2 + C.S3_FRY_METER_DX
        y0 = C.S3_FRY_METER_Y0
        d = clamp(self.done) if self.loaded else 0.0
        burning = active and d > hi
        if burning:
            x += math.sin(s.time * 45) * 3
        golden = active and lo <= d <= hi
        if golden:                                                  # pulsing halo: LIFT NOW
            g = 0.5 + 0.5 * math.sin(s.time * 9)
            outlined_rounded_rect(x, y0 + hgt / 2, w + 22 + 8 * g, hgt + 22 + 8 * g, 18, (120, 255, 150, int(70 + 80 * g)),
                                  (120, 255, 150, int(150 + 100 * g)), 4)
        outlined_rounded_rect(x, y0 + hgt / 2, w + 10, hgt + 10, 14, (40, 36, 48), (20, 16, 24), 5)
        zones = ((0, lo, C.S3_COL_RAW), (lo, hi, C.S3_COL_GOOD), (hi, 1.0, C.S3_COL_BURNT))
        for zlo, zhi, col in zones:                                 # zone bands, dim behind the fill
            c = col if active else tuple(int(v * 0.5) for v in col)
            arcade.draw_lbwh_rectangle_filled(x - w / 2, y0 + hgt * zlo, w, hgt * (zhi - zlo), (*c, 110))
        if d > 0:                                                   # the fill, coloured by the zone it is in
            col = C.S3_COL_RAW if d < lo else (C.S3_COL_GOOD if d <= hi else C.S3_COL_BURNT)
            arcade.draw_lbwh_rectangle_filled(x - w / 2 + 5, y0, w - 10, hgt * d, col)
            arcade.draw_lbwh_rectangle_filled(x - w / 2 + 7, y0, 5, hgt * d, (255, 255, 255, 90))     # shine
        for z in (lo, hi):                                          # zone borders
            arcade.draw_line(x - w / 2 - 6, y0 + hgt * z, x + w / 2 + 6, y0 + hgt * z, (20, 16, 24), 3)
        my = y0 + hgt * d                                           # marker arrow on the left
        arcade.draw_triangle_filled(x - w / 2 - 20, my + 10, x - w / 2 - 20, my - 10, x - w / 2 - 4, my, (255, 255, 255))
        for lab, f, col in (("RAW", lo / 2, C.S3_COL_RAW), ("GOLDEN", (lo + hi) / 2, C.S3_COL_GOOD), ("BURNT", (hi + 1) / 2, C.S3_COL_BURNT)):
            big = (lab == "GOLDEN" and golden) or (lab == "BURNT" and burning)
            s.text.draw("fm_" + lab + ("b" if big else ""), lab, x + w / 2 + 12, y0 + hgt * f - 7, 17 if big else 14,
                        col if active else (200, 200, 210), font_name=C.FONT_BOLD)
        s.text.draw("fm_title", "FRIES", x, y0 + hgt + 18, 18, (255, 255, 255), anchor_x="center", font_name=C.FONT_BOLD)
        s.text.draw("fr_stock", f"ready x{s.stock['fries']}", x, y0 - 34, 15, (255, 255, 255), anchor_x="center",
                    font_name=C.FONT_BOLD)

    def _draw_hints(self):
        s = self.s
        if not self.loaded or self.held:
            return
        hx, hy = self.bx, self.y_rest + C.S3_HANDLE_H + 70
        lo, hi = C.S3_FRY_GOLD
        if self.state == "rest":
            if not self.used_once or True:
                hint(s.text, "CLICK the HANDLE to lower the basket into the oil", hx + 70, hy, s, 20)
        elif self.done < lo:
            txt = "SHAKE it: HOLD the handle + wiggle the mouse" if self.stick > 0.45 else "frying...  wait for GOLDEN"
            hint(s.text, txt, hx + 70, hy, s, 20, (255, 220, 120) if self.stick > 0.45 else (255, 255, 255))
        elif self.done <= hi:
            ax = self.bx
            _, _e, _t = self.handle_pts(self.bx, self.by, self.bw, self.bh)
            ax, ay = (_e[0] + _t[0]) / 2, _t[1] + 30 + 10 * math.sin(s.time * 9)
            arcade.draw_triangle_filled(ax - 18, ay, ax + 18, ay, ax, ay + 28, (120, 255, 150))      # bouncing up arrow
            hint(s.text, "GOLDEN!  CLICK the HANDLE to LIFT it out", hx + 70, hy, s, 22, (140, 255, 150))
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
            sc = pw / tex("fries_golden").width * (0.35 + 0.65 * fill)
            raw_t = raw_fries_texture()
            # sinking into the oil the heap settles flat inside the basket, so it ends up fully submerged
            sink = clamp((self.y_rest - self.by) / max(1.0, self.y_rest - self.y_oil))
            sy = lerp(1.0, 0.42, sink)
            ph = raw_t.height * sc * sy
            px, py = P(0, lerp(bh * 0.28 * fill, bh / 2 - 6 - ph / 2, sink))
            arcade.draw_texture_rect(raw_t, arcade.XYWH(px, py, raw_t.width * sc, ph), angle=tilt, alpha=255)
            draw_tex("fries_golden", px, py, sc, tilt, 255 * gold, sy=sy)
            draw_tex("fries_burnt", px, py, sc, tilt, 255 * burnt, sy=sy)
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
        # side handle (front view): chrome rod from the rim corner + black rubber grip, outlined in black.
        # It stays above the oil when the basket is sunk, so the player always sees what to grab.
        root, elbow, tip = self.handle_pts(x, y, bw, bh, tilt)
        for p0, p1, w_out, w_in, col in ((root, elbow, 13, 7, (176, 182, 196)), (elbow, tip, 24, 18, (34, 30, 40))):
            arcade.draw_line(p0[0], p0[1], p1[0], p1[1], (20, 16, 24), w_out)
            arcade.draw_line(p0[0], p0[1], p1[0], p1[1], col, w_in)
        arcade.draw_line(elbow[0] + 4, elbow[1] + 7, tip[0] - 6, tip[1] + 7, (120, 126, 142), 3)       # grip shine
        arcade.draw_circle_filled(root[0], root[1], 8, (150, 156, 170))                                  # rivet on the rim
        arcade.draw_circle_outline(root[0], root[1], 8, (20, 16, 24), 3)
        gx, gy = (elbow[0] + tip[0]) / 2, (elbow[1] + tip[1]) / 2
        if self.loaded and self.state == "oil" and C.S3_FRY_GOLD[0] <= self.done <= C.S3_FRY_GOLD[1] and not self.held:
            glow = 0.5 + 0.5 * math.sin(s.time * 9)
            arcade.draw_circle_outline(gx, gy, 34 + 5 * glow, (120, 255, 150, int(160 + 90 * glow)), 5)
        # oil IN FRONT of the submerged part: below the waterline the basket and fries sink out of
        # sight (only a dim shape shows through the hot oil); the surface line wobbles
        lowest = y - bh / 2 - 6
        if self.oil_y > lowest:
            l, r = max(self.vat_l, x - bw / 2 - 12), min(self.vat_r, x + bw / 2 + 12)
            bot = max(lowest, self.vat_bot + 2)
            n = 10
            top = [(l + (r - l) * i / n, self.oil_y + 3 * math.sin(s.time * 7 + i * 1.3) * (0.4 + self.done)) for i in range(n + 1)]
            arcade.draw_polygon_filled([(l, bot)] + top + [(r, bot)], (*C.S3_OIL_COL, C.S3_OIL_ALPHA))
            arcade.draw_line_strip(top, (255, 222, 130, 200), 3)                   # bright surface line
        for bx_, by_, t_, life, r_ in self.surf:                    # bubbles swelling, then popping
            u = t_ / life
            rr = r_ * (0.4 + 0.6 * u)
            a = int(220 * (1 - u * u))
            arcade.draw_circle_filled(bx_, by_, rr, (255, 226, 140, a // 2))
            arcade.draw_circle_outline(bx_, by_, rr, (255, 245, 205, a), 2)
        if self.in_oil:
            rp = self.ripple
            if rp > 0.02:                                   # splash ring right after the basket goes in
                arcade.draw_ellipse_outline(x, self.oil_y, bw * (1.0 + 0.3 * (1 - rp)), 12 + 8 * (1 - rp),
                                            (255, 235, 160, int(200 * rp)), 3)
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
        self.hang_nag = 0.0                       # flashes the hook when the player must hang the spatula back
        self.sp_rest = (self.cx + self.w / 2 + 62, self.base + 130)

    def in_progress(self):
        return sum(1 for p in self.patties if p and p.mode in ("cook", "toss"))

    def hit_test(self, m):
        return False                    # the griddle is never blocked by the spatula rule

    def nag_hang_back(self):
        """The player clicked another station while still holding the spatula: refuse, point at the hook."""
        self.hang_nag = 1.0
        self.s.floater("Hang the SPATULA back first!", clamp(self.s.mouse.x, 360, C.W - 360), self.s.mouse.y + 90,
                      (255, 220, 120), size=28)
        self.s.audio.sfx("fail_soft", 0.5)

    def patty_pos(self, i):
        p = self.patties[i]
        x, y = self.slots[i]
        return x + (p.x_off if p else 0), y + (p.dy if p else 0)

    # ---- input ----
    def press(self, m):
        near_spatula = math.hypot(m.x - self.sp_rest[0], m.y - self.sp_rest[1]) <= C.S3_SPATULA_PICK_R
        patty = self._patty_at(m)
        # the hook and the right-most patty are close: with the spatula in hand a patty click wins
        if near_spatula and not (self.has_spatula and patty is not None):
            self.has_spatula = not self.has_spatula       # click the spatula: pick it up / hang it back
            self.drag = None
            self.hang_nag = 0.0
            self.s.audio.sfx("spatula_clink", 0.7, speed=1.0 if self.has_spatula else 0.85)
            self.s.floater("spatula in hand" if self.has_spatula else "spatula back", *self.sp_rest, (255, 255, 255))
            return True
        if patty is not None:
            i = patty
            x, y = self.slots[i]
            if not self.has_spatula:                      # bare hands: the spatula nags you instead
                self.nag = 1.0
                self.s.floater("pick up the SPATULA first!", x, y + 90, (255, 220, 120))
                self.s.audio.sfx("fail_soft", 0.4)
                return True
            self.drag = dict(i=i, x0=m.x, y0=m.y, t0=self.s.time)
            return True
        return False

    def _patty_at(self, m):
        """Index of the cooking patty closest to the pointer within S3_PATTY_PICK_R, else None."""
        best, best_d = None, C.S3_PATTY_PICK_R
        for i, p in enumerate(self.patties):
            if p and p.mode == "cook":
                x, y = self.slots[i]
                d = math.hypot(m.x - x, (m.y - y) * 0.85)          # a little more forgiving up/down
                if d <= best_d:
                    best, best_d = i, d
        return best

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
        self.hang_nag = max(0.0, self.hang_nag - self.s.dt_real * 0.5)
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
        else:                                       # empty hook: a faint ghost shows where it hangs back
            draw_tex("spatula", sx, sy, C.S3_SPATULA_SCALE, 14, 60 + 120 * self.hang_nag)
            if self.hang_nag > 0:
                g = 0.5 + 0.5 * math.sin(s.time * 12)
                arcade.draw_circle_outline(sx, sy, 70 + 8 * g, (255, 220, 120, int(255 * min(1.0, self.hang_nag * 2))), 6)
                hint(s.text, "CLICK here to hang the spatula back", sx - 190, sy + 120, s, 20, (255, 220, 120))
        if self.swing:
            self._draw_swing()
        s.text.draw("gr_stock", f"ready x{s.stock['patty']}", self.cx + self.w / 2 - 20, C.S3_GAUGE_Y + 36, 16,
                    (255, 255, 255), anchor_x="right", font_name=C.FONT_BOLD)
        s.text.draw("gr_label", "GRIDDLE", self.cx - self.w / 2 + 20, C.S3_GAUGE_Y + 18, 16, (255, 255, 255),
                    font_name=C.FONT_BOLD)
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
        ct = tex("cup_cola")                       # the real cup art (cup_sprite has the same shape)
        self.cup_w, self.cup_h = ct.width * C.S3_CUP_SCALE, ct.height * C.S3_CUP_SCALE
        self.profile = cup_profile("cup_cola")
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
        y_b, y_t = self.profile["y_bot"], self.profile["y_top"]
        return lerp(y_b, y_t, level) * C.S3_CUP_SCALE

    def hit_test(self, m):
        """Would a click here use the soda machine? (used by the spatula rule, no side effects)"""
        return self.hit(m.x, m.y)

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
        s.text.draw("sd_label", "SODA", self.cx - C.S3_GAUGE_W / 2, C.S3_GAUGE_Y + 18, 16, (255, 255, 255), font_name=C.FONT_BOLD)
        s.text.draw("sd_stock", f"ready x{s.stock['cola'] + s.stock['sprite']}", self.cx + C.S3_GAUGE_W / 2,
                    C.S3_GAUGE_Y + 36, 16, (255, 255, 255), anchor_x="right", font_name=C.FONT_BOLD)
        if self.cup_ready and not self.used_once:
            hint(s.text, "HOLD the mouse on the machine to pour", self.cx, self.base + self.h + 40, s, 22)
        elif self.pouring:
            hint(s.text, "tilt the cup: move the mouse RIGHT", self.cx, self.base + self.h + 40, s, 20, (255, 235, 160))

    def _draw_cup(self):
        """The real cup_cola / cup_sprite art, with the drink showing THROUGH the paper ("x-ray" fill):
        a translucent liquid shape that follows the cup's own outline rises inside it, with a sloshing
        surface line, rising bubbles and a foam head. The printed opening (already full of drink in the
        art) is covered by an empty inner wall until the drink reaches the top."""
        s = self.s
        cx, cy = self.cup_x, self.cup_y
        ang = -self.tilt * C.S3_TILT_MAX_DEG
        sq = self.pop.value * 0.05
        k = C.S3_CUP_SCALE
        prof = self.profile

        def P(lx, ly):          # cup image px (centre origin, y up) -> world, squashed + rotated with the cup
            return rot(lx * k * (1 - sq), ly * k * (1 + sq), cx, cy, ang)

        col = C.S3_LIQUID_COL[self.flavor]
        if self.pouring and self.cup_ready:             # stream from the nozzle tip into the cup
            top = self.tip_y + 4
            bot = cy + self.level_y(max(self.liquid, 0.02)) + 4
            arcade.draw_lbwh_rectangle_filled(self.nozzle_x() - 6 + math.sin(s.time * 40) * 1.5, bot, 12, top - bot, (*col[:3], 235))
        # optional art "cup_cola_empty" / "cup_sprite_empty" (empty opening); else the full cup + code cover
        empty_art = get_assets()._index.get(f"cup_{self.flavor}_empty") is not None
        t = tex(f"cup_{self.flavor}_empty" if empty_art else f"cup_{self.flavor}")
        arcade.draw_texture_rect(t, arcade.XYWH(cx, cy, self.cup_w * (1 - sq), self.cup_h * (1 + sq)), angle=-ang)
        self._draw_mouth(P, col, cover=not empty_art)
        # fill-line marks on both rims of the cup (the OK zone), like a real measuring cup
        for lv, mark in ((C.S3_SODA_OK[0], (90, 215, 120)), (C.S3_SODA_PERFECT_HI, (255, 205, 60))):
            ly = lerp(prof["y_bot"], prof["y_top"], lv)
            l, r = cup_edges(prof, ly)
            for x0, x1 in ((l - 16, l - 2), (r + 2, r + 16)):
                a, b = P(x0, ly), P(x1, ly)
                arcade.draw_line(a[0], a[1], b[0], b[1], (20, 16, 24), 7)
                arcade.draw_line(a[0], a[1], b[0], b[1], mark, 4)
        liq = min(1.0, self.liquid)
        tot = min(1.0, self.total)
        wob = 4.0 * (1.0 if self.pouring else 0.25)
        if tot > 0.004 and self.foam > 0.004:           # foam head (behind the liquid edge, on top of it)
            self._fill_poly(P, liq, tot, (*C.S3_FOAM_COL[self.flavor], 225), wob)
        if liq > 0.004:
            a = C.S3_CUP_LIQUID_ALPHA[self.flavor]
            self._fill_poly(P, 0.0, liq, (*col[:3], a), wob)
            yl = lerp(prof["y_bot"], prof["y_top"], liq)
            for j, (fx, fy, fs) in enumerate(self.foam_seed[:10]):          # bubbles rising through the drink
                u = (s.time * (0.35 + 0.25 * fs) + fy) % 1.0
                by = lerp(prof["y_bot"] + 8, yl - 6, u)
                l, r = cup_edges(prof, by)
                bx, bpy = P(lerp(l + 8, r - 8, (fx + 1) / 2), by)
                arcade.draw_circle_outline(bx, bpy, 2 + 2 * fs, (255, 255, 255, 150), 2, num_segments=8)
            l, r = cup_edges(prof, yl)                  # sloshing bright surface line
            pts = [P(lerp(l, r, j / 8), yl + math.sin(s.time * 9 + j) * wob * (1 if 0 < j < 8 else 0)) for j in range(9)]
            arcade.draw_line_strip(pts, (255, 255, 255, 210), 3)
        if self.foam > 0.004:                           # foam bubbles on the head
            yf = lerp(prof["y_bot"], prof["y_top"], tot)
            l, r = cup_edges(prof, yf)
            for j, (fx, fy, fs) in enumerate(self.foam_seed):
                bx, by = P(lerp(l + 6, r - 6, (fx + 1) / 2), yf - 4 - fy * 10 + math.sin(s.time * 3 + j) * 1.5)
                arcade.draw_circle_filled(bx, by, (5 + 3 * fs) * k * 1.6, (*C.S3_FOAM_COL[self.flavor], 245), num_segments=10)
        # glossy sheen down the left side keeps the cup looking round
        a, b = P(prof["edges"][len(prof["edges"]) // 4][1] + 14, prof["y_top"] - 30), P(prof["edges"][-3][1] + 14, prof["y_bot"] + 20)
        arcade.draw_line(a[0], a[1], b[0], b[1], (255, 255, 255, 60), 6)

    def _fill_poly(self, P, lo, hi, color, wob):
        """Polygon between fill levels lo..hi (0..1), hugging the inside of the cup outline."""
        prof = self.profile
        y0, y1 = lerp(prof["y_bot"], prof["y_top"], lo), lerp(prof["y_bot"], prof["y_top"], hi)
        rows = [y for (y, _, _) in prof["edges"] if y0 < y < y1]
        ys = [y0] + rows + [y1]
        left = [P(cup_edges(prof, y)[0], y) for y in ys]
        right = [P(cup_edges(prof, y)[1], y) for y in reversed(ys)]
        l1, r1 = cup_edges(prof, y1)
        top = [P(lerp(l1, r1, j / 6), y1 + math.sin(self.s.time * 9 + j) * wob) for j in range(1, 6)]
        arcade.draw_polygon_filled(left + top + right, color)

    def _draw_mouth(self, P, col, cover=True):
        """Cover the printed drink in the cup opening with an empty inner wall; the drink's own surface
        appears there only when the cup is nearly full (so the cup really starts empty)."""
        mx, my, ma, mb = self.profile["mouth"]
        k = C.S3_CUP_SCALE
        ang = -self.tilt * C.S3_TILT_MAX_DEG
        cx, cy = P(mx, my)
        if cover:
            arcade.draw_ellipse_filled(cx, cy, ma * 2 * k, mb * 2 * k, (226, 228, 234), tilt_angle=-ang)
            bx, by = P(mx, my + mb * 0.35)                # shaded back wall
            arcade.draw_ellipse_filled(bx, by, ma * 1.7 * k, mb * 1.0 * k, (196, 198, 208), tilt_angle=-ang)
        full = clamp((self.total - 0.86) / 0.12)
        if full > 0:
            fc = C.S3_FOAM_COL[self.flavor] if self.foam > 0.05 else col[:3]
            arcade.draw_ellipse_filled(cx, cy, ma * 2 * k * (0.75 + 0.25 * full), mb * 2 * k * (0.75 + 0.25 * full),
                                       (*fc, int(255 * full)), tilt_angle=-ang)


_cup_prof = {}


def cup_profile(asset_id):
    """Measure the cup outline once from the image: for each row of the body, the inner left/right
    x (image px, centre origin, y up). The liquid polygons are built from this, so they fit the art."""
    if asset_id in _cup_prof:
        return _cup_prof[asset_id]
    t = tex(asset_id)
    w, h = t.width, t.height
    path = get_assets()._index.get(asset_id)
    r0, r1 = C.S3_CUP_BODY_ROWS
    edges = []
    if path is not None:
        from PIL import Image
        a = Image.open(path).convert("RGBA").resize((w, h)).getchannel("A")
        for row in range(r0, r1 + 1, 6):
            xs = [x for x in range(w) if a.getpixel((x, row)) > 128]
            if xs:
                edges.append((h / 2 - row, xs[0] + C.S3_CUP_INSET - w / 2, xs[-1] - C.S3_CUP_INSET - w / 2))
    if not edges:                                       # missing art: a plain tapered cup
        edges = [(h / 2 - r, -w * (0.45 - 0.1 * (r - r0) / (r1 - r0)), w * (0.45 - 0.1 * (r - r0) / (r1 - r0)))
                 for r in range(r0, r1 + 1, 6)]
    edges.sort()                                        # bottom (most negative y) first
    mx, my, ma, mb = C.S3_CUP_MOUTH
    prof = dict(edges=edges, y_bot=edges[0][0], y_top=edges[-1][0], mouth=(mx - w / 2, h / 2 - my, ma, mb))
    _cup_prof[asset_id] = prof
    return prof


def cup_edges(prof, y):
    """Inner (left, right) x of the cup at local height y, interpolated between measured rows."""
    e = prof["edges"]
    if y <= e[0][0]:
        return e[0][1], e[0][2]
    for (ya, la, ra), (yb, lb, rb) in zip(e, e[1:]):
        if ya <= y <= yb:
            u = (y - ya) / max(1e-6, yb - ya)
            return lerp(la, lb, u), lerp(ra, rb, u)
    return e[-1][1], e[-1][2]
