"""
Scene 4 Ending Cutscene View.
Plays assets/images/ending_cutscene.mp4 with synchronized audio
immediately after clicking the "Finish" button on the Victory screen.
"""

import os
import cv2
import arcade
from PIL import Image

from constants import SCREEN_WIDTH, SCREEN_HEIGHT
from ..common import make_camera, handle_window_key, IMAGE_DIR, SOUND_DIR


ENDING_VIDEO = os.path.join(IMAGE_DIR, "ending_cutscene.mp4")
ENDING_AUDIO = os.path.join(SOUND_DIR, "ending_cutscene.wav")
SKIP_BUTTON_PATH = os.path.join(IMAGE_DIR, "skip_button.png")
SKIP_APPEAR = 2.0
SKIP_BUTTON = arcade.rect.XYWH(SCREEN_WIDTH - 60 - 190, SCREEN_HEIGHT - 40 - 46, 380, 92)


def _ensure_audio():
    """Ensure ending_cutscene.wav exists; extract from MP4 if missing."""
    if os.path.exists(ENDING_AUDIO) or not os.path.exists(ENDING_VIDEO):
        return
    try:
        import imageio_ffmpeg
        import subprocess
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run(
            [exe, "-y", "-i", ENDING_VIDEO, "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", ENDING_AUDIO],
            capture_output=True, check=True
        )
    except Exception:
        pass


class EndingCutsceneView(arcade.View):
    """Plays ending_cutscene.mp4 with audio after Sean wins and Finish is clicked.
    Pressing Space, Enter, Escape, or clicking Skip returns to the Main Menu."""

    def __init__(self):
        super().__init__()
        self.camera = make_camera()
        self.cap = cv2.VideoCapture(ENDING_VIDEO)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.frame_no = 0
        self.t = 0.0
        self.tex = None
        self.done = not self.cap.isOpened()
        self.left = False
        self.sound = None
        self.player = None
        self.hover = False
        self.fade = 255.0

        if os.path.exists(SKIP_BUTTON_PATH):
            try:
                self.skip_tex = arcade.Texture(Image.open(SKIP_BUTTON_PATH).convert("RGBA"))
            except Exception:
                self.skip_tex = None
        else:
            self.skip_tex = None

    def on_show_view(self):
        self.fade = 255.0
        _ensure_audio()
        if os.path.exists(ENDING_AUDIO):
            try:
                self.sound = arcade.load_sound(ENDING_AUDIO)
                self.player = arcade.play_sound(self.sound, volume=1.0)
            except Exception:
                self.player = None

    def on_hide_view(self):
        self._stop_audio()
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()

    def _stop_audio(self):
        if self.player is not None:
            try:
                arcade.stop_sound(self.player)
            except Exception:
                pass
            self.player = None

    def _skip_visible(self) -> bool:
        return self.t >= SKIP_APPEAR

    def finish(self):
        if not self.left:
            self.left = True
            self._stop_audio()
            if self.cap is not None and self.cap.isOpened():
                self.cap.release()
            try:
                from part1.cutscene import MenuView
                self.window.show_view(MenuView())
            except Exception:
                arcade.exit()

    def on_mouse_motion(self, x, y, dx, dy):
        wx, wy = self.camera.unproject((x, y))[:2]
        b = SKIP_BUTTON
        self.hover = self._skip_visible() and b.left <= wx <= b.right and b.bottom <= wy <= b.top

    def on_mouse_press(self, x, y, button, modifiers):
        self.on_mouse_motion(x, y, 0, 0)
        if self.hover or self.t >= SKIP_APPEAR:
            self.finish()

    def on_key_press(self, symbol, modifiers):
        if handle_window_key(self.window, symbol):
            return
        if symbol in (arcade.key.SPACE, arcade.key.ENTER, arcade.key.RETURN, arcade.key.ESCAPE):
            self.finish()

    def on_update(self, dt):
        if self.done:
            self.finish()
            return

        dt = min(dt, 1 / 20)
        self.t += dt
        self.fade = max(0.0, self.fade - 450 * dt)

        target = int(self.t * self.fps)
        frame = None
        while self.frame_no <= target:
            ok, img = self.cap.read()
            if not ok:
                self.done = True
                self.finish()
                return
            self.frame_no += 1
            frame = img

        if frame is not None:
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA))
            try:
                if self.tex is None:
                    self.tex = arcade.Texture(image)
                else:
                    self.tex.image = image
                    self.window.ctx.default_atlas.update_texture_image(self.tex)
            except Exception:
                self.tex = arcade.Texture(image)

    def on_draw(self):
        self.clear()
        self.camera.use()
        if self.tex is not None:
            arcade.draw_texture_rect(self.tex, arcade.rect.LBWH(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT))

        if self._skip_visible() and self.skip_tex is not None:
            k = 1.06 if self.hover else 1.0
            b = SKIP_BUTTON
            arcade.draw_texture_rect(self.skip_tex, arcade.rect.XYWH(b.x, b.y, b.width * k, b.height * k))

        if self.fade > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, int(self.fade)))
