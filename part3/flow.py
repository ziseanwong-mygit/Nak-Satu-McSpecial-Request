"""Flow: scene order S1..S6, transitions, retry / game over, hand-off.

Scenes never import each other; they call flow.complete(n, stars) / flow.fail(n, reason).
The Flow owns the things that must survive a scene change: audio, HUD, PostFX, transitions.
"""
import arcade
from . import config as C
from .state import S
from .core.audio import get_audio
from .core.hud import Hud
from .core.postfx import PostFX
from .core.transitions import Transitions

LAST_SCENE = max(C.SCENE_TITLES)


class Flow:
    def __init__(self, window, demo=False, overlay=False, debug_audio=False, handoff_factory=None):
        self.window = window
        self.demo = demo
        self.overlay = overlay
        self.audio = get_audio(debug_audio)
        self.hud = Hud()
        self.postfx = PostFX()
        self.transitions = Transitions()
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
    def _transition(self, kind, on_mid, dur=None):
        """Start a transition and play its sound (config TRANSITION_SFX), e.g. a whoosh for the wipe."""
        started = self.transitions.go(kind, on_mid, dur)
        sfx = C.TRANSITION_SFX.get(kind) if started else None
        if sfx:
            self.audio.sfx(*sfx)
        return started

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
        alpha_ = int(255 * min(1.0, self._toast_t / 0.3))
        arcade.draw_lbwh_rectangle_filled(C.W - 380, C.H - 90, 350, 60, (0, 0, 0, int(alpha_ * 0.6)))
        scene.text.draw("vol_toast", self._toast, C.W - 205, C.H - 70, 26, (255, 255, 255, alpha_),
                        anchor_x="center", bold=True, font_name=C.FONT)

    # ---------- navigation ----------
    def start(self, n=1):
        S.reset()
        self.hud.__init__()
        self.current = n
        self.window.show_view(self.make_scene(n))

    def goto(self, n, kind=None):
        """Transition to scene n with the given transition (default: the one leaving the current scene)."""
        kind = kind or C.TRANSITION_AFTER.get(self.current, "fade")
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        if n > LAST_SCENE:
            self._transition(kind, self.handoff, dur)
            return
        n = max(1, n)

        def swap():
            self.current = n
            self.window.show_view(self.make_scene(n))
        self._transition(kind, swap, dur)

    def complete(self, n, stars=3, hype=0):
        """Scene n finished: record stars/hype, move to the next scene (or hand off after S6)."""
        S.set_stars(n, stars)
        S.add_hype(hype)
        self.goto(n + 1)

    def fail(self, n, reason="Oops."):
        """Comedic game over -> offers retry. Counts retries (state.retries)."""
        S.retries[n] = S.retries.get(n, 0) + 1
        from .scenes.gameover import GameOverView
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        self._transition("fade", lambda: self.window.show_view(GameOverView(self, n, reason)), dur)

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
            self.window.set_fullscreen(not self.window.fullscreen)
        elif sym == K.ESCAPE:
            arcade.exit()
        else:
            return False
        return True

    # ---------- debug overlay (--overlay / F1) ----------
    def draw_overlay(self, scene):
        a = self.audio
        lines = [f"{C.SCENE_TITLES.get(scene.index, type(scene).__name__)}   FPS {arcade.get_fps():.0f}",
                 f"particles {scene.particles.count}  tweens {len(scene.tweens.tweens)}  trauma {scene.rig.trauma:.2f}",
                 f"hype {S.hype:.0f}  stars {S.total_stars}  retries {S.retries}",
                 f"audio voices {len(a.voices)}  duck {a.duck:.2f}  intensity {a.intensity:.2f}",
                 f"M mute  -/+ volume  F1 overlay  F2 next  F3 prev  F4 fail  F5 retry  F6/F7 window size  F11 fullscreen  Esc quit"]
        arcade.draw_lbwh_rectangle_filled(0, 0, 900, 30 * len(lines) + 16, (0, 0, 0, 170))
        for i, t in enumerate(lines):
            scene.text.draw(f"ov{i}", t, 14, 12 + (len(lines) - 1 - i) * 30, 18, (180, 255, 180), font_name="Consolas")
