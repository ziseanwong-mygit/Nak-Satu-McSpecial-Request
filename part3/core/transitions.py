"""Scene transitions: dissolve, tray push, fade, iris, wipe, plus the chapter card "slam".

Round 4 (13 Nov): scene to scene is seamless. "dissolve" never covers the screen: on the last frame
of the old scene a snapshot of the picture is taken, the new scene starts at once underneath, and the
snapshot cross-fades away. There is no card. fade / iris / wipe still exist for Game Over and the
hand-off to the next part.
"tray" (S4 -> S5, Sean 14 Nov): a dark sheet slides in from the left with the loaded tray riding in its
middle and covers S4; S5 is built while the screen is covered (no lag shows); then the sheet and the
tray keep going to the right and S5 appears behind them.

One Transitions object lives in Flow (it must outlive scenes). A transition has three parts:
  COVER   the screen fills                         (s runs 0 -> 1)
  HOLD    only if a card was given: the chapter card slams in on the covered screen
  REVEAL  on_mid() swaps the view, then the cover leaves   (s runs 1 -> 2)
The next scene is only built AFTER the card, so a card never changes a scene's own timing.

Everything is drawn in screen space (1920x1080) on top of the scene, the HUD and the dialogue.
"""
import math
import random
import arcade
from .. import config as C
from .assets import get_assets
from .draw import TextCache, outlined_rounded_rect, rounded_rect, rotated_rect, star_points
from .tween import in_out_cubic, out_cubic, in_cubic, in_back, out_back, clamp

COVER = (24, 16, 32)
STRIPE = C.GOLD
CONFETTI_COLORS = ((255, 90, 90), (255, 210, 60), (90, 200, 255), (140, 230, 120), (240, 130, 220))
CENTRE = (C.W / 2, C.H / 2)
SNAP_KINDS = ("dissolve",)          # seamless kinds: old picture snapshot over the new scene


