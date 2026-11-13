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

    # ---------- scene registry (lazy import: scenes import the engine, not each other) ----------
    def make_scene(self, n):
        from .scenes import SCENES
        return SCENES[n](self, n)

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
            self.transitions.go(kind, self.handoff, dur)
            return
        n = max(1, n)

        def swap():
            self.current = n
            self.window.show_view(self.make_scene(n))
        self.transitions.go(kind, swap, dur)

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
        self.transitions.go("fade", lambda: self.window.show_view(GameOverView(self, n, reason)), dur)

    def retry(self, n):
        dur = C.DEMO_TRANSITION_TIME if self.demo else None
        self.transitions.go(C.TRANSITION_RETRY, lambda: self.window.show_view(self.make_scene(n)), dur)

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
                 f"F1 overlay  F2 next  F3 prev  F4 fail  F5 retry  F6/F7 window size  F11 fullscreen  Esc quit"]
        arcade.draw_lbwh_rectangle_filled(0, 0, 900, 30 * len(lines) + 16, (0, 0, 0, 170))
        for i, t in enumerate(lines):
            scene.text.draw(f"ov{i}", t, 14, 12 + (len(lines) - 1 - i) * 30, 18, (180, 255, 180), font_name="Consolas")
