"""Scene: base class for every Part 3 view.

Gives each scene (all required by docs/15 + CLAUDE.md):
  self.camera / self.ui_camera   Camera2D, LRBT centred 1920x1080 (the group's GameWindow fits self.camera)
  self.rig         CameraRig  (shake, push-in, pan, idle drift)
  self.tweens      TweenManager       self.particles  ParticleSystem
  self.dialogue    Dialogue           self.audio      AudioManager (shared)
  self.hud / self.postfx / flow.transitions are shared via Flow
  hit_stop(), slow_mo(): time control for juice.

Subclasses override: setup(), update_scene(dt), draw_world(), draw_ui(), on_press(x, y), on_key_scene(sym).
"""
import arcade
from .. import config as C
from .camera import CameraRig
from .dialogue import Dialogue
from .draw import TextCache
from .particles import ParticleSystem
from .tween import TweenManager
from . import teamui


def make_camera() -> arcade.Camera2D:
    """The exact camera pattern from docs/15."""
    return arcade.Camera2D(projection=arcade.LRBT(-C.W / 2, C.W / 2, -C.H / 2, C.H / 2), position=(C.W / 2, C.H / 2))


class Scene(arcade.View):
    index = 0
    show_header = True                          # team header "SCENE 3 · PART n OF 6" + objective (consistency pass)
    show_hud = True                             # Hype meter, stars, header (off on the Game Over screen, like the team's)
    bg_color = (30, 30, 40)
    music_intensity = 0.0

    def __init__(self, flow):
        super().__init__()
        self.flow = flow
        self.audio = flow.audio
        self.hud = flow.hud
        self.postfx = flow.postfx
        self.camera = make_camera()
        self.ui_camera = make_camera()
        self.rig = CameraRig(self.camera)
        self.tweens = TweenManager()
        self.particles = ParticleSystem()
        self.dialogue = Dialogue(self)
        self.text = TextCache()
        self.speaking_rigs: dict = {}
        self.time = 0.0
        self.time_scale = 1.0
        self._hitstop = 0.0
        self.audio.owner = self                 # loops started in setup() belong to this scene
        self.setup()

    # ---------- hooks for subclasses ----------
    def setup(self): pass
    def update_scene(self, dt): pass
    def draw_world(self): pass
    def draw_ui(self): pass
    def on_press(self, x, y): pass
    def on_key_scene(self, sym): pass

    # ---------- juice ----------
    def hit_stop(self, seconds=0.07):
        """Freeze gameplay for a few frames on impact (camera, audio and UI keep running)."""
        self._hitstop = max(self._hitstop, seconds)

    def slow_mo(self, scale=0.3, duration=1.0):
        self.time_scale = scale
        self.audio.muffled = True
        self.tweens.after(duration * scale, self.end_slow_mo)

    # ---------- dramatic lines (Wow pass 2): called by Dialogue when a line starts / ends ----------
    def on_line_start(self, line):
        """If the line is listed in config W2_DRAMA_LINES: push the camera in on the speaker + cinema bars."""
        if line.text in C.MEME_ON_LINE:          # meme sound on an exact dialogue line (e.g. S4 "chill out")
            self.audio.meme(C.MEME_ON_LINE[line.text])
        zoom = C.W2_DRAMA_LINES.get(line.text)
        if zoom is None:
            return
        self._drama_line = line
        ax, ay = line.anchor or (C.CX, C.CY + C.W2_DRAMA_FOCUS_DROP)
        if zoom != 1.0:
            self.rig.drama(zoom, (ax, ay - C.W2_DRAMA_FOCUS_DROP), C.W2_DRAMA_IN_S)
        self.postfx.cinema(True)

    def on_line_end(self, line):
        if getattr(self, "_drama_line", None) is line:
            self._drama_line = None
            self.rig.drama_end(C.W2_DRAMA_OUT_S)
            self.postfx.cinema(False)

    def end_slow_mo(self):
        self.time_scale = 1.0
        self.audio.muffled = False

    # ---------- arcade.View ----------
    def on_show_view(self):
        self.audio.owner = self
        self.window.background_color = self.bg_color
        self.audio.start_music()
        self.audio.set_intensity(self.music_intensity)
        self.postfx.set_mood(C.W2_SCENE_MOOD.get(self.index))     # the scene's look (grade, vignette, light pools)
        self.hud.set_header(self.index)
        if self.show_hud and not getattr(self, "_amb_extra_on", False):   # round 4: extra ambience beds
            self._amb_extra_on = True                                     # (e.g. McDonald's machines in S5/S6/finale)
            for name, vol in C.AMB_EXTRA.get(self.index, ()):
                self.audio.loop(name, "amb", vol)
        self.on_resize(*self.window.get_size())

    def on_hide_view(self):
        self.audio.stop_scene_loops(self)       # this scene's loops never leak into the next scene
        self.audio.cut_lines(self)              # ... and neither does a half-spoken voice-over line
        self.audio.muffled = False

    def on_resize(self, width, height):
        """Fit 1920x1080 game space into any window. With LETTERBOX the picture keeps 16:9 and is
        centred (black bars on the sides or top/bottom), so nothing is ever cut off or squashed."""
        aspect = C.W / C.H if C.LETTERBOX else None
        self.camera.match_window(viewport=True, projection=False, scissor=True, position=False, aspect=aspect)
        self.ui_camera.match_window(viewport=True, projection=False, scissor=True, position=False, aspect=aspect)

    def on_update(self, dt):
        dt = min(dt, 1 / 20)                    # tab-out / load spikes must not teleport things
        real_dt = dt
        if self._hitstop > 0:
            self._hitstop -= dt
            dt = 0.0
        dt *= self.time_scale
        self.time += dt

        self.flow.transitions.update(real_dt)
        self.audio.update(real_dt)
        self.hud.update(real_dt)
        self.postfx.update(real_dt)
        self.rig.update(real_dt)                # camera keeps drifting even during hit-stop
        self.tweens.update(dt)
        self.particles.update(dt)
        self.dialogue.update(real_dt)
        for r in self.speaking_rigs.values():
            r.update(dt)
        self.update_scene(dt)

    def on_draw(self):
        self.clear(color=C.LETTERBOX_COLOR)     # whole window (the letterbox bars) ...
        self.ui_camera.use()                    # ... then the scene colour only inside the 16:9 picture
        arcade.draw_lbwh_rectangle_filled(0, 0, C.W, C.H, self.window.background_color)
        self.camera.use()
        self.draw_world()
        self.particles.draw()
        self.ui_camera.use()
        self.postfx.draw()
        self.draw_ui()
        self.draw_controls()
        self.hud.header_on = self.show_header
        if self.show_hud:
            self.hud.draw()
        self.dialogue.draw()
        if self.flow.overlay:
            self.flow.draw_overlay(self)
        self.flow.draw_toast(self)
        self.flow.draw_presenter(self)
        self.flow.transitions.draw()

    def controls(self):
        """Control hints for the bottom pill: [(keys, caption), ...] from dialogue.json "ui.controls",
        shown while the scene is in one of its CONTROLS_STATES and nobody is talking. Scenes may override."""
        states = C.CONTROLS_STATES.get(self.index)
        if not states or getattr(self, "state", None) not in states or self.dialogue.busy:
            return None
        from ..scenes.kitchen import script
        return script().get("ui.controls", {}).get(str(self.index))

    def draw_controls(self):
        items = self.controls()
        if items:
            teamui.draw_hint_pill(self.text, items)

    # ---------- input (mouse converted to game space 1920x1080) ----------
    def to_game(self, x, y):
        p = self.ui_camera.unproject((x, y))
        return p.x, p.y

    def on_mouse_press(self, x, y, button, modifiers):
        gx, gy = self.to_game(x, y)
        if not self.dialogue.on_click(gx, gy):
            self.on_press(gx, gy)

    def on_mouse_motion(self, x, y, dx, dy):
        self.dialogue.on_move(*self.to_game(x, y))

    def on_key_press(self, symbol, modifiers):
        if self.flow.audio_key(symbol):         # M mute, - / + volume (always available)
            return
        if self.flow.presenter_key(symbol, modifiers):   # Ctrl+F1..F7 jump; F8 demo mode; then F9 / F10
            return
        if C.DEV_KEYS and self.flow.dev_key(symbol, self):
            return
        if not self.dialogue.on_key(symbol):
            self.on_key_scene(symbol)
