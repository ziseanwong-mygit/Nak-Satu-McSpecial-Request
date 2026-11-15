"""
Scene 4 Dining Scene Quick-Time Event (QTE) System.

Handles:
  - Stretched forearm/hand sprite rendering (HandSprite)
  - Zoom-in focus on the chicken nugget box
  - 3-step sequential reaction inputs (A -> D -> SPACEBAR)
  - Countdown ring and keycap prompt rendering
  - Sean's palm slap vs Jayvee's grab resolution animation
"""

import math
import os

import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
import ui
from ui import FONT_BOLD
from ..common import S4_DIR, ease_back, lerp
from .config import (
    W, H, QTE_ZOOM_IN, QTE_STEP_WINDOWS, QTE_PASS_T, QTE_FAIL_T,
    QTE_ZOOM_OUT, NUG_LIFT, HAND_SCALE, JAY_HAND_ANCHOR, SEAN_HAND_ANCHOR,
    JAY_FINGER_DX, HAND_START_DX, SEAN_WAIT_DX, QTE_SEQUENCE, QTE_LABELS,
    PASS_LINES, FAIL_LINES, NUGGET_X
)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t


def ease_io(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class HandSprite:
    """A big arm + hand PNG drawn so that one anchor pixel lands on a world point."""

    def __init__(self, name: str, anchor: tuple, stretch=None):
        pil = Image.open(os.path.join(S4_DIR, name + ".png")).convert("RGBA")
        ax, ay = anchor
        if stretch:
            x0, x1, extra = stretch
            w, h = pil.size
            out = Image.new("RGBA", (w + extra, h), (0, 0, 0, 0))
            out.paste(pil.crop((0, 0, x0, h)), (0, 0))
            out.paste(pil.crop((x0, 0, x1, h)).resize((x1 - x0 + extra, h), Image.LANCZOS), (x0, 0))
            out.paste(pil.crop((x1, 0, w, h)), (x1 + extra, 0))
            pil = out
            if ax > x1:
                ax += extra
        self.tex = arcade.Texture(pil)
        self.w, self.h = pil.size
        self.ax, self.ay = ax, ay

    def draw(self, x: float, y: float, scale: float = 1.0, alpha: float = 255):
        arcade.draw_texture_rect(
            self.tex,
            arcade.rect.LBWH(x - self.ax * scale, y - (self.h - self.ay) * scale, self.w * scale, self.h * scale),
            alpha=int(alpha)
        )


class QTEManager:
    def __init__(self, nug_y: float):
        self.hand_open = HandSprite("hand_jayvee", JAY_HAND_ANCHOR, stretch=(340, 420, 700))
        self.hand_grab = HandSprite("hand_grab_jayvee", JAY_HAND_ANCHOR, stretch=(340, 420, 700))
        self.hand_sean = HandSprite("hand_sean", SEAN_HAND_ANCHOR, stretch=(200, 340, 700))

        self.phase = None              # "zoomin" / "window" / "result" / "zoomout"
        self.t = 0.0
        self.result = None             # True / False
        self.zoom_k = 0.0

        self.nug_x = NUGGET_X
        self.nug_y = nug_y
        self.jx = self.nug_x + HAND_START_DX
        self.sx = self.nug_x + SEAN_WAIT_DX
        self.sx0 = self.sx
        self.hit_x = self.jx
        self.grab = False
        self.slapped = False
        self.slap_ring = 0.0

        self.step = 0
        self.step_t = 0.0
        self.key_t = 0.0
        self.keycaps = {k: ui.key_cap(k, 62) for k in ("A", "D", "SPACEBAR")}
        self.actions = {
            0: arcade.Text("REACT!", W / 2, 735, ui.GOLD, font_size=24, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
            1: arcade.Text("INTERCEPT!", W / 2, 735, (120, 220, 255), font_size=24, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
            2: arcade.Text("SLAP!", W / 2, 735, (255, 90, 70), font_size=28, font_name=FONT_BOLD,
                           anchor_x="center", anchor_y="center"),
        }
        self.result_txt = arcade.Text("", W / 2, 820.0, ui.WHITE, font_size=84, font_name=FONT_BOLD,
                                      anchor_x="center", anchor_y="center")

    def start(self, view):
        self.phase = "zoomin"
        self.t = 0.0
        self.step = 0
        self.step_t = 0.0
        self.key_t = 0.0
        self.slapped = False
        self.slap_ring = 0.0
        view.sean_pose, view.jay_pose = "surprised", "grin"
        view.angry_on = False
        view.sfx.play("s4_qte", 0.9)
        view.shake = 0.15

    def handle_key(self, symbol: int, view) -> bool:
        if self.phase != "window":
            return False

        expected = QTE_SEQUENCE[self.step]
        if symbol == expected:
            self.step += 1
            self.step_t = 0.0
            self.key_t = 0.0
            if self.step == 1:
                view.sfx.play("click", 0.9)
                view.shake = 0.08
                view.fx.burst(self.sx + 40, self.nug_y, 8, [(255, 236, 120), (255, 255, 255)], speed=(100, 300), size=(4, 8))
            elif self.step == 2:
                view.sfx.play("tray_block_sound", 0.8)
                view.shake = 0.12
                view.fx.burst(self.sx + 70, self.nug_y, 14, [(120, 220, 255), (255, 255, 255)], speed=(140, 400), size=(5, 10))
            elif self.step >= len(QTE_SEQUENCE):
                self.finish(True, view)
            return True

        elif symbol in (arcade.key.W, arcade.key.A, arcade.key.S, arcade.key.D, arcade.key.SPACE,
                        arcade.key.F, arcade.key.E, arcade.key.ENTER):
            # Wrong key penalty
            view.sfx.play("s4_whiff", 0.6)
            win_dur = QTE_STEP_WINDOWS[self.step]
            self.step_t = min(win_dur, self.step_t + 0.20)
            view.shake = 0.10
            if self.step_t >= win_dur:
                self.finish(False, view)
            return True

        return False

    def finish(self, passed: bool, view):
        self.phase = "result"
        self.t = 0.0
        self.result = passed
        view.handicap = not passed
        self.hit_x = self.jx
        self.sx0 = self.sx
        if passed:
            view.sfx.play("s4_qte_ok", 0.9)
            view.sean_pose, view.jay_pose = "shield", "angry"
            view.angry_on = True
            self.slapped = False
        else:
            view.nugget_here = False
            self.grab = True
            view.sfx.play("s4_hit", 0.7)
            view.sean_pose, view.jay_pose = "surprised", "nugget"
            view.shake = 0.3

    def update(self, dt: float, view):
        self.t += dt
        t = self.t
        nx, ny = self.nug_x, self.nug_y
        wait = nx + SEAN_WAIT_DX

        if self.phase == "zoomin":
            self.zoom_k = ease_out(t / QTE_ZOOM_IN)
            self.jx = nx + HAND_START_DX
            self.sx = lerp(wait - 250, wait, self.zoom_k)
            if t >= QTE_ZOOM_IN:
                self.phase, self.t = "window", 0.0
                self.step = 0
                self.step_t = 0.0
                self.key_t = 0.0

        elif self.phase == "window":
            self.zoom_k = 1.0
            self.step_t += dt
            self.key_t += dt
            win_dur = QTE_STEP_WINDOWS[min(len(QTE_STEP_WINDOWS) - 1, self.step)]
            p = min(1.0, self.step_t / win_dur)

            jx_stages = [(nx + HAND_START_DX, nx + 280.0), (nx + 280.0, nx + 130.0), (nx + 130.0, nx)]
            sx_stages = [wait, wait + 40.0, wait + 85.0]

            idx = min(len(jx_stages) - 1, self.step)
            x0, x1 = jx_stages[idx]
            self.jx = lerp(x0, x1, p ** 1.3)
            self.sx = sx_stages[idx] + math.sin(view.clock * 9) * 4

            if self.step_t >= win_dur:
                self.finish(False, view)

        elif self.phase == "result":
            self.zoom_k = 1.0
            if self.result:
                self._update_slap(t, nx, ny, view)
            else:
                self._update_grab(t, nx)
            if t >= (QTE_PASS_T if self.result else QTE_FAIL_T):
                self.phase, self.t = "zoomout", 0.0

        elif self.phase == "zoomout":
            self.zoom_k = 1.0 - ease_io(t / QTE_ZOOM_OUT)
            if t >= QTE_ZOOM_OUT:
                self.zoom_k = 0.0
                self.phase = None
                self.grab = False
                view.steps = view.steps[: view.i + 1] + (PASS_LINES if self.result else FAIL_LINES)
                view._advance()

    def _update_slap(self, t: float, nx: float, ny: float, view):
        contact = self.hit_x - JAY_FINGER_DX * HAND_SCALE - 6
        if t < 0.10:
            self.sx = lerp(self.sx0, contact, ease_out(t / 0.10))
            self.jx = self.hit_x
        else:
            if not self.slapped:
                self.slapped = True
                self.slap_ring = 0.0
                view.shake = 0.3
                view.fx.burst(contact + 30, ny, 26, [(255, 255, 255), (255, 236, 120), (255, 160, 60)],
                              speed=(200, 700), size=(8, 18), gravity=200)
                view.sfx.play("s4_hit", 0.9)
            else:
                self.slap_ring += 1 / 60  # approximate dt for ring expansion

            out = ease_in((t - 0.10) / 0.5)
            self.jx = self.hit_x + out * 1100
            self.sx = contact + min(40.0, (self.jx - self.hit_x) * 0.15)
            if t > 0.65:
                self.sx = (contact + 40.0) - ease_io((t - 0.65) / 0.5) * 700

    def _update_grab(self, t: float, nx: float):
        if t < 0.30:
            self.jx = nx
        else:
            self.jx = nx + ease_in((t - 0.30) / 0.55) * 1100
        self.sx = self.sx0 - ease_io((t - 0.35) / 0.6) * 650

    def draw_hands(self):
        if self.phase is None:
            return
        alpha = 255 * min(1.0, self.zoom_k * 1.8)
        if alpha <= 0:
            return
        y = self.nug_y
        self.hand_sean.draw(self.sx, y + 4, HAND_SCALE, alpha)
        if self.grab:
            pop = 1.0 + 0.14 * max(0.0, 1 - self.t / 0.18) if self.phase == "result" else 1.0
            self.hand_grab.draw(self.jx, y, HAND_SCALE * pop, alpha)
        else:
            self.hand_open.draw(self.jx, y, HAND_SCALE, alpha)

        # Expanding radial shockwave ring on hand slap interception
        if self.slapped and self.slap_ring < 0.35:
            rp = max(0.0, min(1.0, self.slap_ring / 0.35))
            rr = 15.0 + rp * 90.0
            ra = int(max(0, min(255, 240 * (1.0 - rp))))
            cx_impact = self.hit_x - JAY_FINGER_DX * HAND_SCALE + 24
            arcade.draw_circle_outline(cx_impact, y + 10, rr, (255, 235, 120, ra), max(2.0, 5.0 * (1.0 - rp)), num_segments=24)
            arcade.draw_circle_outline(cx_impact, y + 10, rr * 0.72, (255, 255, 255, int(max(0, min(255, ra * 0.8)))), 2, num_segments=20)

    def draw_ui(self, clock: float):
        if self.phase == "window":
            win_dur = QTE_STEP_WINDOWS[min(len(QTE_STEP_WINDOWS) - 1, self.step)]
            frac = max(0.0, 1.0 - self.step_t / win_dur)
            cx, cy = W / 2, 820.0
            pulse = 1 + 0.03 * math.sin(clock * 16)

            arcade.draw_circle_filled(cx, cy, 112, (10, 12, 24, 220))
            ring_col = (255, 214, 60, 255) if frac > 0.35 else (255, 80, 60, 255)
            if frac > 0:
                arcade.draw_arc_outline(cx, cy, 228 * pulse, 228 * pulse, ring_col, 0, 360 * frac, 10)

            if self.step < len(QTE_SEQUENCE):
                curr_key = QTE_LABELS[self.step]
                tex, tw = self.keycaps[curr_key]
                pop = ease_back(min(1.0, self.key_t / 0.15))
                pop_scale = max(0.01, pop) * (1.0 + 0.02 * math.sin(clock * 10))
                arcade.draw_texture_rect(tex, arcade.rect.XYWH(cx, cy, tex.width * pop_scale, tex.height * pop_scale))

                action_txt = self.actions[self.step]
                action_txt.x = cx
                action_txt.y = cy - 85
                action_txt.draw()

        elif self.phase == "result":
            p = ease_back(self.t / 0.3)
            ok = self.result
            self.result_txt.text = "BLOCKED!" if ok else "TOO SLOW!"
            self.result_txt.font_size = 84 * max(0.05, p)
            # Render punchy drop shadow first, then glowing front text
            shadow_col = (10, 50, 20, int(200 * min(1.0, p))) if ok else (60, 15, 10, int(200 * min(1.0, p)))
            self.result_txt.color = shadow_col
            self.result_txt.x = W / 2 + 4
            self.result_txt.y = 816.0
            self.result_txt.draw()

            self.result_txt.color = (130, 245, 150) if ok else (255, 95, 75)
            self.result_txt.x = W / 2
            self.result_txt.y = 820.0
            self.result_txt.draw()
