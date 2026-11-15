"""Flow: scene order S1..S6, transitions, retry / game over, hand-off.

Scenes never import each other; they call flow.complete(n, stars) / flow.fail(n, reason).
The Flow owns the things that must survive a scene change: audio, HUD, PostFX, transitions.
"""
import arcade
from .core.winfit import leave_fullscreen
from . import config as C
from .state import S
from .core.audio import get_audio
from .core.hud import Hud
from .core.postfx import PostFX
from .core.transitions import Transitions

LAST_SCENE = max(C.SCENE_TITLES)


class Flow:
    def __init__(self, window, demo=False, overlay=False, debug_audio=False, handoff_factory=None, presenter=False):
        self.window = window
        self.demo = demo                           # the self-playing bot (recordings, tests)
        self.presenter = presenter                 # live-demo keys (F8): jump to scenes, safe mode, forced fail
        self.safe = False                          # safe mode (F9): a fail is "rescued", never Game Over
        self._banner, self._banner_t = "", 0.0     # big centre banner ("SAVED BY THE MANAGER!")
        self.overlay = overlay
        self.audio = get_audio(debug_audio)
        self.hud = Hud()
        self.postfx = PostFX()
        self.transitions = Transitions()
        self.transitions.on_slam = self._slam_sound
        self.handoff_factory = handoff_factory    # () -> arcade.View ; group integration plugs DiningView here
        self.current = 0
        self.finished = False                      # set when hand-off happened (recorder stops on this)
        self._ov = {}
        self._toast, self._toast_t = "", 0.0      # volume / mute label

    # ---------- scene registry (lazy import: scenes import the engine, not each other) ----------
    def make_scene(self, n):
        from .scenes import SCENES
        return SCENES[n](self, n)

    # ---------- transitions with sound ----------
    def _transition(self, kind, on_mid, dur=None, card=None, focus=None):
        """Start a transition and play its sound (config TRANSITION_SFX), e.g. a whoosh for the wipe.
        card = chapter card that slams in while the screen is covered; focus = where the iris closes."""
        hold = C.W2_CARD_HOLD_BOT if self.demo else C.W2_CARD_HOLD
        started = self.transitions.go(kind, on_mid, dur, card=card, hold=hold, focus=focus)
        if started:
            self.hush()                            # leaving the scene: voices stop at once
        sfx = C.TRANSITION_SFX.get(kind) if started else None
        if sfx:
            self.audio.sfx(*sfx)
        return started

    def hush(self):
        """Cut the current scene's voice-over and talk blips immediately (scene jump, next/previous,
        retry, fail) and stop its dialogue from starting new clips while the transition covers it."""
        view = self.window.current_view
        dlg = getattr(view, "dialogue", None)
        if dlg is not None:
            dlg.silent = True
        self.audio.cut_lines(view)

    def _slam_sound(self, card):
        """Called by Transitions at the moment a chapter card (or the opening logo) hits."""
        for name, vol in (C.W2_OPENING_SFX if card.get("logo") else C.W2_SLAM_SFX):
            self.audio.sfx(name, vol)

    @staticmethod
    def chapter_card(n):
        """The card for scene n, e.g. SCENE 3 / Kitchen Rush (None = no card)."""
        if not C.W2_CHAPTER_CARDS or n not in C.W2_CHAPTERS:
            return None
        small, title = C.W2_CHAPTERS[n]
        return dict(small=small, title=title)

    def _show(self, n):
        """Build scene n and show it; tell the iris where the new scene wants it to open (Sean)."""
        self.current = n
        scene = self.make_scene(n)
        self.transitions.focus_out = getattr(scene, "iris_focus", None) or (C.CX, C.CY)
        if n >= C.W2_BADGE_FROM_SCENE:             # Sean got his staff badge in S2 (also after a presenter jump)
            self.hud.show_badge()
        self.window.show_view(scene)

    # ---------- mute / volume (M, -, +) ----------
    def audio_key(self, sym) -> bool:
        K = arcade.key
        a = self.audio
        if sym == K.M:
            a.toggle_mute()
        elif sym in (K.MINUS, K.NUM_SUBTRACT):
            a.set_master(a.master - C.VOL_STEP)
        elif sym in (K.EQUAL, K.PLUS, K.NUM_ADD):
            a.set_master(a.master + C.VOL_STEP)
        else:
            return False
        self._toast = "MUTED" if a.muted else f"VOLUME {round(a.master * 100)}%"
        self._toast_t = C.VOL_TOAST_S
        return True

    def draw_toast(self, scene, dt=1 / 60):
        if self._toast_t <= 0:
            return
        self._toast_t -= dt
        alpha_ = int(255 * max(0.0, min(1.0, self._toast_t / 0.3)))   # clamp: the last frame can dip below 0
        ty = C.H - (90 + C.HUD_TOP_OFFSET * 2 if C.HEADER else 90)    # under the header + stars (round 4)
        arcade.draw_lbwh_rectangle_filled(C.W - 380, ty, 350, 60, (0, 0, 0, int(alpha_ * 0.6)))
        scene.text.draw("vol_toast", self._toast, C.W - 205, ty + 20, 26, (255, 255, 255, alpha_),
                        anchor_x="center", font_name=C.FONT_BOLD)

    # ---------- navigation ----------
    def start(self, n=1):
        S.reset()
        self.hud.__init__()
        self.current = n
        if n == 1 and C.W2_OPENING:                # Part 3 opens with the game logo slamming in
            from .scenes.opening import OpeningView
            self.window.show_view(OpeningView(self))
        else:
            self.window.show_view(self.make_scene(n))

    def goto(self, n, kind=None):
        """Transition to scene n with the given transition (default: the one leaving the current scene).
        A chapter card slams in while the screen is covered; the iris closes on the current scene's
        `iris_focus` (Sean) when the scene has one."""
        kind = kind or C.TRANSITION_AFTER.get(self.current, "fade")
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        focus = getattr(self.window.current_view, "iris_focus", None)
        if n > LAST_SCENE:
            self._transition(kind, self.handoff, dur, focus=focus)
            return
        n = max(1, n)
        self._transition(kind, lambda: self._show(n), dur, card=self.chapter_card(n), focus=focus)

    def complete(self, n, stars=3, hype=0):
        """Scene n finished: record stars/hype, move to the next scene (or hand off after S6)."""
        if self.safe:                              # safe mode (live demo): every stage counts as 3 stars
            stars = C.MAX_STARS_PER_SCENE
        S.set_stars(n, stars)
        S.add_hype(hype)
        self.goto(n + 1)

    def fail(self, n, reason="Oops."):
        """Comedic game over -> offers retry. Counts retries (state.retries)."""
        forced, self._force_fail = getattr(self, "_force_fail", False), False
        if self.safe and not forced:               # safe mode: the show must go on
            return self._rescue(n)
        S.retries[n] = S.retries.get(n, 0) + 1
        from .scenes.gameover import GameOverView
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        self._transition(C.TRANSITION_FAIL, lambda: self.window.show_view(GameOverView(self, n, reason)), dur)

    def _rescue(self, n):
        """Safe mode (F9): the scene's own fail comedy has already played; instead of Game Over the
        manager "saves" the day and the scene counts as passed with W2_SAFE_STARS star(s)."""
        if self.transitions.active:
            return
        from .scenes.kitchen import script       # the cached dialogue.json (rule 7: text never lives in code)
        self._banner, self._banner_t = script()["wow2.safe_banner"], C.W2_BANNER_S
        self.audio.sfx(*C.W2_SAFE_SFX)
        S.set_stars(n, C.W2_SAFE_STARS)
        self.goto(n + 1)

    def main_menu(self):
        """MAIN MENU on the Game Over screen: the group's menu when Part 3 runs inside the full game,
        otherwise Part 3 starts again from its opening."""
        try:
            from cutscene import MenuView  # type: ignore   # the group's main menu (Josh's cutscene.py)
        except Exception:
            MenuView = None
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        if MenuView is None:
            self._transition("fade", lambda: self.start(1), dur)
            return

        def go():
            self.audio.shutdown()             # Part 3's music and loops stop; the menu plays its own
            self.window.show_view(MenuView())
        self._transition("fade", go, dur)

    def retry(self, n):
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        self._transition(C.TRANSITION_RETRY, lambda: self.window.show_view(self.make_scene(n)), dur)

    def handoff(self):
        """After S6: Jayvee's DiningView takes over (docs/15). State is in part3.state.S."""
        self.finished = True
        if self.handoff_factory:
            self.window.show_view(self.handoff_factory())
        else:
            from .scenes.gameover import HandoffPlaceholder
            self.window.show_view(HandoffPlaceholder(self))

    # ---------- presenter mode (live demo): Ctrl+F1..F7 jump; F8 on/off; then F9 safe mode, F10 forced fail ----------
    def presenter_key(self, sym, modifiers=0) -> bool:
        K = arcade.key
        jump = {K.F1: 1, K.F2: 2, K.F3: 3, K.F4: 4, K.F5: 5, K.F6: 6, K.F7: 7}
        ctrl = bool(modifiers & arcade.key.MOD_CTRL)
        if sym in jump and (ctrl or not C.JUMP_KEYS_NEED_CTRL):
            self.jump(jump[sym])                   # Ctrl+F1..F7 always work, demo mode or not
            return True
        if sym == K.F8:
            self.presenter = not self.presenter
            self._say("DEMO MODE ON" if self.presenter else "DEMO MODE OFF")
            self._set_bot(self.presenter)          # F8 also switches the self-playing bot on / off (Sean, 14 Nov)
            return True
        if not self.presenter:
            return False                           # the F-keys keep their dev meaning
        if sym == K.F9:
            self.safe = not self.safe
            self._say("SAFE MODE ON" if self.safe else "SAFE MODE OFF")
        elif sym == K.F10:
            if not self.transitions.active and 1 <= self.current <= LAST_SCENE:
                self._force_fail = True            # shows the real Game Over even in safe mode
                self.fail(self.current, "Forced fail (F10)")
        else:
            return False
        return True

    def _set_bot(self, on):
        """Turn the self-playing bot on / off. Scenes read `flow.demo` once when they are built, so the scene
        that is showing right now is rebuilt (quick dissolve, same scene, progress of the others is kept)."""
        if self.demo == on:
            return
        self.demo = on
        view = self.window.current_view
        n = getattr(view, "index", 0)
        if 1 <= n <= LAST_SCENE and not self.transitions.active:
            self.retry(n)                          # Game Over / hand-off screens read flow.demo live: no rebuild needed

    def jump(self, n):
        """Jump straight to scene n (1-6, 7 = finale), arriving the way the story does.
        Ignored while a transition is running, so a double press cannot stack two jumps."""
        if self.transitions.active:
            return
        self._say(f"JUMP TO {C.W2_CHAPTERS[n][0]}" if n in C.W2_CHAPTERS else f"JUMP TO {n}")
        self.goto(n, C.TRANSITION_AFTER.get(n - 1, "fade"))

    def _say(self, text):
        self._toast, self._toast_t = text, C.VOL_TOAST_S

    def draw_presenter(self, scene, dt=1 / 60):
        """Small DEMO / SAFE tags in the bottom-right corner + the rescue banner."""
        if self.presenter:
            import math
            a = int(150 + 70 * math.sin(scene.postfx.t * 4))
            x = C.W - 110
            for label, col, on in (("DEMO", C.RED, True), ("SAFE", (60, 170, 90), self.safe)):
                if on:
                    arcade.draw_lbwh_rectangle_filled(x - 80, 18, 160, 46, (*col, a))
                    scene.text.draw("tag_" + label, label, x, 28, 24, C.WHITE, anchor_x="center", font_name=C.FONT_BOLD)
                    x -= 180
        if self._banner_t > 0:
            self._banner_t -= dt
            k = max(0.0, min(1.0, (C.W2_BANNER_S - self._banner_t) * 6, self._banner_t * 3))   # clamp (was a crash)
            arcade.draw_lbwh_rectangle_filled(0, C.H * 0.2 - 60, C.W, 130, (20, 120, 60, int(230 * k)))
            scene.text.draw("banner", self._banner, C.CX, C.H * 0.2 - 22, 56, (255, 255, 255, int(255 * k)),
                            anchor_x="center", font_name=C.FONT_BOLD)

    # ---------- dev keys (DEV_KEYS) ----------
    def dev_key(self, sym, scene) -> bool:
        K = arcade.key
        if sym == K.F1:
            self.overlay = not self.overlay
        elif sym == K.F2 and not self.transitions.active:
            self.goto(self.current + 1)
        elif sym == K.F3 and not self.transitions.active:
            self.goto(max(1, self.current - 1))
        elif sym == K.F4:
            self.fail(self.current, "Dev-forced fail")
        elif sym == K.F5:
            self.retry(self.current)
        elif sym in (K.F6, K.F7):          # window size presets for small laptop screens
            sizes = C.WINDOW_PRESETS
            w = self.window.get_size()[0]
            i = min(range(len(sizes)), key=lambda k: abs(sizes[k][0] - w))
            i = max(0, min(len(sizes) - 1, i + (1 if sym == K.F7 else -1)))
            self.window.set_fullscreen(False)
            self.window.set_size(*sizes[i])
        elif sym == K.F11:
            if self.window.fullscreen:
                leave_fullscreen(self.window)
            else:
                self.window.set_fullscreen(True)
        elif sym == K.ESCAPE and self.window.fullscreen:   # same as the teammates' scenes: Esc leaves fullscreen
            leave_fullscreen(self.window)                   # ... back to the starting window size, centred
        else:
            return False
        return True

    # ---------- debug overlay (--overlay / F1) ----------
    def _measure_fps(self):
        """Frames drawn per second, counted here over half-second windows (arcade.get_fps() stays 0 unless
        arcade.enable_timings() was called, so the F1 overlay always showed 0)."""
        import time
        now = time.perf_counter()
        if not hasattr(self, "_fps_frames") or now - self._fps_t0 > 2.0:        # first call, or the overlay was off a while
            self._fps_frames, self._fps_t0, self._fps = 0, now, 0.0
        self._fps_frames += 1
        if now - self._fps_t0 >= 0.5:
            self._fps = self._fps_frames / (now - self._fps_t0)
            self._fps_frames, self._fps_t0 = 0, now
        return self._fps

    def draw_overlay(self, scene):
        a = self.audio
        lines = [f"{C.SCENE_TITLES.get(scene.index, type(scene).__name__)}   FPS {self._measure_fps():.0f}",
                 f"particles {scene.particles.count}  tweens {len(scene.tweens.tweens)}  trauma {scene.rig.trauma:.2f}",
                 f"hype {S.hype:.0f}  stars {S.total_stars}  retries {S.retries}",
                 f"audio voices {len(a.voices)}  duck {a.duck:.2f}  intensity {a.intensity:.2f}",
                 f"Ctrl+F1..F7 jump to S1..S6/finale   F8 demo mode (then F9 safe, F10 fail)   safe {self.safe}",
                 f"M mute  -/+ volume  F1 overlay  F2 next  F3 prev  F4 fail  F5 retry  F6/F7 window size  F11 fullscreen  Esc leave fullscreen"]
        arcade.draw_lbwh_rectangle_filled(0, 0, 900, 30 * len(lines) + 16, (0, 0, 0, 170))
        for i, t in enumerate(lines):
            scene.text.draw(f"ov{i}", t, 14, 12 + (len(lines) - 1 - i) * 30, 18, (180, 255, 180), font_name="Consolas")