class Transitions:
    def __init__(self):
        self.kind = None
        self.s = 0.0            # 0..1 cover, 1..2 reveal
        self.dur = C.TRANSITION_TIME
        self.on_mid = None
        self._mid_done = False
        # ---- chapter card (Wow pass 2) ----
        self.card = None        # dict(small=, title=) or dict(logo=True, small=) while a card is wanted
        self.hold = 0.0         # how long the card stays
        self.hold_t = 0.0
        self._slammed = False
        self.shake = 0.0        # px, set when the card hits, decays
        self.on_slam = None     # Flow plugs a function in here (plays the thunk); fn(card)
        self.confetti: list[list] = []   # [x, y, vx, vy, rot, vr, colour, life]
        # ---- iris: where the circle closes (leaving scene) and where it opens (new scene) ----
        self.focus_in = CENTRE
        self.focus_out = CENTRE
        self.text = TextCache()
        self.t = 0.0
        # ---- seamless kinds ----
        self.snap = None        # arcade.Texture of the old scene's last frame
        self._want_snap = False
        self._wait = 0          # update frames spent waiting for a draw to take the snapshot
        self._snap_n = 0

    @property
    def active(self): return self.kind is not None

    def go(self, kind, on_mid, dur=None, card=None, hold=None, focus=None):
        """Start a transition. card = chapter card shown while covered; focus = iris centre (x, y)."""
        if self.active:
            return False
        self.kind, self.on_mid, self.s, self._mid_done = kind, on_mid, 0.0, False
        self.dur = dur or C.TRANSITION_TIME
        self.card, self.hold, self.hold_t, self._slammed = card, (hold or C.W2_CARD_HOLD), 0.0, False
        self.focus_in = focus or CENTRE
        self.focus_out = CENTRE
        if kind in SNAP_KINDS:
            self.card = None                           # seamless: never a card
            self.dur = C.DISSOLVE_TIME if kind == "dissolve" else C.TRAY_PUSH_TIME
            if dur:                                    # demo bot: faster
                self.dur = min(self.dur, dur * 2)
            self._want_snap, self._wait, self.snap = True, 0, None
        elif kind == "tray":                           # each half (cover, reveal) of the tray sheet
            self.dur = min(C.S4_TRAY_SHEET_S, dur) if dur else C.S4_TRAY_SHEET_S
        return True

    def open_covered(self, on_mid, card, hold):
        """Start already covered (the very first frame of Part 3): card, then reveal as a fade."""
        self.go("fade", on_mid, card=card, hold=hold)
        self.s = 1.0

    # ------------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        self.shake = max(0.0, self.shake - self.shake * 9 * dt - 4 * dt)
        self._update_confetti(dt)
        if not self.kind:
            return
        if self.kind in SNAP_KINDS:
            self._update_snap(dt)
            return
        if self.s < 1.0:                               # COVER
            self.s = min(1.0, self.s + dt / self.dur)
        elif not self._mid_done:                       # HOLD (card) then swap the view
            if self.card:
                self.hold_t += dt
                if not self._slammed and self.hold_t >= C.W2_CARD_SLAM_S:
                    self._slam()
                if self.hold_t < self.hold:
                    return
            self._mid_done = True
            if self.on_mid:
                cb, self.on_mid = self.on_mid, None
                cb()
        else:                                          # REVEAL
            self.s += dt / self.dur
            if self.s >= 2.0:
                self.kind, self.card = None, None

    def _update_snap(self, dt):
        if self._want_snap:                            # the next draw takes the snapshot
            self._wait += 1
            if self._wait <= 8:                        # (the game draws every frame; tests draw less often)
                return
            self._want_snap = False                    # nothing drew (headless test): just cut
        if not self._mid_done:
            self._mid_done, self.s = True, 1.0
            if self.on_mid:
                cb, self.on_mid = self.on_mid, None
                cb()                                   # the new scene starts right away, under the snapshot
            return
        self.s += dt / self.dur
        if self.s >= 2.0:
            self.kind = None
            self._drop_snap()

    def _grab(self):
        """Copy the 16:9 picture the old scene just drew (called at the end of its draw)."""
        self._want_snap = False
        try:
            win = arcade.get_window()
            cam = getattr(win.current_view, "ui_camera", None)
            vp = getattr(cam, "viewport", None)
            if vp is not None:
                img = arcade.get_image(int(vp.left), int(vp.bottom), int(vp.width), int(vp.height), components=3)
            else:
                img = arcade.get_image(components=3)
            if img.width > C.W or img.height > C.H:    # 4K screens: keep the texture small
                img.thumbnail((C.W, C.H))
            self._snap_n += 1
            self.snap = arcade.Texture(img.convert("RGBA"), hash=f"p3_snap_{self._snap_n}")
        except Exception:                              # pragma: no cover  (no GL read: plain cut)
            self.snap = None

    def _drop_snap(self):
        if self.snap is not None:
            try:
                arcade.get_window().ctx.default_atlas.remove(self.snap)
            except Exception:
                pass
        self.snap = None

    def _draw_snap(self):
        if self._want_snap:
            self._grab()
        if self.snap is None:
            return
        W, H = C.W, C.H
        k = clamp(self.s - 1.0) if self._mid_done else 0.0     # 0 = old picture fully there .. 1 = gone
        if self.kind == "dissolve":
            a = int(255 * (1 - in_out_cubic(k)))
            if a > 0:
                arcade.draw_texture_rect(self.snap, arcade.LBWH(0, 0, W, H), alpha=a)
            return
        # tray push: the loaded tray slides in from the left and shoves the old picture off to the right
        tray = get_assets().texture("tray")
        tw = tray.width * C.W2_TRAY_SCALE
        edge = in_out_cubic(k) * (W + tw) - tw / 2     # the tray's centre
        left = edge + tw * 0.38                        # the old picture's left edge rides on the tray
        if left < W:
            arcade.draw_texture_rect(self.snap, arcade.LBWH(left, 0, W, H))
        if k > 0:
            self._draw_tray(edge)

    def _slam(self):
        """The card reached its normal size: shake it, fire the confetti cannons, play the sound."""
        self._slammed = True
        self.shake = C.W2_CARD_SHAKE
        n = C.W2_OPENING_CONFETTI if self.card.get("logo") else C.W2_CARD_CONFETTI
        for side in (-1, 1):                           # one cannon in each bottom corner
            for _ in range(n // 2):
                ang = math.radians(random.uniform(50, 80))
                spd = random.uniform(900, 1700)
                self.confetti.append([C.W / 2 + side * (C.W / 2 + 20), random.uniform(60, 260),
                                      -side * math.cos(ang) * spd, math.sin(ang) * spd,
                                      random.uniform(0, 360), random.uniform(-600, 600),
                                      random.choice(CONFETTI_COLORS), random.uniform(1.6, 2.6)])
        if self.on_slam:
            self.on_slam(self.card)

    def _update_confetti(self, dt):
        for p in self.confetti:
            p[3] -= 1500 * dt                          # gravity
            p[2] *= 1 - 1.2 * dt                       # air drag
            p[3] *= 1 - 1.2 * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] += p[5] * dt
            p[7] -= dt
        self.confetti = [p for p in self.confetti if p[7] > 0 and p[1] > -40]

    # ------------------------------------------------------------------ draw
    def draw(self):
        if self.kind in SNAP_KINDS:
            self._draw_snap()
        elif self.kind:
            self._draw_cover()
            if self.card and self.s >= 1.0 and not self._mid_done:
                self._draw_card()
        for x, y, _vx, _vy, rot, _vr, col, life in self.confetti:
            flip = abs(math.cos(math.radians(rot)))    # fake 3D flutter (same trick as the particle system)
            rotated_rect(x, y, 18, 10 * (0.2 + flip), rot * 0.3, (*col, int(255 * min(1.0, life * 2))))

    def _draw_cover(self):
        s = self.s
        cover_phase = s < 1.0
        p = in_out_cubic(s) if cover_phase else in_out_cubic(2.0 - s)   # 0 clear .. 1 covered
        W, H = C.W, C.H
        if self.kind == "fade":
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, (*COVER, int(255 * p)))
        elif self.kind == "iris":
            self._iris(p, self.focus_in if cover_phase else self.focus_out)
        elif self.kind == "wipe":
            self._wipe(s, cover_phase)
        else:
            self._tray(s, cover_phase)

    # ---- iris: a dark ring that closes on a point (Sean's face) and opens on the next scene ----
    def _iris(self, p, focus):
        W, H = C.W, C.H
        cx, cy = focus
        rmax = max(math.hypot(x - cx, y - cy) for x in (0, W) for y in (0, H)) + 20   # reaches the far corner
        r = (1 - p) * rmax
        if r < 2:
            arcade.draw_lbwh_rectangle_filled(0, 0, W, H, COVER)
            return
        n = 48
        big = rmax * 1.3
        for i in range(n):
            a0, a1 = math.tau * i / n, math.tau * (i + 1) / n
            arcade.draw_polygon_filled([
                (cx + math.cos(a0) * r, cy + math.sin(a0) * r), (cx + math.cos(a1) * r, cy + math.sin(a1) * r),
                (cx + math.cos(a1) * big, cy + math.sin(a1) * big), (cx + math.cos(a0) * big, cy + math.sin(a0) * big)], COVER)
        arcade.draw_circle_outline(cx, cy, r, STRIPE, 10, num_segments=64)
        arcade.draw_circle_outline(cx, cy, r + 16, (255, 255, 255, 90), 4, num_segments=64)
        if p > 0.75:                                   # a twinkle on the rim just before it shuts
            k = (p - 0.75) / 0.25
            a = self.t * 4
            arcade.draw_polygon_filled(star_points(cx + math.cos(a) * r, cy + math.sin(a) * r, 34 * k, 10 * k, 4, self.t * 200),
                                       (255, 255, 230, 230))

    # ---- wipe: a slanted dark sheet with gold stripes and speed lines ----
    def _wipe(self, s, cover_phase):
        W, H, sl = C.W, C.H, C.W2_WIPE_SLANT
        e = out_cubic(s if cover_phase else s - 1.0) * (W + sl) - sl      # edge x at the BOTTOM of the screen
        if cover_phase:
            arcade.draw_polygon_filled([(-10, 0), (e, 0), (e + sl, H), (-10, H)], COVER)
        else:
            arcade.draw_polygon_filled([(e, 0), (W + 10, 0), (W + 10, H), (e + sl, H)], COVER)
        for off, w, col in ((0, 34, STRIPE), (-58, 14, C.RED), (-90, 8, (255, 255, 255))):
            arcade.draw_polygon_filled([(e + off - w / 2, 0), (e + off + w / 2, 0),
                                        (e + off + sl + w / 2, H), (e + off + sl - w / 2, H)], col)
        for i in range(7):                             # speed lines trailing behind the edge
            y = H * (0.08 + i * 0.14) + math.sin(self.t * 9 + i) * 10
            x = e + sl * y / H - 130
            ln = 160 + 90 * math.sin(i * 2.3)
            arcade.draw_line(x - ln, y, x, y, (255, 255, 255, 110), 6)

    # ---- tray: a dark sheet carried across by the loaded tray (S4 -> S5) ----
    def _tray(self, s, cover_phase):
        """The sheet's left edge goes -W -> 0 while covering, then 0 -> W while revealing, so it is ONE
        continuous slide to the right that stops (eases) while the screen is covered and the scene swaps.
        The tray rides in the middle of the sheet: it enters from the left, slows in the centre, leaves right."""
        W, H = C.W, C.H
        k = in_out_cubic(s) if cover_phase else in_out_cubic(s - 1.0)
        left = (k - 1.0) * W if cover_phase else k * W
        arcade.draw_lbwh_rectangle_filled(left, 0, W, H, COVER)
        for edge in (left, left + W):                  # gold + red trim on both edges of the sheet
            for off, w, col in ((0, 26, STRIPE), (-34 if edge > left else 34, 10, C.RED)):
                arcade.draw_lbwh_rectangle_filled(edge + off - w / 2, 0, w, H, col)
        self._draw_tray(left + W / 2)

    def _draw_tray(self, edge):
        """The tray with the bouncing food at x = edge (centre), plus motion-blur ghosts and speed lines."""
        tray = get_assets().texture("tray")
        tw = tray.width * C.W2_TRAY_SCALE
        ty = C.W2_TRAY_Y + math.sin(self.t * 11) * 6
        th = tray.height * C.W2_TRAY_SCALE
        for g in (3, 2, 1):                            # ghost copies behind = motion blur
            arcade.draw_texture_rect(tray, arcade.XYWH(edge - g * 70, ty, tw, th), alpha=40)
        arcade.draw_texture_rect(tray, arcade.XYWH(edge, ty, tw, th))
        # the food stands IN the tray: drawn after it, feet on the tray floor (the picture is in perspective, so
        # the floor is about the middle of the picture; the near rim is below the feet)
        for i, (asset_id, ox, hpx) in enumerate(C.W2_TRAY_FOOD):
            t = get_assets().texture(asset_id)
            w = t.width * hpx / t.height
            hop = abs(math.sin(self.t * 9 + i * 1.7)) * 16                     # the food bounces on the tray
            lean = math.sin(self.t * 9 + i * 1.7) * 4 - 6
            foot = ty + th * C.W2_TRAY_FOOD_FOOT                               # tray floor
            arcade.draw_texture_rect(t, arcade.XYWH(edge + ox, foot + hpx / 2 + hop, w, hpx), angle=lean)
        for i in range(5):
            y = ty + 60 + i * 70
            arcade.draw_line(edge - tw / 2 - 260 - i * 30, y, edge - tw / 2 - 40, y, (255, 255, 255, 90), 6)

    # ---- chapter card / logo ----
    def _card_scale(self):
        """Big -> 1.0 (the slam, accelerating into the hit), a small squash wobble, then pop away at the end."""
        t = self.hold_t
        if t < C.W2_CARD_SLAM_S:
            return C.W2_CARD_FROM_SCALE + (1.0 - C.W2_CARD_FROM_SCALE) * in_cubic(t / C.W2_CARD_SLAM_S), 1.0
        left = self.hold - t
        if left < C.W2_CARD_EXIT_S:
            k = clamp(left / C.W2_CARD_EXIT_S)
            return max(0.0, 1.0 - in_back(1 - k)), 1.0  # a tiny wind-up, then it shrinks away to nothing
        k = t - C.W2_CARD_SLAM_S
        return 1.0 + 0.06 * math.exp(-k * 9) * math.cos(k * 28), 1.0

    def _draw_card(self):
        sc, fade = self._card_scale()
        a = int(255 * fade)
        cx = C.W / 2 + math.sin(self.t * 61) * self.shake
        cy = C.H / 2 + 30 + math.cos(self.t * 53) * self.shake
        if self.card.get("logo"):
            self._draw_logo(cx, cy, sc, a)
            return
        if sc < 0.25:
            return
        w, h = C.W2_CARD_SIZE[0] * sc, C.W2_CARD_SIZE[1] * sc
        if self._slammed:                              # gold rays turning slowly behind the card
            for i in range(12):
                ang = math.radians(i * 30 + self.t * 20)
                arcade.draw_triangle_filled(cx, cy, cx + math.cos(ang) * 1300, cy + math.sin(ang) * 1300,
                                            cx + math.cos(ang + .2) * 1300, cy + math.sin(ang + .2) * 1300, (255, 200, 40, int(26 * fade)))
        rounded_rect(cx + 14 * sc, cy - 16 * sc, w, h, 40 * sc, (0, 0, 0, int(120 * fade)))        # drop shadow
        outlined_rounded_rect(cx, cy, w, h, 40 * sc, (*C.RED, a), (*C.GOLD, a), 10 * sc)
        arcade.draw_lbwh_rectangle_filled(cx - w / 2 + 40 * sc, cy + 34 * sc, w - 80 * sc, 6 * sc, (*C.GOLD, a))
        self._text("small", self.card["small"], cx, cy + 96 * sc, 52 * sc, (*C.GOLD, a))
        fit = min(1.0, 17 / max(1, len(self.card["title"])))          # long titles get a smaller font
        self._text("title", self.card["title"], cx, cy - 76 * sc, 92 * sc * fit, (255, 255, 255, a))

    def _draw_logo(self, cx, cy, sc, a):
        logo = get_assets().texture("title_card")
        w = C.W2_LOGO_W * sc
        h = w * logo.height / logo.width
        if self._slammed:
            for i in range(14):
                ang = math.radians(i * 360 / 14 + self.t * 14)
                arcade.draw_triangle_filled(cx, cy, cx + math.cos(ang) * 1500, cy + math.sin(ang) * 1500,
                                            cx + math.cos(ang + .18) * 1500, cy + math.sin(ang + .18) * 1500, (255, 200, 40, int(30 * a / 255)))
        if sc < 0.05:
            return
        arcade.draw_texture_rect(logo, arcade.XYWH(cx, cy + 40, w, h), alpha=a)
        if self._slammed and self.card.get("small") and sc > 0.9:
            k = clamp((self.hold_t - C.W2_CARD_SLAM_S - 0.25) * 4)            # the subtitle pops in a beat later
            if k > 0:
                self._text("sub", self.card["small"], cx, cy - h / 2 - 20 + (1 - out_back(k)) * -40, 34, (255, 255, 255, int(a * k)))

    def _text(self, key, text, x, y, size, rgba):
        """Font size snapped to 4 px steps: one cached Text per step (changing the size of a live Text is slow
        and unsafe in pyglet, see CounterScene._floater_text)."""
        size = max(12, int(size / 4) * 4)
        t = self.text.get(f"{key}:{text}@{size}", text, size, rgba, anchor_x="center", anchor_y="center",
                          font_name=C.FONT_BOLD)
        if tuple(t.color) != tuple(rgba):
            t.color = rgba
        t.x, t.y = x, y
        t.draw()
